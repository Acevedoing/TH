import uuid
from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.documentos import schemas as s
from app.modules.documentos import service
from app.modules.seguridad.dependencias import PrincipalDep, requiere

router = APIRouter(prefix="/documentos", tags=["Documentos"])
firmas_router = APIRouter(prefix="/firmas", tags=["Firma electrónica"])

GestionEmpresa = Annotated[Principal, Depends(requiere("colaboradores:gestionar", Alcance.EMPRESA))]


@router.get("/tipos", response_model=list[s.TipoDocumentoOut])
async def tipos(_: PrincipalDep, session: SessionDep):
    return await service.listar_tipos(session)


@router.get("", response_model=list[s.ArchivoOut])
async def listar(
    principal: PrincipalDep,
    session: SessionDep,
    colaborador_id: uuid.UUID | None = None,
    empresa_id: uuid.UUID | None = None,
):
    return await service.listar(session, principal, colaborador_id, empresa_id)


@router.post("", response_model=s.ArchivoOut, status_code=status.HTTP_201_CREATED)
async def subir(
    principal: PrincipalDep,
    session: SessionDep,
    archivo: Annotated[UploadFile, File()],
    tipo_documento_id: Annotated[uuid.UUID, Form()],
    colaborador_id: Annotated[uuid.UUID | None, Form()] = None,
    empresa_id: Annotated[uuid.UUID | None, Form()] = None,
    entidad: Annotated[str | None, Form(max_length=30)] = None,
    entidad_id: Annotated[uuid.UUID | None, Form()] = None,
    vence_el: Annotated[date | None, Form()] = None,
    descripcion: Annotated[str | None, Form(max_length=1000)] = None,
):
    limite = get_settings().archivo_max_mb * 1024 * 1024
    contenido = await archivo.read(limite + 1)
    if len(contenido) > limite:
        raise ReglaNegocio(f"El archivo supera {get_settings().archivo_max_mb} MB", codigo="archivo_invalido")
    return await service.subir(
        session,
        principal,
        contenido=contenido,
        nombre_original=archivo.filename or "documento",
        tipo_documento_id=tipo_documento_id,
        colaborador_id=colaborador_id,
        empresa_id=empresa_id,
        entidad=entidad,
        entidad_id=entidad_id,
        vence_el=vence_el,
        descripcion=descripcion,
    )


@router.get("/por-vencer", response_model=list[s.PorVencerOut])
async def por_vencer(
    _: GestionEmpresa, session: SessionDep, empresa_id: uuid.UUID, dias: int = 30, hoy: date | None = None
):
    return await service.por_vencer(session, empresa_id, dias, hoy or date.today())


@router.get("/{archivo_id}/contenido")
async def contenido(
    archivo_id: uuid.UUID, principal: PrincipalDep, session: SessionDep, finalidad: str | None = None
):
    archivo, datos = await service.contenido(session, principal, archivo_id, finalidad)
    nombre = quote(archivo.nombre_original)
    return Response(
        datos,
        media_type=archivo.mime,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{nombre}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{archivo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar(archivo_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    await service.eliminar(session, principal, archivo_id)


@router.get("/{archivo_id}/firmas", response_model=list[s.SolicitudFirmaOut])
async def firmas_de_archivo(archivo_id: uuid.UUID, _: GestionEmpresa, session: SessionDep):
    return await service.firmas_de_archivo(session, archivo_id)


@router.post("/{archivo_id}/firmas", response_model=s.ResultadoSolicitud, status_code=status.HTTP_201_CREATED)
async def solicitar_firmas(
    archivo_id: uuid.UUID, datos: s.SolicitarFirmaIn, principal: GestionEmpresa, session: SessionDep
):
    return await service.solicitar_firmas(session, principal, archivo_id, datos)


@firmas_router.get("/mias", response_model=list[s.SolicitudFirmaOut])
async def mis_firmas(principal: PrincipalDep, session: SessionDep):
    return await service.mis_firmas(session, principal)


@firmas_router.post("/{firma_id}/firmar", response_model=s.SolicitudFirmaOut)
async def firmar(
    firma_id: uuid.UUID, datos: s.FirmarIn, request: Request, principal: PrincipalDep, session: SessionDep
):
    ip = request.client.host if request.client else None
    return await service.firmar(session, principal, firma_id, datos, ip, request.headers.get("user-agent"))


@firmas_router.post("/{firma_id}/rechazar", response_model=s.SolicitudFirmaOut)
async def rechazar(firma_id: uuid.UUID, datos: s.RechazarIn, principal: PrincipalDep, session: SessionDep):
    return await service.rechazar(session, principal, firma_id, datos.motivo)


@firmas_router.post("/{firma_id}/anular", response_model=s.SolicitudFirmaOut)
async def anular(firma_id: uuid.UUID, _: GestionEmpresa, session: SessionDep):
    return await service.anular_firma(session, firma_id)


@firmas_router.get("/{firma_id}/constancia", response_model=s.Constancia)
async def constancia(firma_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.constancia(session, principal, firma_id)
