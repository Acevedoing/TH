import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.comites import schemas as s
from app.modules.comites import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/comites", tags=["Comités"])

Leer = Annotated[Principal, Depends(requiere("comites:leer", Alcance.EMPRESA))]
Gestionar = Annotated[Principal, Depends(requiere("comites:gestionar", Alcance.EMPRESA))]
Votar = Annotated[Principal, Depends(requiere("comites:votar"))]
# Solo el Comité de Convivencia: ni siquiera ADMIN_TH tiene este permiso por defecto (Ley 1010/2006).
Convivencia = Annotated[Principal, Depends(requiere("convivencia_caso:gestionar", Alcance.EMPRESA))]


@router.get("", response_model=list[s.ComiteOut])
async def listar(_: Leer, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar(session, empresa_id, date.today())


@router.post("", response_model=s.ComiteOut, status_code=status.HTTP_201_CREATED)
async def crear(datos: s.ComiteIn, _: Gestionar, session: SessionDep):
    return await service.crear(session, datos, date.today())


@router.post("/{comite_id}/miembros", response_model=s.ComiteOut)
async def agregar_miembro(comite_id: uuid.UUID, datos: s.MiembroIn, _: Gestionar, session: SessionDep):
    return await service.agregar_miembro(session, comite_id, datos, date.today())


@router.post("/miembros/{miembro_id}/retiro", response_model=s.ComiteOut)
async def retirar_miembro(miembro_id: uuid.UUID, datos: s.RetiroIn, _: Gestionar, session: SessionDep):
    return await service.retirar_miembro(session, miembro_id, datos, date.today())


# ---------- elecciones ----------


@router.get("/{comite_id}/elecciones", response_model=list[s.EleccionOut])
async def elecciones(comite_id: uuid.UUID, _: Leer, session: SessionDep):
    return await service.listar_elecciones(session, comite_id)


@router.post("/{comite_id}/elecciones", response_model=s.EleccionOut, status_code=status.HTTP_201_CREATED)
async def crear_eleccion(comite_id: uuid.UUID, datos: s.EleccionIn, _: Gestionar, session: SessionDep):
    return await service.crear_eleccion(session, comite_id, datos)


@router.post("/elecciones/{eleccion_id}/candidatos", response_model=s.EleccionOut)
async def inscribir(eleccion_id: uuid.UUID, datos: s.CandidatoIn, _: Gestionar, session: SessionDep):
    return await service.inscribir(session, eleccion_id, datos)


@router.post("/elecciones/{eleccion_id}/abrir", response_model=s.EleccionOut)
async def abrir(eleccion_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.abrir_votacion(session, eleccion_id)


@router.post("/elecciones/{eleccion_id}/escrutar", response_model=s.EleccionOut)
async def escrutar(eleccion_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.escrutar(session, eleccion_id, date.today())


@router.get("/votaciones/mias", response_model=list[s.MiEleccion])
async def mis_elecciones(principal: Votar, session: SessionDep):
    return await service.mis_elecciones(session, principal, date.today())


@router.post("/elecciones/{eleccion_id}/votar", status_code=status.HTTP_204_NO_CONTENT)
async def votar(eleccion_id: uuid.UUID, datos: s.VotoIn, principal: Votar, session: SessionDep):
    await service.votar(session, principal, eleccion_id, datos, date.today())
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- reuniones ----------


@router.get("/{comite_id}/reuniones", response_model=list[s.ReunionOut])
async def reuniones(comite_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.listar_reuniones(session, principal, comite_id)


@router.post("/{comite_id}/reuniones", response_model=s.ReunionOut, status_code=status.HTTP_201_CREATED)
async def registrar_reunion(comite_id: uuid.UUID, datos: s.ReunionIn, principal: Leer, session: SessionDep):
    return await service.registrar_reunion(session, principal, comite_id, datos, date.today())


@router.post("/compromisos/{compromiso_id}/cumplir", status_code=status.HTTP_204_NO_CONTENT)
async def cumplir(compromiso_id: uuid.UUID, datos: s.CumplirIn, principal: Leer, session: SessionDep):
    await service.cumplir_compromiso(session, principal, compromiso_id, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- convivencia ----------


@router.get("/convivencia/casos", response_model=list[s.CasoOut])
async def casos(_: Convivencia, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_casos(session, empresa_id)


@router.post("/convivencia/casos", response_model=s.CasoOut, status_code=status.HTTP_201_CREATED)
async def radicar(datos: s.CasoIn, _: Convivencia, session: SessionDep):
    return await service.radicar(session, datos)


@router.post("/convivencia/casos/{caso_id}/actuaciones", response_model=s.CasoOut)
async def actuar(caso_id: uuid.UUID, datos: s.ActuacionIn, _: Convivencia, session: SessionDep):
    return await service.actuar(session, caso_id, datos)
