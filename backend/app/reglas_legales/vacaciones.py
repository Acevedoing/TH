"""Vacaciones (CST arts. 186–190). Funciones puras."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

DOS_DECIMALES = Decimal("0.01")


def dias_servicio_360(inicio: date, corte: date) -> int:
    """Días de servicio en año comercial de 360 días (meses de 30), ambos extremos incluidos."""
    if corte < inicio:
        return 0
    d1, d2 = min(inicio.day, 30), min(corte.day, 30)
    return (corte.year - inicio.year) * 360 + (corte.month - inicio.month) * 30 + (d2 - d1) + 1


@dataclass(frozen=True)
class SaldoVacaciones:
    dias_servicio: int
    dias_no_computables: int  # licencias no remuneradas y suspensiones (CST art. 51)
    causados: Decimal
    disfrutados: Decimal
    saldo: Decimal


def saldo_vacaciones(
    ingreso: date,
    corte: date,
    dias_por_anio: Decimal,
    dias_anio: int,
    dias_no_computables: int,
    disfrutados: Decimal,
) -> SaldoVacaciones:
    servicio = dias_servicio_360(ingreso, corte)
    computables = max(servicio - dias_no_computables, 0)
    causados = (dias_por_anio * computables / dias_anio).quantize(DOS_DECIMALES)
    return SaldoVacaciones(servicio, dias_no_computables, causados, disfrutados, causados - disfrutados)


def validar_vacaciones(
    dias_solicitados: Decimal, saldo_disponible: Decimal, minimo_continuo: int
) -> list[str]:
    """Devuelve advertencias; lanza ValueError si la solicitud supera el saldo."""
    if dias_solicitados > saldo_disponible:
        raise ValueError(
            f"Solicita {dias_solicitados} días hábiles y el saldo disponible es {saldo_disponible}"
        )
    if dias_solicitados < minimo_continuo:
        return [
            f"El trabajador debe disfrutar cada año al menos {minimo_continuo} días hábiles continuos (CST art. 190)"
        ]
    return []
