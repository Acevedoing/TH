import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import SessionDep
from app.modules.personas import schemas as s
from app.modules.personas import service
from app.modules.seguridad.dependencias import PrincipalDep

router = APIRouter(prefix="/personas", tags=["Personas"])


@router.get("/directorio", response_model=list[s.Persona])
async def directorio(
    principal: PrincipalDep,
    session: SessionDep,
    empresa_id: uuid.UUID | None = None,
    buscar: Annotated[str | None, Query(max_length=100)] = None,
):
    """Directorio y organigrama: datos corporativos de quienes tienen contrato vigente."""
    return await service.directorio(session, principal, empresa_id, buscar)


@router.get("/buscar", response_model=list[s.Resultado])
async def buscar(
    principal: PrincipalDep,
    session: SessionDep,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    empresa_id: uuid.UUID | None = None,
):
    return await service.buscar(session, principal, empresa_id, q)


@router.get("/{colaborador_id}/resumen", response_model=s.Resumen)
async def resumen(colaborador_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.resumen(session, principal, colaborador_id, date.today())


@router.get("/{colaborador_id}/linea-tiempo", response_model=list[s.Evento])
async def linea_tiempo(colaborador_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.linea_tiempo(session, principal, colaborador_id)
