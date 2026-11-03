from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.parametros import schemas, service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/parametros", tags=["Parámetros legales"])

Leer = Annotated[Principal, Depends(requiere("parametros:leer"))]
Gestionar = Annotated[Principal, Depends(requiere("parametros:gestionar", Alcance.EMPRESA))]


@router.get("", response_model=list[schemas.ParametroOut])
async def listar(_: Leer, session: SessionDep, codigo: str | None = None, fecha: date | None = None):
    return await service.listar(session, codigo, fecha)


@router.post("", response_model=schemas.ParametroOut, status_code=status.HTTP_201_CREATED)
async def crear_vigencia(datos: schemas.ParametroCrear, _: Gestionar, session: SessionDep):
    return await service.crear_vigencia(session, datos)


@router.get("/festivos", response_model=list[schemas.FestivoOut])
async def listar_festivos(_: Leer, session: SessionDep, anio: Annotated[int, Query(ge=2000, le=2100)]):
    return await service.listar_festivos(session, anio)


@router.post("/festivos/generar", response_model=list[schemas.FestivoOut])
async def generar_festivos(_: Gestionar, session: SessionDep, anio: Annotated[int, Query(ge=2000, le=2100)]):
    return await service.generar_festivos(session, anio)


@router.get("/smlmv", response_model=list[schemas.SmlmvOut])
async def listar_smlmv(_: Leer, session: SessionDep):
    return await service.listar_smlmv(session)


@router.post("/smlmv", response_model=schemas.SmlmvOut, status_code=status.HTTP_201_CREATED)
async def registrar_smlmv(datos: schemas.SmlmvIn, _: Gestionar, session: SessionDep):
    return await service.registrar_smlmv(session, datos)


@router.get("/{codigo}/vigente", response_model=schemas.ParametroOut)
async def vigente(codigo: str, _: Leer, session: SessionDep, fecha: date | None = None):
    return await service.valor_vigente(session, codigo, fecha or date.today())
