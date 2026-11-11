"""Reglas de SST: dotación (CST art. 230), examen de egreso y periodicidad de la batería psicosocial.
Funciones puras: reciben los parámetros ya resueltos con la fecha del hecho."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.reglas_legales.contratos import sumar_meses
from app.reglas_legales.festivos import sumar_dias_habiles

# ---------- dotación ----------


@dataclass(frozen=True)
class ParamsDotacion:
    smlmv: Decimal
    tope_smlmv: Decimal  # DOTACION_TOPE_SMLMV
    antiguedad_min_meses: int  # DOTACION_ANTIGUEDAD_MIN_MESES


@dataclass(frozen=True)
class Elegibilidad:
    elegible: bool
    motivo: str
    tope_salarial: Decimal
    cumple_antiguedad_el: date | None


def fechas_entrega(anio: int, texto: str) -> list[date]:
    """`DOTACION_FECHAS_ENTREGA` ("04-30,08-31,12-20") → fechas límite del año, en orden."""
    fechas = []
    for parte in texto.split(","):
        mes, dia = (int(x) for x in parte.strip().split("-"))
        fechas.append(date(anio, mes, dia))
    return sorted(fechas)


def elegible_dotacion(
    salario: Decimal, ingreso: date | None, fecha_entrega: date, p: ParamsDotacion
) -> Elegibilidad:
    """Tiene derecho quien devenga hasta `tope_smlmv` SMLMV y, a la fecha de la entrega, lleva más de
    `antiguedad_min_meses` meses al servicio del empleador. La dotación no se compensa en dinero."""
    tope = (p.smlmv * p.tope_smlmv).quantize(Decimal("0.01"))
    if ingreso is None:
        return Elegibilidad(False, "Sin fecha de ingreso registrada", tope, None)
    cumple = sumar_meses(ingreso, p.antiguedad_min_meses)
    if salario > tope:
        return Elegibilidad(False, f"Devenga más de {p.tope_smlmv.normalize()} SMLMV", tope, cumple)
    if not cumple < fecha_entrega:
        return Elegibilidad(
            False,
            f"A la fecha de entrega no supera {p.antiguedad_min_meses} meses de antigüedad",
            tope,
            cumple,
        )
    return Elegibilidad(True, "Cumple salario y antigüedad", tope, cumple)


# ---------- exámenes ----------


def limite_examen_egreso(fecha_retiro: date, dias_habiles: int, festivos: set[date]) -> date:
    """El trabajador tiene `dias_habiles` días hábiles desde el retiro para practicarse el examen."""
    return sumar_dias_habiles(fecha_retiro, dias_habiles, festivos)


# ---------- batería psicosocial ----------


class NivelRiesgo(StrEnum):
    SIN_RIESGO = "sin_riesgo"
    BAJO = "bajo"
    MEDIO = "medio"
    ALTO = "alto"
    MUY_ALTO = "muy_alto"


_ALTOS = {NivelRiesgo.ALTO, NivelRiesgo.MUY_ALTO}


def proxima_bateria(
    fecha_aplicacion: date, nivel: NivelRiesgo, meses_alto: int, meses_medio_bajo: int
) -> date:
    """Anual si el riesgo es alto o muy alto; si es medio, bajo o sin riesgo, cada dos años."""
    return sumar_meses(fecha_aplicacion, meses_alto if nivel in _ALTOS else meses_medio_bajo)


def cobertura(evaluados: int, poblacion: int) -> Decimal | None:
    if poblacion <= 0:
        return None
    return (Decimal(evaluados) * 100 / poblacion).quantize(Decimal("0.01"))
