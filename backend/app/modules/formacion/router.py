import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.formacion import schemas as s
from app.modules.formacion import service
from app.modules.formacion.models import EstadoSesion
from app.modules.seguridad.dependencias import PrincipalDep, requiere

router = APIRouter(prefix="/formacion", tags=["Formación"])
publico_router = APIRouter(prefix="/publico", tags=["Verificación pública"])

Gestionar = Annotated[Principal, Depends(requiere("formacion:gestionar", Alcance.EMPRESA))]
Leer = Annotated[Principal, Depends(requiere("formacion:leer"))]


@router.get("/cursos", response_model=list[s.CursoOut])
async def cursos(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_cursos(session, empresa_id)


@router.post("/cursos", response_model=s.CursoOut, status_code=status.HTTP_201_CREATED)
async def crear_curso(datos: s.CursoIn, _: Gestionar, session: SessionDep):
    return await service.crear_curso(session, datos)


@router.patch("/cursos/{curso_id}", response_model=s.CursoOut)
async def actualizar_curso(curso_id: uuid.UUID, datos: s.CursoActualizar, _: Gestionar, session: SessionDep):
    return await service.actualizar_curso(session, curso_id, datos)


@router.get("/requisitos", response_model=list[s.RequisitoOut])
async def requisitos(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_requisitos(session, empresa_id)


@router.post("/requisitos", response_model=s.RequisitoOut, status_code=status.HTTP_201_CREATED)
async def crear_requisito(datos: s.RequisitoIn, _: Gestionar, session: SessionDep):
    return await service.crear_requisito(session, datos)


@router.delete("/requisitos/{requisito_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_requisito(requisito_id: uuid.UUID, _: Gestionar, session: SessionDep):
    await service.eliminar_requisito(session, requisito_id)


@router.get("/sesiones", response_model=list[s.SesionOut])
async def sesiones(_: Gestionar, session: SessionDep, empresa_id: uuid.UUID, desde: date | None = None):
    return await service.listar_sesiones(session, empresa_id, desde)


@router.post("/sesiones", response_model=s.SesionOut, status_code=status.HTTP_201_CREATED)
async def crear_sesion(datos: s.SesionIn, _: Gestionar, session: SessionDep):
    return await service.crear_sesion(session, datos)


@router.post("/sesiones/{sesion_id}/estado", response_model=s.SesionOut)
async def cambiar_estado(sesion_id: uuid.UUID, estado: EstadoSesion, _: Gestionar, session: SessionDep):
    return await service.cambiar_estado(session, sesion_id, estado)


@router.post("/sesiones/{sesion_id}/convocar", response_model=s.SesionOut)
async def convocar(sesion_id: uuid.UUID, datos: s.ConvocarIn, _: Gestionar, session: SessionDep):
    return await service.convocar(session, sesion_id, datos)


@router.get("/sesiones/{sesion_id}/detalle", response_model=s.DetalleSesion)
async def detalle(sesion_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.detalle_sesion(session, sesion_id)


@router.get("/sesiones/{sesion_id}/qr", response_model=s.QrOut)
async def qr(sesion_id: uuid.UUID, _: Gestionar, session: SessionDep):
    return await service.qr_sesion(session, sesion_id)


@router.post("/sesiones/{sesion_id}/asistencia-manual", response_model=s.DetalleSesion)
async def asistencia_manual(
    sesion_id: uuid.UUID, datos: s.AsistenciaManualIn, _: Gestionar, session: SessionDep
):
    return await service.asistencia_manual(session, sesion_id, datos)


@router.get("/sesiones/{sesion_id}", response_model=s.SesionOut)
async def sesion_participante(sesion_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.sesion_para_participante(session, principal, sesion_id)


@router.post("/sesiones/{sesion_id}/asistencia", response_model=s.MiSesion)
async def asistencia(
    sesion_id: uuid.UUID,
    datos: s.AsistenciaIn,
    request: Request,
    principal: PrincipalDep,
    session: SessionDep,
):
    ip = request.client.host if request.client else None
    return await service.asistencia_qr(session, principal, sesion_id, datos, ip)


@router.get("/sesiones/{sesion_id}/evaluacion", response_model=s.EvaluacionOut)
async def evaluacion(
    sesion_id: uuid.UUID,
    principal: PrincipalDep,
    session: SessionDep,
    momento: Literal["pre", "post"] = "post",
):
    return await service.evaluacion(session, principal, sesion_id, momento)


@router.post("/sesiones/{sesion_id}/evaluacion", response_model=s.ResultadoEvaluacion)
async def responder(
    sesion_id: uuid.UUID, datos: s.RespuestasIn, principal: PrincipalDep, session: SessionDep
):
    return await service.responder(session, principal, sesion_id, datos)


@router.get("/mis-sesiones", response_model=list[s.MiSesion])
async def mis_sesiones(principal: PrincipalDep, session: SessionDep):
    return await service.mis_sesiones(session, principal)


@router.get("/certificados", response_model=list[s.CertificadoOut])
async def certificados(principal: PrincipalDep, session: SessionDep, colaborador_id: uuid.UUID):
    return await service.certificados_de(session, principal, colaborador_id)


@router.post("/certificados/externos", response_model=s.CertificadoOut, status_code=status.HTTP_201_CREATED)
async def registrar_externo(datos: s.CertificadoExternoIn, _: Gestionar, session: SessionDep):
    return await service.registrar_externo(session, datos)


@router.get("/certificados/{certificado_id}/pdf")
async def certificado_pdf(certificado_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    nombre, contenido = await service.pdf_certificado(session, principal, certificado_id)
    return Response(
        contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nombre}"', "Cache-Control": "no-store"},
    )


@router.get("/cumplimiento", response_model=list[s.CumplimientoItem])
async def cumplimiento(
    principal: Leer, session: SessionDep, empresa_id: uuid.UUID, colaborador_id: uuid.UUID | None = None
):
    if colaborador_id is None and not service.puede_gestionar(principal):
        colaborador_id = principal.colaborador_id
    return await service.cumplimiento(session, empresa_id, colaborador_id, date.today())


@publico_router.get("/certificados/{codigo}", response_model=s.Verificacion)
async def verificar(codigo: str, session: SessionDep):
    return await service.verificar(session, codigo)
