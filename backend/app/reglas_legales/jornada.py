"""Clasificación de horas trabajadas en conceptos de recargo y hora extra (CST arts. 168–179,
Ley 2466/2025). Funciones puras: los porcentajes y la franja nocturna llegan resueltos por fecha."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum

DOS_DECIMALES = Decimal("0.01")


class Concepto(StrEnum):
    HOD = "HOD"  # hora ordinaria diurna (sin recargo)
    RN = "RN"  # recargo nocturno
    RDD = "RDD"  # recargo dominical/festivo diurno
    RDN = "RDN"  # recargo dominical/festivo nocturno
    HED = "HED"  # hora extra diurna
    HEN = "HEN"  # hora extra nocturna
    HEDD = "HEDD"  # hora extra dominical/festiva diurna
    HEDN = "HEDN"  # hora extra dominical/festiva nocturna


_ORDINARIAS = {
    (False, False): Concepto.HOD,
    (False, True): Concepto.RN,
    (True, False): Concepto.RDD,
    (True, True): Concepto.RDN,
}
_EXTRAS = {
    (False, False): Concepto.HED,
    (False, True): Concepto.HEN,
    (True, False): Concepto.HEDD,
    (True, True): Concepto.HEDN,
}


@dataclass(frozen=True)
class ParamsJornada:
    inicio_nocturno: time
    fin_nocturno: time
    recargo_nocturno: Decimal
    recargo_dominical: Decimal
    extra_diurna: Decimal
    extra_nocturna: Decimal


def porcentaje(concepto: Concepto, p: ParamsJornada) -> Decimal:
    """Porcentaje adicional sobre la hora ordinaria; los recargos se acumulan."""
    return {
        Concepto.HOD: Decimal(0),
        Concepto.RN: p.recargo_nocturno,
        Concepto.RDD: p.recargo_dominical,
        Concepto.RDN: p.recargo_dominical + p.recargo_nocturno,
        Concepto.HED: p.extra_diurna,
        Concepto.HEN: p.extra_nocturna,
        Concepto.HEDD: p.recargo_dominical + p.extra_diurna,
        Concepto.HEDN: p.recargo_dominical + p.extra_nocturna,
    }[concepto]


def es_nocturna(t: time, p: ParamsJornada) -> bool:
    if p.inicio_nocturno > p.fin_nocturno:  # la franja cruza la medianoche
        return t >= p.inicio_nocturno or t < p.fin_nocturno
    return p.inicio_nocturno <= t < p.fin_nocturno


def intervalo(fecha: date, hora_inicio: time, hora_fin: time) -> tuple[datetime, datetime]:
    """Si la hora de fin es menor o igual a la de inicio, el turno termina al día siguiente."""
    inicio = datetime.combine(fecha, hora_inicio)
    fin = datetime.combine(fecha, hora_fin)
    if fin <= inicio:
        fin += timedelta(days=1)
    return inicio, fin


def clasificar(
    inicio: datetime,
    fin: datetime,
    es_extra: bool,
    festivos: set[date],
    params_por_fecha: Mapping[date, ParamsJornada],
) -> dict[Concepto, Decimal]:
    """Horas por concepto. Cada minuto se clasifica con los parámetros vigentes en su propia fecha,
    así un turno que cruza un cambio de norma o la medianoche de un domingo queda bien liquidado."""
    tabla = _EXTRAS if es_extra else _ORDINARIAS
    minutos: dict[Concepto, int] = {}
    momento = inicio
    while momento < fin:
        dia = momento.date()
        p = params_por_fecha[dia]
        dominical = dia.weekday() == 6 or dia in festivos
        concepto = tabla[(dominical, es_nocturna(momento.time(), p))]
        minutos[concepto] = minutos.get(concepto, 0) + 1
        momento += timedelta(minutes=1)
    return {c: (Decimal(m) / 60).quantize(DOS_DECIMALES) for c, m in minutos.items()}


def validar_limite_extras(
    extras_dia: Decimal, extras_semana: Decimal, max_dia: Decimal, max_semana: Decimal
) -> list[str]:
    errores = []
    if extras_dia > max_dia:
        errores.append(f"Supera el máximo de {max_dia} horas extra diarias ({extras_dia} h)")
    if extras_semana > max_semana:
        errores.append(f"Supera el máximo de {max_semana} horas extra semanales ({extras_semana} h)")
    return errores
