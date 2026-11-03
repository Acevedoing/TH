"""Resolución de vigencias de parámetros legales (funciones puras)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Protocol


class ConVigencia(Protocol):
    id: Any
    vigente_desde: date
    vigente_hasta: date | None


class VigenciaSolapada(ValueError):
    pass


def contiene(v: ConVigencia, fecha: date) -> bool:
    return v.vigente_desde <= fecha and (v.vigente_hasta is None or fecha <= v.vigente_hasta)


def resolver_vigente[V: ConVigencia](vigencias: Iterable[V], fecha: date) -> V | None:
    candidatas = [v for v in vigencias if contiene(v, fecha)]
    if len(candidatas) > 1:
        raise VigenciaSolapada(f"Hay {len(candidatas)} vigencias para {fecha}")
    return candidatas[0] if candidatas else None


@dataclass(frozen=True)
class PlanVigencia:
    cerrar_id: Any | None  # vigencia abierta que se cierra el día anterior a la nueva
    cerrar_hasta: date | None


def planificar_nueva_vigencia[V: ConVigencia](
    existentes: list[V], desde: date, hasta: date | None
) -> PlanVigencia:
    """Valida que la nueva vigencia no se solape. Si cae dentro de una vigencia abierta, la cierra."""
    if hasta is not None and hasta < desde:
        raise VigenciaSolapada("vigente_hasta no puede ser anterior a vigente_desde")

    actual = resolver_vigente(existentes, desde)
    if actual is not None and (actual.vigente_hasta is not None or actual.vigente_desde == desde):
        raise VigenciaSolapada(f"Ya existe una vigencia que cubre {desde}")

    posteriores = sorted((v for v in existentes if v.vigente_desde > desde), key=lambda v: v.vigente_desde)
    if posteriores and (hasta is None or hasta >= posteriores[0].vigente_desde):
        raise VigenciaSolapada(f"Se solapa con la vigencia que inicia {posteriores[0].vigente_desde}")

    if actual is None:
        return PlanVigencia(None, None)
    return PlanVigencia(actual.id, desde - timedelta(days=1))
