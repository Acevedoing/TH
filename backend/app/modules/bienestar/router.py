import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.bienestar import schemas as s
from app.modules.bienestar import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/bienestar", tags=["Bienestar"])

Gestionar = Annotated[Principal, Depends(requiere("bienestar:gestionar", Alcance.EMPRESA))]


@router.get("/planes", response_model=list[s.PlanOut])
async def planes(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_planes(session, empresa_id)


@router.post("/planes", response_model=s.PlanOut, status_code=status.HTTP_201_CREATED)
async def crear_plan(datos: s.PlanIn, _: Gestionar, session: SessionDep):
    return await service.crear_plan(session, datos)


@router.get("/planes/{plan_id}/actividades", response_model=list[s.ActividadOut])
async def actividades(plan_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.listar_actividades(session, plan_id)


@router.post("/actividades", response_model=s.ActividadOut, status_code=status.HTTP_201_CREATED)
async def crear_actividad(datos: s.ActividadIn, _: Gestionar, session: SessionDep):
    return await service.crear_actividad(session, datos)


@router.patch("/actividades/{actividad_id}", response_model=s.ActividadOut)
async def actualizar_actividad(
    actividad_id: uuid.UUID, datos: s.ActividadActualizar, _: Gestionar, session: SessionDep
):
    return await service.actualizar_actividad(session, actividad_id, datos, date.today())


@router.get("/actividades/{actividad_id}/asistentes", response_model=list[s.AsistenteOut])
async def asistentes(actividad_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.asistentes(session, actividad_id)


@router.post("/actividades/{actividad_id}/asistentes", response_model=list[s.AsistenteOut])
async def registrar_asistencia(
    actividad_id: uuid.UUID, datos: s.AsistenciaIn, _: Gestionar, session: SessionDep
):
    return await service.registrar_asistencia(session, actividad_id, datos)


@router.post("/actividades/{actividad_id}/satisfaccion", response_model=s.ActividadOut)
async def satisfaccion(actividad_id: uuid.UUID, datos: s.SatisfaccionIn, _: Gestionar, session: SessionDep):
    return await service.lanzar_satisfaccion(session, actividad_id, datos, date.today())


@router.get("/beneficios", response_model=list[s.BeneficioOut])
async def beneficios(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_beneficios(session, empresa_id)


@router.post("/beneficios", response_model=s.BeneficioOut, status_code=status.HTTP_201_CREATED)
async def crear_beneficio(datos: s.BeneficioIn, _: Gestionar, session: SessionDep):
    return await service.crear_beneficio(session, datos)


@router.get("/otorgados", response_model=list[s.OtorgadoOut])
async def otorgados(
    _: Gestionar,
    session: SessionDep,
    empresa_id: uuid.UUID,
    anio: Annotated[int, Query(ge=2000, le=2100)],
    colaborador_id: uuid.UUID | None = None,
):
    return await service.listar_otorgados(session, empresa_id, anio, colaborador_id)


@router.post("/otorgados", response_model=s.OtorgadoOut, status_code=status.HTTP_201_CREATED)
async def otorgar(datos: s.OtorgarIn, _: Gestionar, session: SessionDep):
    return await service.otorgar(session, datos)


@router.post("/otorgados/{otorgado_id}/anular", status_code=status.HTTP_204_NO_CONTENT)
async def anular(otorgado_id: uuid.UUID, _: Gestionar, session: SessionDep):
    await service.anular_otorgado(session, otorgado_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
