import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.seguridad.dependencias import PrincipalDep, requiere
from app.modules.tiempos import asistencia, prenomina, service
from app.modules.tiempos import schemas as s
from app.modules.tiempos.models import EstadoSolicitud

router = APIRouter(prefix="/tiempos", tags=["Tiempos y novedades"])

Leer = Annotated[Principal, Depends(requiere("novedades:leer"))]
Incapacidades = Annotated[Principal, Depends(requiere("incapacidades:gestionar"))]
Horas = Annotated[Principal, Depends(requiere("horas:registrar"))]
Prenomina = Annotated[Principal, Depends(requiere("prenomina:gestionar", Alcance.EMPRESA))]
Marcar = Annotated[Principal, Depends(requiere("asistencia:marcar"))]
GestionarAsistencia = Annotated[Principal, Depends(requiere("asistencia:gestionar", Alcance.EMPRESA))]


# ---------- novedades ----------


@router.get("/tipos-novedad", response_model=list[s.TipoNovedadOut])
async def tipos(_: PrincipalDep, session: SessionDep):
    return await service.listar_tipos(session)


@router.get("/novedades", response_model=list[s.SolicitudOut])
async def listar_novedades(
    principal: Leer,
    session: SessionDep,
    colaborador_id: uuid.UUID | None = None,
    estado: EstadoSolicitud | None = None,
    por_aprobar: bool = False,
    desde: date | None = None,
    hasta: date | None = None,
):
    return await service.listar(
        session,
        principal,
        colaborador_id=colaborador_id,
        estado=estado,
        por_aprobar=por_aprobar,
        desde=desde,
        hasta=hasta,
    )


@router.post("/novedades", response_model=s.SolicitudOut, status_code=status.HTTP_201_CREATED)
async def solicitar(datos: s.SolicitudIn, principal: PrincipalDep, session: SessionDep):
    return await service.solicitar(session, principal, datos)


@router.post("/novedades/{solicitud_id}/decision", response_model=s.SolicitudOut)
async def decidir(solicitud_id: uuid.UUID, datos: s.DecisionIn, principal: PrincipalDep, session: SessionDep):
    return await service.decidir(session, principal, solicitud_id, datos)


@router.post("/novedades/{solicitud_id}/anular", response_model=s.SolicitudOut)
async def anular(solicitud_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
    return await service.anular(session, principal, solicitud_id)


@router.get("/vacaciones/{colaborador_id}/saldo", response_model=s.SaldoVacacionesOut)
async def saldo(colaborador_id: uuid.UUID, principal: Leer, session: SessionDep, corte: date | None = None):
    return await service.saldo_vacaciones(session, principal, colaborador_id, corte or date.today())


# ---------- incapacidades ----------


@router.get("/incapacidades", response_model=list[s.IncapacidadOut])
async def listar_incapacidades(
    principal: Leer, session: SessionDep, colaborador_id: uuid.UUID | None = None, desde: date | None = None
):
    return await service.listar_incapacidades(session, principal, colaborador_id, desde)


@router.post("/incapacidades", response_model=s.IncapacidadOut, status_code=status.HTTP_201_CREATED)
async def registrar_incapacidad(datos: s.IncapacidadIn, principal: Incapacidades, session: SessionDep):
    return await service.registrar_incapacidad(session, principal, datos)


@router.patch("/incapacidades/{incapacidad_id}", response_model=s.IncapacidadOut)
async def gestionar_incapacidad(
    incapacidad_id: uuid.UUID, datos: s.IncapacidadGestionIn, principal: Incapacidades, session: SessionDep
):
    return await service.gestionar_incapacidad(session, principal, incapacidad_id, datos)


@router.post("/incapacidades/{incapacidad_id}/anular", response_model=s.IncapacidadOut)
async def anular_incapacidad(incapacidad_id: uuid.UUID, principal: Incapacidades, session: SessionDep):
    return await service.gestionar_incapacidad(
        session, principal, incapacidad_id, s.IncapacidadGestionIn(), anular=True
    )


# ---------- horas ----------


@router.get("/horas", response_model=list[s.HorasOut])
async def listar_horas(
    principal: Leer,
    session: SessionDep,
    colaborador_id: uuid.UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
):
    return await service.listar_horas(session, principal, colaborador_id, desde, hasta)


@router.post("/horas", response_model=s.HorasOut, status_code=status.HTTP_201_CREATED)
async def registrar_horas(datos: s.HorasIn, principal: Horas, session: SessionDep):
    return await service.registrar_horas(session, principal, datos)


@router.post("/horas/{registro_id}/anular", response_model=s.HorasOut)
async def anular_horas(registro_id: uuid.UUID, principal: Horas, session: SessionDep):
    return await service.anular_horas(session, principal, registro_id)


# ---------- pre-nómina ----------


@router.get("/prenomina/cortes", response_model=list[s.CorteOut])
async def listar_cortes(_: Prenomina, session: SessionDep, empresa_id: uuid.UUID):
    return await prenomina.listar_cortes(session, empresa_id)


@router.post("/prenomina/cortes", response_model=s.CorteOut, status_code=status.HTTP_201_CREATED)
async def crear_corte(datos: s.CorteIn, _: Prenomina, session: SessionDep):
    prenomina.periodo_valido(datos.periodo_desde, datos.periodo_hasta)
    return await prenomina.crear_corte(session, datos)


@router.get("/prenomina/cortes/{corte_id}/items", response_model=list[s.ItemPrenomina])
async def items(corte_id: uuid.UUID, _: Prenomina, session: SessionDep):
    return (await prenomina.items(session, corte_id))[1]


@router.post("/prenomina/cortes/{corte_id}/cerrar", response_model=s.CorteOut)
async def cerrar(corte_id: uuid.UUID, principal: Prenomina, session: SessionDep):
    return await prenomina.cerrar(session, principal, corte_id)


@router.get("/prenomina/cortes/{corte_id}/exportar")
async def exportar(
    corte_id: uuid.UUID, _: Prenomina, session: SessionDep, formato: Literal["csv", "xlsx", "json"] = "csv"
):
    corte, filas = await prenomina.items(session, corte_id)
    contenido, tipo, nombre = prenomina.exportar(corte, filas, formato)
    return Response(
        contenido, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nombre}"'}
    )


# ---------- calendario de ausencias ----------


@router.get("/ausencias", response_model=list[s.Ausencia])
async def ausencias(
    principal: Leer, session: SessionDep, desde: date, hasta: date, empresa_id: uuid.UUID | None = None
):
    return await service.ausencias(session, principal, empresa_id, desde, hasta)


@router.get("/festivos", response_model=list[s.FestivoCalendario])
async def festivos(_: Leer, session: SessionDep, desde: date, hasta: date):
    """Festivos para el calendario: quien ve ausencias no necesita permiso sobre los parámetros legales."""
    return await service.festivos_calendario(session, desde, hasta)


# ---------- asistencia (marcación) ----------


@router.get("/puntos-marcacion", response_model=list[asistencia.PuntoOut])
async def puntos_marcacion(_: PrincipalDep, session: SessionDep, empresa_id: uuid.UUID):
    return await asistencia.listar_puntos(session, empresa_id)


@router.post("/puntos-marcacion", response_model=asistencia.PuntoOut, status_code=status.HTTP_201_CREATED)
async def crear_punto(datos: asistencia.PuntoIn, _: GestionarAsistencia, session: SessionDep):
    return await asistencia.crear_punto(session, datos)


@router.delete("/puntos-marcacion/{punto_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirar_punto(punto_id: uuid.UUID, _: GestionarAsistencia, session: SessionDep):
    await asistencia.retirar_punto(session, punto_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/puntos-marcacion/{punto_id}/qr", response_model=asistencia.QrMarcacion)
async def qr_punto(punto_id: uuid.UUID, _: GestionarAsistencia, session: SessionDep):
    """QR que cambia cada 2 minutos, para proyectar en la pantalla del punto."""
    return await asistencia.qr_punto(session, punto_id)


@router.post("/marcaciones", response_model=asistencia.MarcacionOut, status_code=status.HTTP_201_CREATED)
async def marcar(datos: asistencia.MarcarIn, principal: Marcar, session: SessionDep):
    return await asistencia.marcar(session, principal, datos)


@router.get("/marcaciones/mias", response_model=asistencia.EstadoMarcacion)
async def mis_marcas(principal: Marcar, session: SessionDep, desde: date, hasta: date):
    return await asistencia.mis_marcas(session, principal, desde, hasta)


@router.post(
    "/marcaciones/manual", response_model=asistencia.MarcacionOut, status_code=status.HTTP_201_CREATED
)
async def marcar_manual(datos: asistencia.MarcaManualIn, principal: Horas, session: SessionDep):
    """Corrección de una marca olvidada: queda quién la registró y por qué."""
    return await asistencia.marcar_manual(session, principal, datos)


@router.post("/marcaciones/{marca_id}/anular", response_model=asistencia.MarcacionOut)
async def anular_marca(
    marca_id: uuid.UUID, datos: asistencia.AnularIn, principal: Horas, session: SessionDep
):
    return await asistencia.anular(session, principal, marca_id, datos)


@router.get("/jornadas", response_model=list[asistencia.JornadaOut])
async def jornadas(
    principal: Leer, session: SessionDep, desde: date, hasta: date, colaborador_id: uuid.UUID | None = None
):
    return await asistencia.jornadas(session, principal, desde, hasta, colaborador_id)


@router.post("/jornadas/aprobar", response_model=asistencia.JornadaOut)
async def aprobar_jornada(datos: asistencia.AprobarIn, principal: Horas, session: SessionDep):
    """Genera los registros de horas de la jornada (recargos y, si se autorizan, horas extra)."""
    return await asistencia.aprobar(session, principal, datos)
