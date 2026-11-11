import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.desempeno import schemas as s
from app.modules.desempeno import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/desempeno", tags=["Desempeño"])

Gestionar = Annotated[Principal, Depends(requiere("desempeno:gestionar", Alcance.EMPRESA))]
Evaluar = Annotated[Principal, Depends(requiere("desempeno:evaluar"))]


def _vacio() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- catálogo ----------


@router.get("/competencias", response_model=list[s.CompetenciaOut])
async def competencias(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_competencias(session, empresa_id)


@router.post("/competencias", response_model=s.CompetenciaOut, status_code=status.HTTP_201_CREATED)
async def crear_competencia(datos: s.CompetenciaIn, _: Gestionar, session: SessionDep):
    return await service.crear_competencia(session, datos)


@router.get("/competencias-cargo", response_model=list[s.CompetenciaCargoOut])
async def matriz(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_matriz(session, empresa_id)


@router.post("/competencias-cargo", status_code=status.HTTP_204_NO_CONTENT)
async def asignar(datos: s.CompetenciaCargoIn, _: Gestionar, session: SessionDep):
    await service.asignar_competencia(session, datos)
    return _vacio()


@router.delete("/competencias-cargo/{fila_id}", status_code=status.HTTP_204_NO_CONTENT)
async def quitar(fila_id: uuid.UUID, _: Gestionar, session: SessionDep):
    await service.quitar_competencia(session, fila_id)
    return _vacio()


# ---------- ciclos ----------


@router.get("/ciclos", response_model=list[s.CicloOut])
async def ciclos(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_ciclos(session, empresa_id)


@router.post("/ciclos", response_model=s.CicloOut, status_code=status.HTTP_201_CREATED)
async def crear_ciclo(datos: s.CicloIn, _: Gestionar, session: SessionDep):
    return await service.crear_ciclo(session, datos)


@router.post("/ciclos/{ciclo_id}/lanzar", response_model=s.LanzarOut)
async def lanzar(ciclo_id: uuid.UUID, datos: s.LanzarIn, _: Gestionar, session: SessionDep):
    return await service.lanzar(session, ciclo_id, datos)


@router.post("/ciclos/{ciclo_id}/cerrar", response_model=s.CicloOut)
async def cerrar(ciclo_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.cerrar_ciclo(session, ciclo_id)


@router.get("/ciclos/{ciclo_id}/evaluaciones", response_model=list[s.EvaluacionResumen])
async def evaluaciones(ciclo_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.evaluaciones_ciclo(session, ciclo_id)


# ---------- evaluaciones (gestión o jefe inmediato) ----------


@router.get("/evaluaciones/{evaluacion_id}", response_model=s.EvaluacionDetalle)
async def detalle(evaluacion_id: uuid.UUID, principal: Evaluar, session: SessionDep):
    return await service.detalle(session, principal, evaluacion_id)


@router.put("/evaluaciones/{evaluacion_id}/objetivos", response_model=s.EvaluacionDetalle)
async def objetivos(evaluacion_id: uuid.UUID, datos: s.ObjetivosIn, principal: Evaluar, session: SessionDep):
    return await service.definir_objetivos(session, principal, evaluacion_id, datos)


@router.patch("/objetivos/{objetivo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def resultado_objetivo(
    objetivo_id: uuid.UUID, datos: s.ResultadoObjetivoIn, principal: Evaluar, session: SessionDep
):
    await service.resultado_objetivo(session, principal, objetivo_id, datos)
    return _vacio()


@router.post("/evaluaciones/{evaluacion_id}/consolidar", response_model=s.EvaluacionDetalle)
async def consolidar(
    evaluacion_id: uuid.UUID, datos: s.ConsolidarIn, principal: Evaluar, session: SessionDep
):
    return await service.consolidar(session, principal, evaluacion_id, datos)


@router.post("/evaluaciones/{evaluacion_id}/calibrar", response_model=s.EvaluacionDetalle)
async def calibrar(evaluacion_id: uuid.UUID, datos: s.CalibrarIn, principal: Gestionar, session: SessionDep):
    return await service.calibrar(session, principal, evaluacion_id, datos)


@router.patch("/brechas/{brecha_id}", status_code=status.HTTP_204_NO_CONTENT)
async def brecha(brecha_id: uuid.UUID, datos: s.BrechaIn, _: Gestionar, session: SessionDep):
    await service.actualizar_brecha(session, brecha_id, datos)
    return _vacio()


@router.post("/brechas/{brecha_id}/convocar", status_code=status.HTTP_204_NO_CONTENT)
async def convocar(brecha_id: uuid.UUID, datos: s.ConvocarIn, _: Gestionar, session: SessionDep):
    await service.convocar(session, brecha_id, datos)
    return _vacio()


# ---------- evaluador y evaluado ----------


@router.get("/mis-evaluaciones", response_model=list[s.MiEvaluacion])
async def mis_evaluaciones(principal: Evaluar, session: SessionDep):
    return await service.mis_evaluaciones(session, principal)


@router.post("/calificar/{fila_id}", status_code=status.HTTP_204_NO_CONTENT)
async def calificar(fila_id: uuid.UUID, datos: s.CalificarIn, principal: Evaluar, session: SessionDep):
    await service.calificar(session, principal, fila_id, datos)
    return _vacio()


@router.get("/mis-resultados", response_model=list[s.EvaluacionResumen])
async def mis_resultados(principal: Evaluar, session: SessionDep):
    return await service.mis_resultados(session, principal)


@router.get("/a-cargo", response_model=list[s.EvaluacionResumen])
async def a_cargo(principal: Evaluar, session: SessionDep):
    return await service.a_cargo(session, principal)


# ---------- periodo de prueba ----------


@router.get("/periodo-prueba", response_model=list[s.PeriodoPrueba])
async def periodos_prueba(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.periodos_prueba(session, empresa_id, date.today())


@router.get("/periodo-prueba/alertas", response_model=list[s.PeriodoPrueba])
async def alertas_periodo_prueba(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.alertas_periodo_prueba(session, empresa_id, date.today())


@router.post(
    "/periodo-prueba/{contrato_id}", response_model=s.EvaluacionResumen, status_code=status.HTTP_201_CREATED
)
async def evaluar_periodo_prueba(contrato_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.evaluar_periodo_prueba(session, contrato_id, date.today())
