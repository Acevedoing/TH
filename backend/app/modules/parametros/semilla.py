"""Valores legales iniciales. VALIDAR CON ASESORÍA JURÍDICA antes de producción.

Los valores sin cambios escalonados se cargan desde 2025-01-01 (inicio de la carga del sistema);
si se requiere recalcular hechos anteriores, se debe registrar la vigencia histórica correspondiente.
"""

from datetime import date
from decimal import Decimal

from app.reglas_legales.codigos import CodigoParametro as C

_CARGA = date(2025, 1, 1)
_OBS_CARGA = "Vigencia anterior a 2025 no cargada en el sistema"

# (codigo, valor | valor_texto, unidad, desde, hasta, norma, observacion)
PARAMETROS: list[tuple[C, Decimal | str, str, date, date | None, str, str | None]] = [
    (
        C.JORNADA_MAX_SEMANAL_H,
        Decimal(46),
        "horas",
        date(2024, 7, 15),
        date(2025, 7, 14),
        "Ley 2101/2021",
        None,
    ),
    (
        C.JORNADA_MAX_SEMANAL_H,
        Decimal(44),
        "horas",
        date(2025, 7, 15),
        date(2026, 7, 14),
        "Ley 2101/2021",
        None,
    ),
    (C.JORNADA_MAX_SEMANAL_H, Decimal(42), "horas", date(2026, 7, 15), None, "Ley 2101/2021", None),
    (C.HORA_INICIO_NOCTURNO, "19:00", "hora", date(2025, 12, 25), None, "Ley 2466/2025", None),
    (C.HORA_FIN_NOCTURNO, "06:00", "hora", _CARGA, None, "CST art. 160", _OBS_CARGA),
    (C.RECARGO_NOCTURNO, Decimal("0.35"), "fraccion", _CARGA, None, "CST art. 168", _OBS_CARGA),
    (
        C.RECARGO_DOMINICAL_FESTIVO,
        Decimal("0.75"),
        "fraccion",
        _CARGA,
        date(2025, 6, 30),
        "Ley 789/2002 (CST art. 179)",
        _OBS_CARGA,
    ),
    (
        C.RECARGO_DOMINICAL_FESTIVO,
        Decimal("0.80"),
        "fraccion",
        date(2025, 7, 1),
        date(2026, 6, 30),
        "Ley 2466/2025",
        None,
    ),
    (
        C.RECARGO_DOMINICAL_FESTIVO,
        Decimal("0.90"),
        "fraccion",
        date(2026, 7, 1),
        date(2027, 6, 30),
        "Ley 2466/2025",
        None,
    ),
    (C.RECARGO_DOMINICAL_FESTIVO, Decimal("1.00"), "fraccion", date(2027, 7, 1), None, "Ley 2466/2025", None),
    (C.HE_DIURNA, Decimal("0.25"), "fraccion", _CARGA, None, "CST art. 168", _OBS_CARGA),
    (C.HE_NOCTURNA, Decimal("0.75"), "fraccion", _CARGA, None, "CST art. 168", _OBS_CARGA),
    (C.HE_MAX_DIARIAS, Decimal(2), "horas", _CARGA, None, "Ley 50/1990 art. 22", _OBS_CARGA),
    (C.HE_MAX_SEMANALES, Decimal(12), "horas", _CARGA, None, "Ley 50/1990 art. 22", _OBS_CARGA),
    (C.VACACIONES_DIAS_HABILES_ANIO, Decimal(15), "dias_habiles", _CARGA, None, "CST art. 186", _OBS_CARGA),
    (C.PREAVISO_FIJO_DIAS, Decimal(30), "dias", _CARGA, None, "CST art. 46", _OBS_CARGA),
    (C.CONTRATO_FIJO_MAX_ANIOS, Decimal(4), "anios", date(2025, 6, 25), None, "Ley 2466/2025", None),
    (C.PERIODO_PRUEBA_MAX_DIAS, Decimal(60), "dias", _CARGA, None, "CST art. 78", _OBS_CARGA),
    (C.INCAP_COMUN_DIAS_EMPLEADOR, Decimal(2), "dias", _CARGA, None, "Decreto 2943/2013", _OBS_CARGA),
    (C.INCAP_COMUN_PORCENTAJE_EPS, Decimal("0.666667"), "fraccion", _CARGA, None, "CST art. 227", _OBS_CARGA),
    (C.LICENCIA_MATERNIDAD_SEMANAS, Decimal(18), "semanas", _CARGA, None, "Ley 1822/2017", _OBS_CARGA),
    (C.LICENCIA_LUTO_DIAS_HABILES, Decimal(5), "dias_habiles", _CARGA, None, "Ley 1280/2009", _OBS_CARGA),
    (
        C.CUOTA_SENA_TRABAJADORES_POR_APRENDIZ,
        Decimal(20),
        "trabajadores",
        _CARGA,
        None,
        "Ley 789/2002 art. 33",
        _OBS_CARGA,
    ),
    (C.SALARIO_INTEGRAL_MIN_SMLMV, Decimal(13), "smlmv", _CARGA, None, "CST art. 132", _OBS_CARGA),
    (
        C.CUOTA_SENA_MINIMO_TRABAJADORES,
        Decimal(15),
        "trabajadores",
        _CARGA,
        None,
        "Ley 789/2002 art. 33",
        _OBS_CARGA,
    ),
    (
        C.CUOTA_SENA_FRACCION_ADICIONAL,
        Decimal(10),
        "trabajadores",
        _CARGA,
        None,
        "Ley 789/2002 art. 33",
        _OBS_CARGA,
    ),
    (C.DOTACION_TOPE_SMLMV, Decimal(2), "smlmv", _CARGA, None, "CST art. 230", _OBS_CARGA),
    (C.VACACIONES_MIN_DIAS_CONTINUOS, Decimal(6), "dias_habiles", _CARGA, None, "CST art. 190", _OBS_CARGA),
    (
        C.DIAS_ANIO_COMERCIAL,
        Decimal(360),
        "dias",
        _CARGA,
        None,
        "Año comercial de liquidación laboral",
        _OBS_CARGA,
    ),
    (C.INCAP_DIA_INICIO_AFP, Decimal(181), "dia", _CARGA, None, "Ley 962/2005 art. 52", _OBS_CARGA),
    (
        C.INCAP_DIA_FIN_AFP,
        Decimal(540),
        "dia",
        _CARGA,
        None,
        "Ley 962/2005 art. 52; Decreto 1333/2018",
        _OBS_CARGA,
    ),
    (
        C.INCAP_PRORROGA_MAX_INTERRUPCION_DIAS,
        Decimal(30),
        "dias",
        _CARGA,
        None,
        "Decreto 1427/2022",
        _OBS_CARGA,
    ),
    (C.INCAP_LABORAL_PORCENTAJE, Decimal(1), "fraccion", _CARGA, None, "Ley 776/2002 art. 3", _OBS_CARGA),
    (
        C.LICENCIA_PATERNIDAD_SEMANAS,
        Decimal(2),
        "semanas",
        _CARGA,
        None,
        "Ley 2114/2021",
        "La ley prevé una ampliación gradual: verificar el valor vigente",
    ),
    (C.DOTACION_ANTIGUEDAD_MIN_MESES, Decimal(3), "meses", _CARGA, None, "CST art. 230", _OBS_CARGA),
    (C.DOTACION_FECHAS_ENTREGA, "04-30,08-31,12-20", "fechas", _CARGA, None, "CST art. 230", _OBS_CARGA),
    (
        C.EXAMEN_EGRESO_DIAS_HABILES,
        Decimal(5),
        "dias_habiles",
        _CARGA,
        None,
        "Res. 2346/2007 art. 6",
        _OBS_CARGA,
    ),
    (
        C.PSICOSOCIAL_MESES_RIESGO_ALTO,
        Decimal(12),
        "meses",
        _CARGA,
        None,
        "Res. 2764/2022 art. 3",
        _OBS_CARGA,
    ),
    (
        C.PSICOSOCIAL_MESES_RIESGO_MEDIO_BAJO,
        Decimal(24),
        "meses",
        _CARGA,
        None,
        "Res. 2764/2022 art. 3",
        _OBS_CARGA,
    ),
]

# El SMLMV de cada año nuevo se registra por POST /api/v1/parametros/smlmv con su decreto.
SMLMV = [(2025, Decimal("1423500"), Decimal("200000"), "Decreto 1572/2024 y 1573/2024")]
