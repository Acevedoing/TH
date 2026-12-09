"""Asistencia: de las marcas de entrada y salida a la jornada del día. Funciones puras.

Las horas que superan la jornada ordinaria diaria pactada son candidatas a horas extra; solo se
liquidan como tales si el jefe las autoriza (el trabajo suplementario requiere autorización).
"""

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

DOS = Decimal("0.01")


@dataclass(frozen=True)
class Marca:
    tipo: str  # entrada | salida
    instante: datetime  # hora local de Colombia, sin zona


@dataclass
class Jornada:
    fecha: date
    intervalos: list[tuple[datetime, datetime]] = field(default_factory=list)
    incompleta: bool = False
    observaciones: list[str] = field(default_factory=list)

    @property
    def minutos(self) -> int:
        return sum(int((fin - inicio).total_seconds() // 60) for inicio, fin in self.intervalos)

    @property
    def horas(self) -> Decimal:
        return (Decimal(self.minutos) / 60).quantize(DOS, ROUND_HALF_UP)


def emparejar(marcas: list[Marca], fecha: date) -> Jornada:
    """Arma la jornada de `fecha`: cada entrada de ese día se cierra con la siguiente salida, aunque
    sea del día siguiente (turno nocturno). Las salidas previas a la primera entrada pertenecen a la
    jornada anterior y se ignoran; las entradas de otro día no cuentan."""
    jornada = Jornada(fecha=fecha)
    abierta: datetime | None = None
    for m in sorted(marcas, key=lambda x: x.instante):
        if m.tipo == "entrada":
            if m.instante.date() != fecha:
                if abierta is None:
                    continue
                break  # empieza otra jornada; la abierta queda sin salida
            if abierta is not None:
                jornada.observaciones.append(
                    f"Entrada de las {abierta:%H:%M} sin salida antes de otra entrada"
                )
                jornada.incompleta = True
            abierta = m.instante
        elif abierta is not None:
            jornada.intervalos.append((abierta, m.instante))
            abierta = None
        elif jornada.intervalos:
            jornada.observaciones.append(f"Salida de las {m.instante:%H:%M} sin entrada")
    if abierta is not None:
        jornada.incompleta = True
        jornada.observaciones.append(f"Entrada de las {abierta:%H:%M} sin salida")
    return jornada


def horas_ordinarias_diarias(horas_semanales: Decimal, sabado_laboral: bool) -> Decimal:
    """Jornada ordinaria diaria según lo pactado en el contrato (no un valor legal fijo)."""
    return (horas_semanales / (6 if sabado_laboral else 5)).quantize(DOS, ROUND_HALF_UP)


def segmentos(
    intervalos: list[tuple[datetime, datetime]], ordinarias: Decimal
) -> list[tuple[datetime, datetime, bool]]:
    """Parte los intervalos trabajados en tramos (inicio, fin, es_extra): las primeras `ordinarias`
    horas del día son ordinarias y el resto, extra."""
    restante = timedelta(minutes=int(ordinarias * 60))
    salida: list[tuple[datetime, datetime, bool]] = []
    for inicio, fin in sorted(intervalos):
        if restante > timedelta(0):
            corte = min(fin, inicio + restante)
            salida.append((inicio, corte, False))
            restante -= corte - inicio
            inicio = corte
        if inicio < fin:
            salida.append((inicio, fin, True))
    return salida


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia sobre la superficie terrestre (haversine), en metros."""
    radio = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radio * math.asin(math.sqrt(a))


def siguiente_tipo(ultima: Marca | None, ahora: datetime, max_turno: timedelta = timedelta(hours=16)) -> str:
    """Si la última marca es una entrada reciente, toca salida; en cualquier otro caso, entrada."""
    if ultima and ultima.tipo == "entrada" and ahora - ultima.instante <= max_turno:
        return "salida"
    return "entrada"
