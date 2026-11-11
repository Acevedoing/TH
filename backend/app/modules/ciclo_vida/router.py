import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.ciclo_vida import schemas as s
from app.modules.ciclo_vida import service
from app.modules.ciclo_vida.models import EstadoProceso, TipoProceso
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/ciclo-vida", tags=["Ciclo de vida"])
analitica_router = APIRouter(prefix="/analitica", tags=["Analítica"])

Gestionar = Annotated[Principal, Depends(requiere("ciclo_vida:gestionar", Alcance.EMPRESA))]
FirmarPaz = Annotated[Principal, Depends(requiere("paz_salvo:aprobar", Alcance.EQUIPO))]
VerAnalitica = Annotated[Principal, Depends(requiere("analitica:ver", Alcance.EMPRESA))]


@router.get("/plantillas", response_model=list[s.PlantillaOut])
async def plantillas(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_plantillas(session, empresa_id)


@router.get("/plantillas/por-defecto", response_model=dict[str, list[s.PlantillaTareaIn]])
async def plantillas_por_defecto(_: Gestionar):
    return service.plantillas_por_defecto()


@router.post("/plantillas", response_model=s.PlantillaOut, status_code=status.HTTP_201_CREATED)
async def crear_plantilla(datos: s.PlantillaIn, _: Gestionar, session: SessionDep):
    return await service.crear_plantilla(session, datos)


@router.delete("/plantillas/{plantilla_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirar_plantilla(plantilla_id: uuid.UUID, _: Gestionar, session: SessionDep):
    await service.retirar_plantilla(session, plantilla_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/procesos", response_model=list[s.ProcesoResumen])
async def procesos(
    _: Gestionar,
    session: SessionDep,
    empresa_id: uuid.UUID,
    tipo: TipoProceso | None = None,
    estado: EstadoProceso | None = None,
):
    return await service.listar_procesos(session, empresa_id, date.today(), tipo, estado)


@router.get("/procesos/{proceso_id}", response_model=s.ProcesoDetalle)
async def detalle(proceso_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.detalle(session, proceso_id, date.today())


@router.post("/procesos/{proceso_id}/cerrar", response_model=s.ProcesoDetalle)
async def cerrar(proceso_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.cerrar_proceso(session, proceso_id, date.today())


@router.patch("/tareas/{tarea_id}", status_code=status.HTTP_204_NO_CONTENT)
async def actualizar_tarea(
    tarea_id: uuid.UUID, datos: s.TareaActualizar, principal: Gestionar, session: SessionDep
):
    await service.actualizar_tarea(session, principal, tarea_id, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/paz-salvo/pendientes", response_model=list[s.PazSalvoOut])
async def paz_salvo_pendientes(principal: FirmarPaz, session: SessionDep):
    return await service.paz_salvos_pendientes(session, principal)


@router.post("/paz-salvo/{paz_id}/firmar", response_model=s.PazSalvoOut)
async def firmar_paz_salvo(paz_id: uuid.UUID, datos: s.PazSalvoIn, principal: FirmarPaz, session: SessionDep):
    return await service.firmar_paz_salvo(session, principal, paz_id, datos)


@router.get("/activos", response_model=list[s.ActivoOut])
async def activos(_: Gestionar, session: SessionDep, colaborador_id: uuid.UUID):
    return await service.listar_activos(session, colaborador_id)


@router.post("/activos", response_model=s.ActivoOut, status_code=status.HTTP_201_CREATED)
async def asignar_activo(datos: s.ActivoIn, _: Gestionar, session: SessionDep):
    return await service.asignar_activo(session, datos)


@router.post("/activos/{activo_id}/devolucion", response_model=s.ActivoOut)
async def devolver_activo(activo_id: uuid.UUID, datos: s.DevolucionIn, _: Gestionar, session: SessionDep):
    return await service.devolver_activo(session, activo_id, datos)


@router.get("/accesos", response_model=list[s.AccesoOut])
async def accesos(_: Gestionar, session: SessionDep, colaborador_id: uuid.UUID):
    return await service.listar_accesos(session, colaborador_id)


@router.post("/accesos", response_model=s.AccesoOut, status_code=status.HTTP_201_CREATED)
async def otorgar_acceso(datos: s.AccesoIn, _: Gestionar, session: SessionDep):
    return await service.otorgar_acceso(session, datos)


@router.post("/accesos/{acceso_id}/bloqueo", response_model=s.AccesoOut)
async def bloquear_acceso(acceso_id: uuid.UUID, datos: s.BloqueoIn, _: Gestionar, session: SessionDep):
    return await service.bloquear_acceso(session, acceso_id, datos)


@analitica_router.get("/rotacion", response_model=s.Rotacion)
async def rotacion(
    _: VerAnalitica,
    session: SessionDep,
    empresa_id: uuid.UUID,
    anio: Annotated[int, Query(ge=2000, le=2100)],
):
    return await service.rotacion(session, empresa_id, anio, date.today())
