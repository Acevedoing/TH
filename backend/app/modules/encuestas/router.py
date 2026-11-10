import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.encuestas import schemas as s
from app.modules.encuestas import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/encuestas", tags=["Encuestas"])

Gestionar = Annotated[Principal, Depends(requiere("encuestas:gestionar", Alcance.EMPRESA))]
VerResultados = Annotated[Principal, Depends(requiere("encuesta_resultado:ver", Alcance.EMPRESA))]
Responder = Annotated[Principal, Depends(requiere("encuestas:responder"))]


@router.get("/plantillas")
async def plantillas(_: Gestionar):
    return service.plantillas()


@router.get("", response_model=list[s.EncuestaOut])
async def listar(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_encuestas(session, empresa_id)


@router.post("", response_model=s.EncuestaOut, status_code=status.HTTP_201_CREATED)
async def crear(datos: s.EncuestaIn, _: Gestionar, session: SessionDep):
    return await service.crear_encuesta(session, datos)


@router.post(
    "/{encuesta_id}/aplicaciones", response_model=s.AplicacionOut, status_code=status.HTTP_201_CREATED
)
async def lanzar(encuesta_id: uuid.UUID, datos: s.LanzarIn, _: Gestionar, session: SessionDep):
    return await service.lanzar(session, encuesta_id, datos)


@router.get("/aplicaciones", response_model=list[s.AplicacionOut])
async def aplicaciones(_: VerResultados, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_aplicaciones(session, empresa_id)


@router.post("/aplicaciones/{aplicacion_id}/cerrar", response_model=s.AplicacionOut)
async def cerrar(aplicacion_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.cerrar(session, aplicacion_id)


@router.get("/aplicaciones/{aplicacion_id}/resultados", response_model=s.Resultados)
async def resultados(
    aplicacion_id: uuid.UUID,
    _: VerResultados,
    session: SessionDep,
    segmentar_por: Literal["area", "sede", "antiguedad"] | None = None,
):
    return await service.resultados(session, aplicacion_id, segmentar_por)


@router.get("/aplicaciones/{aplicacion_id}/respuestas", response_model=list[s.RespuestaIdentificadaOut])
async def respuestas(aplicacion_id: uuid.UUID, _: VerResultados, session: SessionDep):
    return await service.respuestas_identificadas(session, aplicacion_id)


@router.get("/mias", response_model=list[s.EncuestaPendiente])
async def mias(principal: Responder, session: SessionDep):
    return await service.mis_encuestas(session, principal, date.today())


@router.post("/aplicaciones/{aplicacion_id}/responder", status_code=status.HTTP_204_NO_CONTENT)
async def responder(
    aplicacion_id: uuid.UUID, datos: s.ResponderIn, principal: Responder, session: SessionDep
):
    await service.responder(session, principal, aplicacion_id, datos, date.today())
