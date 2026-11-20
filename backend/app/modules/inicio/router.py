import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.inicio import schemas as s
from app.modules.inicio import service
from app.modules.seguridad.dependencias import PrincipalDep, requiere

router = APIRouter(prefix="/inicio", tags=["Inicio"])

Configurar = Annotated[Principal, Depends(requiere("colaboradores:gestionar", Alcance.EMPRESA))]


@router.get("/pendientes", response_model=list[s.Pendiente])
async def pendientes(principal: PrincipalDep, session: SessionDep, empresa_id: uuid.UUID | None = None):
    """Todo lo que espera al usuario, de todos los módulos y según sus permisos."""
    return await service.pendientes(session, principal, empresa_id, date.today())


@router.get("/configuracion", response_model=s.EstadoConfiguracion)
async def configuracion(_: Configurar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.configuracion(session, empresa_id, date.today())
