import uuid
from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.errors import ReglaNegocio
from app.core.plantilla_word import MIME_DOCX
from app.core.rbac import Alcance, Principal
from app.modules.documentos import generacion as g
from app.modules.documentos import plantilla_ejemplo
from app.modules.documentos.models import ClasePlantilla
from app.modules.seguridad.dependencias import requiere
from app.reglas_legales.contratos import TipoContrato

plantillas_router = APIRouter(prefix="/plantillas-documento", tags=["Plantillas de documentos"])
generados_router = APIRouter(prefix="/documentos-generados", tags=["Documentos generados"])

Gestionar = Annotated[Principal, Depends(requiere("contratos:gestionar", Alcance.EMPRESA))]


def _descarga(nombre: str, mime: str, contenido: bytes, modo: str = "attachment") -> Response:
    return Response(
        contenido,
        media_type=mime,
        headers={
            # filename simple para clientes que no leen filename*.
            "Content-Disposition": f'{modo}; filename="{nombre.encode("ascii", "ignore").decode().replace(chr(34), "")}"; '
            f"filename*=UTF-8''{quote(nombre)}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def _leer(archivo: UploadFile) -> bytes:
    limite = get_settings().archivo_max_mb * 1024 * 1024
    contenido = await archivo.read(limite + 1)
    if len(contenido) > limite:
        raise ReglaNegocio(f"El archivo supera {get_settings().archivo_max_mb} MB", codigo="archivo_invalido")
    return contenido


# ---------- plantillas ----------


@plantillas_router.get("/campos", response_model=g.Catalogo)
async def campos(_: Gestionar):
    return g.catalogo()


@plantillas_router.get("/ejemplo")
async def ejemplo(_: Gestionar, clase: ClasePlantilla):
    return _descarga(f"ejemplo-{clase.value}.docx", MIME_DOCX, plantilla_ejemplo.crear(clase))


@plantillas_router.get("", response_model=list[g.PlantillaOut])
async def listar_plantillas(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await g.listar_plantillas(session, empresa_id)


@plantillas_router.post("", response_model=g.PlantillaOut, status_code=status.HTTP_201_CREATED)
async def subir_plantilla(
    principal: Gestionar,
    session: SessionDep,
    archivo: Annotated[UploadFile, File()],
    empresa_id: Annotated[uuid.UUID, Form()],
    nombre: Annotated[str, Form(min_length=3, max_length=120)],
    clase: Annotated[ClasePlantilla, Form()],
    tipo_contrato: Annotated[TipoContrato | None, Form()] = None,
):
    return await g.subir_plantilla(
        session,
        principal,
        empresa_id=empresa_id,
        nombre=nombre,
        clase=clase,
        tipo_contrato=tipo_contrato,
        contenido=await _leer(archivo),
        nombre_original=archivo.filename or "plantilla.docx",
    )


@plantillas_router.put("/{plantilla_id}/valores", response_model=g.PlantillaOut)
async def guardar_valores(plantilla_id: uuid.UUID, datos: g.ValoresIn, _: Gestionar, session: SessionDep):
    return await g.guardar_valores(session, plantilla_id, datos)


@plantillas_router.get("/{plantilla_id}/archivo")
async def archivo_plantilla(plantilla_id: uuid.UUID, _: Gestionar, session: SessionDep):
    nombre, contenido = await g.archivo_plantilla(session, plantilla_id)
    return _descarga(nombre, MIME_DOCX, contenido)


@plantillas_router.delete("/{plantilla_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirar_plantilla(plantilla_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    await g.retirar_plantilla(session, principal, plantilla_id)


# ---------- documentos generados ----------


@generados_router.post("/preparar", response_model=list[g.ValorCampo])
async def preparar(datos: g.PrepararIn, principal: Gestionar, session: SessionDep):
    """Datos con que se llenará la plantilla y los que faltan por completar."""
    return await g.preparar(session, principal, datos, date.today())


@generados_router.post("", response_model=g.GeneradoOut, status_code=status.HTTP_201_CREATED)
async def generar(datos: g.GenerarIn, principal: Gestionar, session: SessionDep):
    return await g.generar(session, principal, datos, date.today())


@generados_router.post("/lote", response_model=list[g.ResultadoLote])
async def generar_lote(datos: g.LoteIn, principal: Gestionar, session: SessionDep):
    return await g.generar_lote(session, principal, datos, date.today())


@generados_router.get("", response_model=list[g.GeneradoOut])
async def listar(contrato_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    return await g.listar(session, principal, contrato_id)


@generados_router.get("/zip")
async def paquete(
    principal: Gestionar, session: SessionDep, ids: Annotated[list[uuid.UUID], Query(max_length=g.MAX_LOTE)]
):
    return _descarga("documentos.zip", "application/zip", await g.paquete(session, principal, ids))


@generados_router.get("/{documento_id}/word")
async def descargar_word(documento_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    return _descarga(*await g.contenido(session, principal, documento_id, "word"))


@generados_router.get("/{documento_id}/pdf")
async def ver_pdf(documento_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    return _descarga(*await g.contenido(session, principal, documento_id, "pdf"), modo="inline")


@generados_router.post("/{documento_id}/archivar", response_model=g.ArchivadoOut)
async def archivar(
    documento_id: uuid.UUID,
    principal: Gestionar,
    session: SessionDep,
    enviar_a_firma: Annotated[bool, Form()] = False,
    pdf: Annotated[UploadFile | None, File()] = None,
):
    return await g.archivar(
        session,
        principal,
        documento_id,
        pdf_manual=await _leer(pdf) if pdf else None,
        enviar_a_firma=enviar_a_firma,
    )


@generados_router.delete("/{documento_id}", status_code=status.HTTP_204_NO_CONTENT)
async def descartar(documento_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    await g.descartar(session, principal, documento_id)
