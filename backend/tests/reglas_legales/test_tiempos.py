from datetime import date, time
from decimal import Decimal

import pytest

from app.reglas_legales import incapacidades as inc
from app.reglas_legales import jornada as j
from app.reglas_legales import vacaciones as vac
from app.reglas_legales.festivos import dias_habiles, festivos_colombia, siguiente_dia_habil

FESTIVOS = {f.fecha for f in festivos_colombia(2026)}


# ---------- días hábiles ----------


def test_dias_habiles_excluye_festivos_y_fines_de_semana():
    # 5 a 16 de enero de 2026: 10 días de lunes a viernes, menos Reyes (lunes 12).
    assert dias_habiles(date(2026, 1, 5), date(2026, 1, 16), FESTIVOS) == 9
    # Con sábado laboral se suman los sábados 10 (el 11 es domingo).
    assert dias_habiles(date(2026, 1, 5), date(2026, 1, 16), FESTIVOS, sabado_habil=True) == 10


def test_reintegro_salta_festivo():
    assert siguiente_dia_habil(date(2026, 1, 9), FESTIVOS) == date(2026, 1, 13)


# ---------- vacaciones ----------


def test_dias_servicio_comercial():
    assert vac.dias_servicio_360(date(2025, 1, 1), date(2025, 12, 31)) == 360
    assert vac.dias_servicio_360(date(2025, 2, 1), date(2026, 1, 31)) == 360
    assert vac.dias_servicio_360(date(2026, 3, 1), date(2026, 2, 1)) == 0


def test_saldo_vacaciones_descuenta_licencias_no_remuneradas():
    s = vac.saldo_vacaciones(date(2025, 1, 1), date(2025, 12, 31), Decimal(15), 360, 0, Decimal(0))
    assert s.causados == Decimal("15.00")
    s = vac.saldo_vacaciones(date(2025, 1, 1), date(2025, 12, 31), Decimal(15), 360, 30, Decimal(5))
    assert (s.causados, s.saldo) == (Decimal("13.75"), Decimal("8.75"))


def test_validar_vacaciones():
    assert vac.validar_vacaciones(Decimal(10), Decimal("12.5"), 6) == []
    assert vac.validar_vacaciones(Decimal(3), Decimal("12.5"), 6)  # advertencia, no error
    with pytest.raises(ValueError):
        vac.validar_vacaciones(Decimal(13), Decimal("12.5"), 6)


# ---------- incapacidades ----------

PI = inc.ParamsIncapacidad(
    dias_empleador=2,
    porcentaje_comun=Decimal("0.666667"),
    dia_inicio_afp=181,
    dia_fin_afp=540,
    porcentaje_laboral=Decimal(1),
)


def test_incapacidad_comun_empleador_y_eps():
    tramos = inc.distribuir(inc.Origen.COMUN, date(2026, 3, 1), 10, 0, PI)
    assert [(t.pagador, t.dia_desde, t.dia_hasta) for t in tramos] == [
        (inc.Pagador.EMPLEADOR, 1, 2),
        (inc.Pagador.EPS, 3, 10),
    ]
    assert tramos[1].fecha_desde == date(2026, 3, 3) and tramos[1].dias == 8


def test_prorroga_continua_el_conteo_y_pasa_a_afp():
    tramos = inc.distribuir(inc.Origen.COMUN, date(2026, 9, 1), 5, 178, PI)
    assert [(t.pagador, t.dia_desde, t.dia_hasta) for t in tramos] == [
        (inc.Pagador.EPS, 179, 180),
        (inc.Pagador.AFP, 181, 183),
    ]
    assert inc.distribuir(inc.Origen.COMUN, date(2026, 9, 1), 2, 539, PI)[-1].pagador == inc.Pagador.EPS


def test_incapacidad_laboral_arl():
    tramos = inc.distribuir(inc.Origen.LABORAL, date(2026, 3, 1), 4, 0, PI)
    assert [(t.pagador, t.porcentaje) for t in tramos] == [(inc.Pagador.ARL, Decimal(1))]


def test_valor_diario_con_piso_smlmv():
    smlmv = Decimal("1423500")
    assert inc.valor_diario(smlmv, Decimal("0.666667"), smlmv, inc.Origen.COMUN) == Decimal("47450.00")
    assert inc.valor_diario(Decimal("6000000"), Decimal("0.666667"), smlmv, inc.Origen.COMUN) == Decimal(
        "133333.40"
    )


def test_es_prorroga():
    fin = date(2026, 1, 10)
    assert inc.es_prorroga(fin, date(2026, 1, 11), 30)
    assert inc.es_prorroga(fin, date(2026, 2, 10), 30)
    assert not inc.es_prorroga(fin, date(2026, 2, 11), 30)
    assert not inc.es_prorroga(fin, date(2026, 1, 10), 30)


# ---------- horas extra y recargos ----------

P2026 = j.ParamsJornada(time(19), time(6), Decimal("0.35"), Decimal("0.90"), Decimal("0.25"), Decimal("0.75"))


def _clasificar(fecha, inicio, fin, extra=False):
    a, b = j.intervalo(fecha, inicio, fin)
    return j.clasificar(a, b, extra, FESTIVOS, {a.date(): P2026, b.date(): P2026})


def test_nocturno_desde_las_19():
    # Viernes 6-nov-2026, 17:00 a 21:00: 2 h diurnas y 2 nocturnas.
    assert _clasificar(date(2026, 11, 6), time(17), time(21)) == {
        j.Concepto.HOD: Decimal("2.00"),
        j.Concepto.RN: Decimal("2.00"),
    }


def test_turno_que_cruza_medianoche_hacia_domingo():
    # Sábado 7-nov 22:00 a domingo 8-nov 02:00: 2 h nocturnas el sábado y 2 dominicales nocturnas.
    assert _clasificar(date(2026, 11, 7), time(22), time(2)) == {
        j.Concepto.RN: Decimal("2.00"),
        j.Concepto.RDN: Decimal("2.00"),
    }


def test_extra_en_festivo():
    # Lunes 16-nov-2026 es festivo (Independencia de Cartagena trasladado).
    assert _clasificar(date(2026, 11, 16), time(10), time(12), extra=True) == {
        j.Concepto.HEDD: Decimal("2.00")
    }


def test_porcentajes_se_acumulan():
    assert j.porcentaje(j.Concepto.RDN, P2026) == Decimal("1.25")
    assert j.porcentaje(j.Concepto.HEDN, P2026) == Decimal("1.65")
    p2027 = j.ParamsJornada(
        time(19), time(6), Decimal("0.35"), Decimal("1.00"), Decimal("0.25"), Decimal("0.75")
    )
    assert j.porcentaje(j.Concepto.RDD, p2027) == Decimal("1.00")


def test_limite_horas_extra():
    assert j.validar_limite_extras(Decimal(2), Decimal(12), Decimal(2), Decimal(12)) == []
    assert len(j.validar_limite_extras(Decimal("2.5"), Decimal(13), Decimal(2), Decimal(12))) == 2
