from datetime import date
from decimal import Decimal

import pytest

from app.reglas_legales import contratos as r
from app.reglas_legales.identificacion import digito_verificacion_nit

P = r.ParamsContrato(
    smlmv=Decimal("1500000"),
    salario_integral_min_smlmv=Decimal(13),
    jornada_max_semanal=Decimal(42),
    periodo_prueba_max_dias=60,
    contrato_fijo_max_anios=4,
)


def datos(**cambios) -> r.DatosContrato:
    base = dict(
        tipo=r.TipoContrato.INDEFINIDO,
        fecha_inicio=date(2026, 8, 1),
        fecha_fin=None,
        descripcion_obra=None,
        salario=Decimal("2000000"),
        tipo_salario=r.TipoSalario.ORDINARIO,
        horas_semanales=Decimal(42),
        periodo_prueba_dias=60,
    )
    return r.DatosContrato(**(base | cambios))


def errores(**cambios) -> list[str]:
    with pytest.raises(r.ErrorContrato) as exc:
        r.validar_contrato(datos(**cambios), P)
    return exc.value.errores


def test_nit_dian():
    assert digito_verificacion_nit("800197268") == 4  # DIAN
    assert digito_verificacion_nit("860034313") == 7


def test_indefinido_valido_y_sin_fecha_fin():
    assert r.validar_contrato(datos(), P).salario_minimo_exigido == Decimal("1500000")
    assert "no lleva fecha" in errores(fecha_fin=date(2027, 1, 1))[0]


def test_fijo_requiere_fecha_y_tope_cuatro_anios():
    assert "requiere fecha" in errores(tipo=r.TipoContrato.FIJO)[0]
    r.validar_contrato(datos(tipo=r.TipoContrato.FIJO, fecha_fin=date(2030, 7, 31)), P)
    assert "4 años" in errores(tipo=r.TipoContrato.FIJO, fecha_fin=date(2030, 8, 1))[0]


def test_periodo_prueba():
    assert "60 días" in errores(periodo_prueba_dias=61)[0]
    # Fijo de 6 meses (184 días): máximo 36 días de prueba.
    fijo = dict(tipo=r.TipoContrato.FIJO, fecha_fin=date(2027, 1, 31))
    r.validar_contrato(datos(**fijo, periodo_prueba_dias=36), P)
    assert "1/5" in errores(**fijo, periodo_prueba_dias=37)[0]


def test_obra_labor_exige_descripcion_detallada():
    assert "obra" in errores(tipo=r.TipoContrato.OBRA_LABOR, descripcion_obra="Obra")[0]
    r.validar_contrato(
        datos(
            tipo=r.TipoContrato.OBRA_LABOR, descripcion_obra="Construcción de la subestación eléctrica norte"
        ),
        P,
    )


def test_salario_minimo_proporcional_e_integral():
    assert "inferior" in errores(salario=Decimal("1499999"))[0]
    r.validar_contrato(datos(horas_semanales=Decimal(21), salario=Decimal("750000")), P)
    assert "inferior" in errores(horas_semanales=Decimal(21), salario=Decimal("749999"))[0]
    assert "inferior" in errores(tipo_salario=r.TipoSalario.INTEGRAL, salario=Decimal("19499999"))[0]
    assert "jornada máxima" in errores(horas_semanales=Decimal(43))[0]


def test_aprendizaje_advierte_regla_pendiente():
    res = r.validar_contrato(
        datos(
            tipo=r.TipoContrato.APRENDIZAJE,
            fecha_fin=date(2027, 7, 31),
            salario=Decimal(1),
            periodo_prueba_dias=0,
        ),
        P,
    )
    assert res.advertencias


def test_preaviso():
    fin = date(2026, 12, 31)
    assert r.fecha_limite_preaviso(fin, 30) == date(2026, 12, 1)
    assert r.preaviso_oportuno(date(2026, 12, 1), fin, 30)
    assert not r.preaviso_oportuno(date(2026, 12, 2), fin, 30)
    assert not r.preaviso_oportuno(None, fin, 30)


def test_prorrogas_contrato_menor_a_un_anio():
    inicial = r.Periodo(date(2026, 1, 1), date(2026, 3, 31))  # 3 meses
    # No puede superar el término inicial en las 3 primeras.
    with pytest.raises(r.ErrorContrato):
        r.validar_prorroga(inicial, [], date(2026, 7, 31), 4)
    p1 = r.validar_prorroga(inicial, [], date(2026, 6, 30), 4)
    assert p1 == r.Periodo(date(2026, 4, 1), date(2026, 6, 30))
    p2 = r.validar_prorroga(inicial, [p1], date(2026, 9, 30), 4)
    p3 = r.validar_prorroga(inicial, [p1, p2], date(2026, 12, 31), 4)
    # Cuarta prórroga: mínimo un año.
    with pytest.raises(r.ErrorContrato):
        r.validar_prorroga(inicial, [p1, p2, p3], date(2027, 6, 30), 4)
    p4 = r.validar_prorroga(inicial, [p1, p2, p3], date(2027, 12, 31), 4)
    assert p4.inicio == date(2027, 1, 1)


def test_prorroga_no_supera_tope_acumulado():
    inicial = r.Periodo(date(2026, 1, 1), date(2028, 12, 31))
    with pytest.raises(r.ErrorContrato) as exc:
        r.validar_prorroga(inicial, [], date(2030, 12, 31), 4)
    assert "indefinido" in exc.value.errores[0]
    assert r.validar_prorroga(inicial, [], date(2029, 12, 31), 4).fin == date(2029, 12, 31)


def test_prorroga_automatica():
    inicial = r.Periodo(date(2026, 1, 1), date(2026, 3, 31))
    auto = r.prorroga_automatica(inicial, [], 4)
    assert auto.periodo == r.Periodo(date(2026, 4, 1), date(2026, 6, 30))  # mismos 3 meses
    tres = [r.Periodo(date(2026, 4, 1), date(2026, 6, 30))] * 3
    assert r.prorroga_automatica(inicial, tres, 4).periodo.fin.year == 2027  # luego, un año

    largo = r.Periodo(date(2026, 1, 1), date(2028, 12, 31))  # 3 años
    propuesta = r.prorroga_automatica(largo, [], 4)
    assert propuesta.convertir_en_indefinido


def test_duracion_calendario():
    assert r.duracion_calendario(date(2026, 1, 1), date(2026, 3, 31)) == (3, 0)
    assert r.duracion_calendario(date(2026, 1, 15), date(2026, 2, 10)) == (0, 27)
    assert r.fin_con_duracion(date(2026, 11, 1), (3, 0)) == date(2027, 1, 31)
    assert r.sumar_meses(date(2026, 1, 31), 1) == date(2026, 2, 28)


@pytest.mark.parametrize(
    ("trabajadores", "esperado"), [(14, 0), (15, 1), (20, 1), (29, 1), (30, 2), (40, 2), (50, 3), (100, 5)]
)
def test_cuota_sena(trabajadores, esperado):
    assert r.aprendices_requeridos(trabajadores, 20, 15, 10) == esperado


def test_clasificacion_causales():
    assert r.clasificar_causal(r.CausalTerminacion.RENUNCIA) == r.ClasificacionRetiro.VOLUNTARIA
    assert r.clasificar_causal(r.CausalTerminacion.SIN_JUSTA_CAUSA) == r.ClasificacionRetiro.INVOLUNTARIA
