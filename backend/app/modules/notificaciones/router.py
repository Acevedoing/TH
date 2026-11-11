import uuid
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.notificaciones import schemas as s
from app.modules.notificaciones import service
from app.modules.notificaciones.correo import remitente_smtp
from app.modules.seguridad.dependencias import PrincipalDep, requiere

router = APIRouter(prefix="/notificaciones", tags=["Notificaciones"])

Administrar = Annotated[Principal, Depends(requiere("notificaciones:administrar", Alcance.EMPRESA))]


@router.get("", response_model=s.Bandeja)
async def mias(
    principal: PrincipalDep,
    session: SessionDep,
    solo_no_leidas: bool = False,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
):
    return await service.mias(session, principal, solo_no_leidas, limite)


@router.post("/leer-todas", status_code=status.HTTP_204_NO_CONTENT)
async def leer_todas(principal: PrincipalDep, session: SessionDep):
    await service.leer_todas(session, principal)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{notificacion_id}/leer", status_code=status.HTTP_204_NO_CONTENT)
async def leer(notificacion_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    await service.marcar_leida(session, principal, notificacion_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/ejecutar", response_model=s.EjecucionOut)
async def ejecutar(_: Administrar, session: SessionDep):
    """Corre el worker ahora (además de la corrida diaria programada)."""
    hoy = datetime.now(ZoneInfo(get_settings().zona_horaria)).date()
    return await service.ejecutar(session, hoy, "manual", remitente_smtp())


@router.get("/ejecuciones", response_model=list[s.EjecucionOut])
async def ejecuciones(_: Administrar, session: SessionDep):
    return await service.ejecuciones(session)
