import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.seguridad.dependencias import requiere
from app.modules.sst import schemas as s
from app.modules.sst import service
from app.modules.sst.models import EstadoOrden, MomentoExamen

router = APIRouter(prefix="/sst", tags=["SST"])

Examenes = Annotated[Principal, Depends(requiere("examenes_medicos:gestionar", Alcance.EMPRESA))]
Sensibles = Annotated[Principal, Depends(requiere("datos_sensibles:leer", Alcance.EMPRESA))]
Gestionar = Annotated[Principal, Depends(requiere("sst:gestionar", Alcance.EMPRESA))]
Leer = Annotated[Principal, Depends(requiere("sst:leer", Alcance.EMPRESA))]

# ---------- exámenes ----------


@router.get("/examenes", response_model=list[s.OrdenOut])
async def ordenes(
    _: Examenes,
    session: SessionDep,
    empresa_id: uuid.UUID,
    estado: EstadoOrden | None = None,
    momento: MomentoExamen | None = None,
    colaborador_id: uuid.UUID | None = None,
):
    return await service.listar_ordenes(session, empresa_id, date.today(), estado, momento, colaborador_id)


@router.post("/examenes", response_model=s.OrdenOut, status_code=status.HTTP_201_CREATED)
async def crear_orden(datos: s.OrdenIn, _: Examenes, session: SessionDep):
    return await service.crear_orden(session, datos, date.today())


@router.post("/examenes/{orden_id}/resultado", response_model=s.OrdenOut)
async def resultado(orden_id: uuid.UUID, datos: s.ResultadoIn, _: Examenes, session: SessionDep):
    return await service.registrar_resultado(session, orden_id, datos, date.today())


@router.post("/examenes/{orden_id}/anular", response_model=s.OrdenOut)
async def anular(orden_id: uuid.UUID, datos: s.AnularIn, _: Examenes, session: SessionDep):
    return await service.anular_orden(session, orden_id, datos, date.today())


@router.post("/examenes/{orden_id}/recomendaciones", response_model=s.RecomendacionesOut)
async def recomendaciones(
    orden_id: uuid.UUID, datos: s.Sensible, _: Examenes, principal: Sensibles, session: SessionDep
):
    return await service.leer_recomendaciones(session, principal, orden_id, datos.finalidad)


@router.get("/alertas", response_model=s.AlertasSst)
async def alertas(
    _: Examenes, session: SessionDep, empresa_id: uuid.UUID, dias: Annotated[int, Query(ge=1, le=180)] = 30
):
    return await service.alertas(session, empresa_id, date.today(), dias)


# ---------- restricciones ----------


@router.get("/restricciones", response_model=list[s.RestriccionOut])
async def restricciones(_: Examenes, session: SessionDep, empresa_id: uuid.UUID, solo_vigentes: bool = True):
    return await service.listar_restricciones(session, empresa_id, date.today(), solo_vigentes)


@router.post("/restricciones", response_model=s.RestriccionOut, status_code=status.HTTP_201_CREATED)
async def crear_restriccion(datos: s.RestriccionIn, _: Examenes, session: SessionDep):
    return await service.crear_restriccion(session, datos, date.today())


@router.post("/restricciones/{restriccion_id}/leer", response_model=s.RestriccionDetalle)
async def leer_restriccion(
    restriccion_id: uuid.UUID, datos: s.Sensible, _: Examenes, principal: Sensibles, session: SessionDep
):
    return await service.leer_restriccion(session, principal, restriccion_id, datos.finalidad)


@router.post("/restricciones/{restriccion_id}/seguimiento", status_code=status.HTTP_204_NO_CONTENT)
async def seguimiento(
    restriccion_id: uuid.UUID, datos: s.SeguimientoIn, _: Examenes, __: Sensibles, session: SessionDep
):
    await service.seguimiento_restriccion(session, restriccion_id, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- dotación y EPP ----------


@router.get("/elementos", response_model=list[s.ElementoOut])
async def elementos(_: Leer, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_elementos(session, empresa_id)


@router.post("/elementos", response_model=s.ElementoOut, status_code=status.HTTP_201_CREATED)
async def crear_elemento(datos: s.ElementoIn, _: Gestionar, session: SessionDep):
    return await service.crear_elemento(session, datos)


@router.get("/matriz", response_model=list[s.MatrizOut])
async def matriz(_: Leer, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_matriz(session, empresa_id)


@router.post("/matriz", status_code=status.HTTP_204_NO_CONTENT)
async def agregar_matriz(datos: s.MatrizIn, _: Gestionar, session: SessionDep):
    await service.agregar_matriz(session, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/matriz/{matriz_id}", status_code=status.HTTP_204_NO_CONTENT)
async def quitar_matriz(matriz_id: uuid.UUID, _: Gestionar, session: SessionDep):
    await service.quitar_matriz(session, matriz_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/dotacion", response_model=s.PeriodoDotacion)
async def dotacion(
    _: Leer,
    session: SessionDep,
    empresa_id: uuid.UUID,
    anio: Annotated[int, Query(ge=2000, le=2100)],
    numero: Annotated[int, Query(ge=1, le=6)],
):
    return await service.periodo_dotacion(session, empresa_id, anio, numero)


@router.get("/entregas", response_model=list[s.EntregaOut])
async def entregas(
    _: Leer, session: SessionDep, empresa_id: uuid.UUID, colaborador_id: uuid.UUID | None = None
):
    return await service.listar_entregas(session, empresa_id, colaborador_id)


@router.post("/entregas", response_model=s.EntregaOut, status_code=status.HTTP_201_CREATED)
async def registrar_entrega(datos: s.EntregaIn, _: Gestionar, session: SessionDep):
    return await service.registrar_entrega(session, datos, date.today())


# ---------- batería psicosocial ----------


@router.get("/psicosocial", response_model=list[s.PsicosocialOut])
async def psicosocial(_: Leer, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_psicosocial(session, empresa_id)


@router.post("/psicosocial", response_model=s.PsicosocialOut, status_code=status.HTTP_201_CREATED)
async def crear_psicosocial(datos: s.PsicosocialIn, _: Gestionar, session: SessionDep):
    return await service.crear_psicosocial(session, datos)


@router.post("/psicosocial/{aplicacion_id}/resultados", response_model=s.PsicosocialOut)
async def resultado_psico(
    aplicacion_id: uuid.UUID, datos: s.PsicoResultadoIn, _: Gestionar, session: SessionDep
):
    return await service.agregar_resultado_psico(session, aplicacion_id, datos)


@router.post("/psicosocial/{aplicacion_id}/actividades", response_model=s.PsicosocialOut)
async def actividad(aplicacion_id: uuid.UUID, datos: s.ActividadIn, _: Gestionar, session: SessionDep):
    return await service.agregar_actividad(session, aplicacion_id, datos)


@router.patch("/actividades/{actividad_id}", status_code=status.HTTP_204_NO_CONTENT)
async def actualizar_actividad(
    actividad_id: uuid.UUID, datos: s.ActividadActualizar, _: Gestionar, session: SessionDep
):
    await service.actualizar_actividad(session, actividad_id, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
