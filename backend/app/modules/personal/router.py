import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.core.db import SessionDep
from app.core.errors import NoEncontrado
from app.core.rbac import Alcance, Principal
from app.modules.personal import importacion, schemas, service
from app.modules.personal.models import EstadoColaborador, TipoEntidadSS
from app.modules.seguridad.dependencias import PrincipalDep, requiere
from app.shared.paginacion import Pagina, ParamsPagina, params_pagina

router = APIRouter(prefix="/colaboradores", tags=["Personal"])
habeas_router = APIRouter(prefix="/habeas-data", tags=["Habeas data"])
entidades_router = APIRouter(prefix="/entidades-ss", tags=["Personal"])

Leer = Annotated[Principal, Depends(requiere("colaboradores:leer"))]
Gestionar = Annotated[Principal, Depends(requiere("colaboradores:gestionar"))]
GestionarEmpresa = Annotated[Principal, Depends(requiere("colaboradores:gestionar", Alcance.EMPRESA))]


@router.get("", response_model=Pagina[schemas.ColaboradorOut])
async def listar(
    principal: Leer,
    session: SessionDep,
    pagina: Annotated[ParamsPagina, Depends(params_pagina)],
    buscar: str | None = None,
    empresa_id: uuid.UUID | None = None,
    estado: EstadoColaborador | None = None,
):
    return await service.listar(session, principal, pagina, buscar, empresa_id, estado)


@router.post("", response_model=schemas.ColaboradorOut, status_code=status.HTTP_201_CREATED)
async def crear(datos: schemas.ColaboradorCrear, _: GestionarEmpresa, session: SessionDep):
    return await service.crear(session, datos)


@router.get("/{colaborador_id}", response_model=schemas.ColaboradorOut)
async def obtener(colaborador_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.obtener_visible(session, principal, colaborador_id)


@router.patch("/{colaborador_id}", response_model=schemas.ColaboradorOut)
async def actualizar(
    colaborador_id: uuid.UUID, datos: schemas.ColaboradorActualizar, principal: Gestionar, session: SessionDep
):
    return await service.actualizar(session, principal, colaborador_id, datos)


@router.get("/{colaborador_id}/sensibles", response_model=schemas.SensiblesOut)
async def leer_sensibles(
    colaborador_id: uuid.UUID,
    principal: Annotated[Principal, Depends(requiere("datos_sensibles:leer"))],
    session: SessionDep,
    finalidad: Annotated[str, Query(min_length=5, max_length=200, description="Motivo de la consulta")],
):
    return await service.leer_sensibles(session, principal, colaborador_id, finalidad)


@router.put("/{colaborador_id}/sensibles", status_code=status.HTTP_204_NO_CONTENT)
async def guardar_sensibles(
    colaborador_id: uuid.UUID,
    datos: schemas.SensiblesIn,
    principal: Annotated[Principal, Depends(requiere("datos_sensibles:gestionar"))],
    session: SessionDep,
):
    await service.guardar_sensibles(session, principal, colaborador_id, datos)


@router.get("/{colaborador_id}/autorizaciones", response_model=list[schemas.AutorizacionOut])
async def listar_autorizaciones(colaborador_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.listar_autorizaciones(session, principal, colaborador_id)


@router.post(
    "/{colaborador_id}/autorizaciones",
    response_model=schemas.AutorizacionOut,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_autorizacion(
    colaborador_id: uuid.UUID, datos: schemas.AutorizacionIn, principal: PrincipalDep, session: SessionDep
):
    return await service.registrar_autorizacion(session, principal, colaborador_id, datos)


@router.post(
    "/{colaborador_id}/autorizaciones/{autorizacion_id}/revocar", response_model=schemas.AutorizacionOut
)
async def revocar_autorizacion(
    colaborador_id: uuid.UUID, autorizacion_id: uuid.UUID, principal: PrincipalDep, session: SessionDep
):
    return await service.revocar_autorizacion(session, principal, colaborador_id, autorizacion_id)


@router.get("/{colaborador_id}/afiliaciones", response_model=list[schemas.AfiliacionOut])
async def listar_afiliaciones(colaborador_id: uuid.UUID, principal: Leer, session: SessionDep):
    return await service.listar_afiliaciones(session, principal, colaborador_id)


@router.post(
    "/{colaborador_id}/afiliaciones",
    response_model=schemas.AfiliacionOut,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_afiliacion(
    colaborador_id: uuid.UUID, datos: schemas.AfiliacionIn, principal: Gestionar, session: SessionDep
):
    return await service.registrar_afiliacion(session, principal, colaborador_id, datos)


@habeas_router.get("/politicas", response_model=list[schemas.PoliticaOut])
async def listar_politicas(_: PrincipalDep, session: SessionDep):
    return await service.listar_politicas(session)


@habeas_router.get("/politicas/vigente", response_model=schemas.PoliticaOut)
async def politica_vigente(_: PrincipalDep, session: SessionDep):
    vigente = await service.politica_vigente(session)
    if vigente is None:
        raise NoEncontrado("No hay una política de tratamiento de datos vigente")
    return vigente


@habeas_router.post("/politicas", response_model=schemas.PoliticaOut, status_code=status.HTTP_201_CREATED)
async def crear_politica(datos: schemas.PoliticaIn, _: GestionarEmpresa, session: SessionDep):
    return await service.crear_politica(session, datos)


@entidades_router.get("", response_model=list[schemas.EntidadSSOut])
async def listar_entidades(_: Leer, session: SessionDep, tipo: TipoEntidadSS | None = None):
    return await service.listar_entidades(session, tipo)


@entidades_router.post("", response_model=schemas.EntidadSSOut, status_code=status.HTTP_201_CREATED)
async def crear_entidad(datos: schemas.EntidadSSIn, _: GestionarEmpresa, session: SessionDep):
    return await service.crear_entidad(session, datos)


# ---------- carga masiva ----------

importacion_router = APIRouter(prefix="/importacion/colaboradores", tags=["Personal"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@importacion_router.get("/plantilla")
async def plantilla_importacion(_: GestionarEmpresa, session: SessionDep, empresa_id: uuid.UUID):
    """Plantilla de Excel con instrucciones y las listas de cargos, áreas, sedes y entidades de la empresa."""
    contenido = await importacion.plantilla(session, empresa_id)
    return Response(
        contenido,
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="plantilla-colaboradores.xlsx"'},
    )


@importacion_router.post("/vista-previa", response_model=importacion.ResultadoImportacion)
async def vista_previa_importacion(
    principal: GestionarEmpresa,
    session: SessionDep,
    empresa_id: Annotated[uuid.UUID, Form()],
    archivo: Annotated[UploadFile, File()],
):
    """Valida todo el archivo sin guardar nada y devuelve los errores por fila."""
    contenido = await archivo.read(importacion.MAX_BYTES + 1)
    return await importacion.vista_previa(session, principal, empresa_id, contenido)


@importacion_router.post(
    "", response_model=importacion.ResultadoImportacion, status_code=status.HTTP_201_CREATED
)
async def importar(
    principal: GestionarEmpresa,
    session: SessionDep,
    empresa_id: Annotated[uuid.UUID, Form()],
    archivo: Annotated[UploadFile, File()],
):
    """Importación atómica: si alguna fila tiene errores no se guarda ninguna."""
    contenido = await archivo.read(importacion.MAX_BYTES + 1)
    return await importacion.importar(session, principal, empresa_id, contenido)
