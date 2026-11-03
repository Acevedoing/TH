import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.contratos import schemas, service
from app.modules.contratos.models import EstadoContrato
from app.modules.seguridad.dependencias import requiere
from app.reglas_legales.contratos import TipoContrato

router = APIRouter(prefix="/contratos", tags=["Contratos"])

Leer = Annotated[Principal, Depends(requiere("contratos:leer"))]
Gestionar = Annotated[Principal, Depends(requiere("contratos:gestionar", Alcance.EMPRESA))]


@router.get("", response_model=list[schemas.ContratoOut])
async def listar(
    principal: Leer,
    session: SessionDep,
    colaborador_id: uuid.UUID | None = None,
    estado: EstadoContrato | None = None,
    tipo: TipoContrato | None = None,
):
    return await service.listar(session, principal, colaborador_id, estado, tipo)


@router.post("", response_model=schemas.ContratoOut, status_code=status.HTTP_201_CREATED)
async def crear(datos: schemas.ContratoCrear, _: Gestionar, session: SessionDep):
    return await service.crear(session, datos)


@router.get("/alertas", response_model=list[schemas.AlertaVencimiento])
async def alertas(
    principal: Leer,
    session: SessionDep,
    dias: Annotated[int, Query(ge=0, le=365)] = 45,
    hoy: date | None = None,
):
    """Contratos a término fijo que vencen en los próximos `dias` días."""
    return await service.alertas(session, principal, hoy or date.today(), dias)


@router.get("/cuota-sena", response_model=schemas.CuotaSena)
async def cuota_sena(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID, fecha: date | None = None):
    return await service.cuota_sena(session, empresa_id, fecha or date.today())


@router.get("/{contrato_id}", response_model=schemas.ContratoOut)
async def obtener(contrato_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.obtener_visible(session, principal, contrato_id)


@router.post("/{contrato_id}/prorrogas", response_model=schemas.ContratoOut)
async def prorrogar(
    contrato_id: uuid.UUID, datos: schemas.ProrrogaIn, principal: Gestionar, session: SessionDep
):
    return await service.prorrogar(session, principal, contrato_id, datos.fecha_fin)


@router.post("/{contrato_id}/preaviso", response_model=schemas.ContratoOut)
async def registrar_preaviso(
    contrato_id: uuid.UUID, datos: schemas.PreavisoIn, principal: Gestionar, session: SessionDep
):
    return await service.registrar_preaviso(session, principal, contrato_id, datos.fecha_notificacion)


@router.post("/{contrato_id}/procesar-vencimiento", response_model=schemas.ContratoOut)
async def procesar_vencimiento(
    contrato_id: uuid.UUID, principal: Gestionar, session: SessionDep, hoy: date | None = None
):
    return await service.procesar_vencimiento(session, principal, contrato_id, hoy or date.today())


@router.get("/{contrato_id}/otrosies", response_model=list[schemas.OtrosiOut])
async def listar_otrosies(contrato_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.listar_otrosies(session, principal, contrato_id)


@router.post("/{contrato_id}/otrosies", response_model=schemas.OtrosiOut, status_code=status.HTTP_201_CREATED)
async def registrar_otrosi(
    contrato_id: uuid.UUID, datos: schemas.OtrosiIn, principal: Gestionar, session: SessionDep
):
    return await service.registrar_otrosi(session, principal, contrato_id, datos)


@router.post("/{contrato_id}/terminar", response_model=schemas.ContratoOut)
async def terminar(
    contrato_id: uuid.UUID, datos: schemas.TerminacionIn, principal: Gestionar, session: SessionDep
):
    return await service.terminar(session, principal, contrato_id, datos)
