import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.seguridad.dependencias import PrincipalDep, requiere
from app.modules.seleccion import schemas as s
from app.modules.seleccion import service
from app.modules.seleccion.models import EstadoVacante

router = APIRouter(prefix="/seleccion", tags=["Selección"])
publico_empleos_router = APIRouter(prefix="/publico/empleos", tags=["Portal de empleo"])

Gestionar = Annotated[Principal, Depends(requiere("seleccion:gestionar", Alcance.EMPRESA))]
MAX_HOJA_VIDA = 5 * 1024 * 1024


# ---------- gestión ----------


@router.get("/vacantes", response_model=list[s.VacanteOut])
async def vacantes(
    principal: PrincipalDep, session: SessionDep, empresa_id: uuid.UUID, estado: EstadoVacante | None = None
):
    """Talento Humano ve todas; el responsable de una vacante (seleccion:evaluar) solo las suyas."""
    return await service.listar_vacantes(session, principal, empresa_id, estado, date.today())


@router.post("/vacantes", response_model=s.VacanteOut, status_code=status.HTTP_201_CREATED)
async def crear_vacante(datos: s.VacanteIn, _: Gestionar, session: SessionDep):
    return await service.crear_vacante(session, datos, date.today())


@router.get("/vacantes/{vacante_id}", response_model=s.VacanteOut)
async def vacante(vacante_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.obtener_vacante(session, principal, vacante_id, date.today())


@router.patch("/vacantes/{vacante_id}", response_model=s.VacanteOut)
async def actualizar_vacante(
    vacante_id: uuid.UUID, datos: s.VacanteCambios, principal: Gestionar, session: SessionDep
):
    return await service.actualizar_vacante(session, principal, vacante_id, datos, date.today())


@router.post("/vacantes/{vacante_id}/{accion}", response_model=s.VacanteOut)
async def estado_vacante(vacante_id: uuid.UUID, accion: str, principal: Gestionar, session: SessionDep):
    estados = {
        "publicar": EstadoVacante.PUBLICADA,
        "cerrar": EstadoVacante.CERRADA,
        "cubrir": EstadoVacante.CUBIERTA,
    }
    if accion not in estados:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return await service.cambiar_estado_vacante(session, principal, vacante_id, estados[accion], date.today())


@router.get("/vacantes/{vacante_id}/postulaciones", response_model=list[s.PostulacionOut])
async def postulaciones(vacante_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.postulaciones(session, principal, vacante_id)


@router.get("/postulaciones/{postulacion_id}", response_model=s.DetallePostulacion)
async def detalle(postulacion_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.detalle(session, principal, postulacion_id)


@router.get("/postulaciones/{postulacion_id}/hoja-vida")
async def hoja_vida(postulacion_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    contenido, nombre = await service.hoja_vida(session, principal, postulacion_id)
    return Response(
        contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nombre}"'},
    )


@router.post("/postulaciones/{postulacion_id}/estado", response_model=s.DetallePostulacion)
async def cambiar_estado(
    postulacion_id: uuid.UUID, datos: s.CambioEstadoIn, principal: Gestionar, session: SessionDep
):
    return await service.cambiar_estado(session, principal, postulacion_id, datos, date.today())


@router.post(
    "/postulaciones/{postulacion_id}/notas",
    response_model=s.DetallePostulacion,
    status_code=status.HTTP_201_CREATED,
)
async def nota(postulacion_id: uuid.UUID, datos: s.NotaIn, principal: PrincipalDep, session: SessionDep):
    return await service.agregar_nota(session, principal, postulacion_id, datos)


@router.post(
    "/postulaciones/{postulacion_id}/convertir",
    response_model=s.Convertido,
    status_code=status.HTTP_201_CREATED,
)
async def convertir(
    postulacion_id: uuid.UUID, datos: s.ConvertirIn, principal: Gestionar, session: SessionDep
):
    """Crea el colaborador, su contrato (con onboarding) y lleva la hoja de vida al expediente."""
    return await service.convertir(session, principal, postulacion_id, datos)


@router.post("/postulaciones/{postulacion_id}/suprimir", status_code=status.HTTP_204_NO_CONTENT)
async def suprimir(postulacion_id: uuid.UUID, principal: Gestionar, session: SessionDep):
    """Derecho de supresión: elimina los datos personales y la hoja de vida del candidato."""
    await service.suprimir(session, principal, postulacion_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- portal público (sin sesión) ----------


@publico_empleos_router.get("", response_model=list[s.EmpleoPublico])
async def empleos(session: SessionDep):
    return await service.empleos(session, date.today())


@publico_empleos_router.get("/politica-datos", response_model=s.PoliticaPublica)
async def politica(session: SessionDep):
    return await service.politica(session, date.today())


@publico_empleos_router.get("/{codigo}", response_model=s.EmpleoPublico)
async def empleo(codigo: str, session: SessionDep):
    return await service.empleo(session, codigo, date.today())


@publico_empleos_router.post(
    "/{codigo}/postular", response_model=s.Postulado, status_code=status.HTTP_201_CREATED
)
async def postular(
    codigo: str,
    request: Request,
    session: SessionDep,
    datos: Annotated[s.PostularIn, Form()],
    hoja_vida: Annotated[UploadFile, File()],
    sitio_web: Annotated[str, Form()] = "",
):
    if sitio_web:  # campo trampa invisible: solo lo llenan los robots
        return s.Postulado(mensaje="Recibimos su postulación.")
    contenido = await hoja_vida.read(MAX_HOJA_VIDA + 1)
    if len(contenido) > MAX_HOJA_VIDA:
        return Response(
            content='{"error":{"codigo":"regla_negocio","mensaje":"La hoja de vida supera 5 MB","detalle":null}}',
            status_code=422,
            media_type="application/json",
        )
    ip = request.client.host if request.client else None
    return await service.postular(session, codigo, datos, contenido, ip, date.today())
