import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.analitica import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/analitica", tags=["Analítica"])

VerAnalitica = Annotated[Principal, Depends(requiere("analitica:ver", Alcance.EMPRESA))]


@router.get("/tablero", response_model=service.Tablero)
async def tablero(
    _: VerAnalitica,
    session: SessionDep,
    empresa_id: uuid.UUID,
    desde: date,
    hasta: date,
    area_id: uuid.UUID | None = None,
):
    """Indicadores agregados de personas del periodo, con tendencia de los últimos 12 meses."""
    return await service.tablero(session, empresa_id, desde, hasta, area_id, date.today())
