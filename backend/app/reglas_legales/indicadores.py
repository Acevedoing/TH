"""Indicadores de personas (Fase 1, módulo de analítica). Funciones puras.

- Rotación: IR = retiros del periodo ÷ planta promedio ((inicio + fin) / 2) × 100.
- Ausentismo: IA = horas de ausencia ÷ horas programadas × 100 (insumo de los indicadores del
  SG-SST, Decreto 1072 de 2015 y Resolución 0312 de 2019).
"""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

DOS = Decimal("0.01")


def tasa(numerador: Decimal | int, denominador: Decimal | int) -> Decimal | None:
    if not denominador:
        return None
    return (Decimal(numerador) * 100 / Decimal(denominador)).quantize(DOS, ROUND_HALF_UP)


def planta_promedio(inicio: int, fin: int) -> Decimal:
    return Decimal(inicio + fin) / 2


def dias_laborables(desde: date, hasta: date, festivos: set[date], sabado_laboral: bool) -> int:
    """Días de trabajo programado entre dos fechas (inclusive): sin domingos ni festivos, y sin
    sábados si la jornada pactada no los incluye."""
    dias, d = 0, desde
    while d <= hasta:
        if d.weekday() != 6 and d not in festivos and (sabado_laboral or d.weekday() != 5):
            dias += 1
        d += timedelta(days=1)
    return dias


def interseccion(a_desde: date, a_hasta: date, b_desde: date, b_hasta: date) -> tuple[date, date] | None:
    desde, hasta = max(a_desde, b_desde), min(a_hasta, b_hasta)
    return (desde, hasta) if desde <= hasta else None
