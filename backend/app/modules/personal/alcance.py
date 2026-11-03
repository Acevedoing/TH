"""Traduce el alcance de un permiso a un filtro SQL sobre colaboradores.

equipo -> colaboradores cuyo contrato vigente tiene como jefe inmediato al usuario.
area / sede -> colaboradores con contrato vigente en el área / sede otorgada.
propio -> solo el colaborador vinculado al usuario.
"""

from sqlalchemy import ColumnElement, and_, exists, false, or_, select

from app.core.errors import Prohibido
from app.core.rbac import Alcance, Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.personal.models import Colaborador


def _con_contrato_vigente(*condiciones: ColumnElement) -> ColumnElement:
    return exists(
        select(Contrato.id).where(
            Contrato.colaborador_id == Colaborador.id,
            Contrato.estado == EstadoContrato.VIGENTE,
            *condiciones,
        )
    )


def filtro_colaboradores(principal: Principal, permiso: str) -> ColumnElement | None:
    """None = sin restricción (alcance empresa)."""
    otorgados = principal.permisos.get(permiso)
    if not otorgados:
        raise Prohibido(f"No tiene el permiso '{permiso}'", codigo="sin_permiso")
    if any(o.alcance == Alcance.EMPRESA for o in otorgados):
        return None

    yo = principal.colaborador_id
    condiciones: list[ColumnElement] = [Colaborador.id == yo] if yo else []
    for o in otorgados:
        if o.alcance == Alcance.EQUIPO and yo:
            condiciones.append(_con_contrato_vigente(Contrato.jefe_inmediato_id == yo))
        elif o.alcance == Alcance.AREA and o.ref_id:
            condiciones.append(_con_contrato_vigente(Contrato.area_id == o.ref_id))
        elif o.alcance == Alcance.SEDE and o.ref_id:
            condiciones.append(_con_contrato_vigente(Contrato.sede_id == o.ref_id))
    return or_(*condiciones) if condiciones else false()


def con_filtro(consulta, principal: Principal, permiso: str):
    filtro = filtro_colaboradores(principal, permiso)
    return consulta if filtro is None else consulta.where(and_(filtro))
