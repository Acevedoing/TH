"""Desempeño continuo: reuniones 1:1 jefe–colaborador con acuerdos y retroalimentación entre personas.

Privacidad: las notas privadas del 1:1 son solo del jefe. La retroalimentación la ven quien la da y
quien la recibe; el jefe inmediato de quien la recibe solo si quien la da lo autoriza.
"""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.desempeno.models import AcuerdoUnoAUno, Feedback, ReunionUnoAUno, SolicitudFeedback
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.shared import crud

# ---------- esquemas ----------


class ReunionIn(BaseModel):
    colaborador_id: uuid.UUID
    fecha: date
    temas: str | None = Field(default=None, max_length=5000)


class ReunionCambios(BaseModel):
    fecha: date | None = None
    temas: str | None = Field(default=None, max_length=5000)
    notas_compartidas: str | None = Field(default=None, max_length=10000)
    notas_privadas: str | None = Field(default=None, max_length=10000)


class AcuerdoIn(BaseModel):
    descripcion: str = Field(min_length=3, max_length=1000)
    responsable: str = Field(pattern=r"^(jefe|colaborador)$")
    fecha_limite: date | None = None


class AcuerdoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    descripcion: str
    responsable_id: uuid.UUID
    fecha_limite: date | None
    cumplido_el: date | None


class ReunionOut(BaseModel):
    id: uuid.UUID
    jefe_id: uuid.UUID
    jefe_nombre: str
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    fecha: date
    temas: str | None
    notas_compartidas: str | None
    notas_privadas: str | None  # solo para el jefe
    soy_jefe: bool
    acuerdos: list[AcuerdoOut]


class FeedbackIn(BaseModel):
    para_id: uuid.UUID
    tipo: str = Field(pattern=r"^(reconocer|mejorar)$")
    mensaje: str = Field(min_length=10, max_length=3000)
    compartir_con_jefe: bool = False
    solicitud_id: uuid.UUID | None = None


class FeedbackOut(BaseModel):
    id: uuid.UUID
    de_id: uuid.UUID
    de_nombre: str
    para_id: uuid.UUID
    para_nombre: str
    tipo: str
    mensaje: str
    compartir_con_jefe: bool
    fecha: date
    pregunta: str | None = None


class SolicitudIn(BaseModel):
    evaluador_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    pregunta: str = Field(min_length=10, max_length=1000)


class SolicitudOut(BaseModel):
    id: uuid.UUID
    solicitante_id: uuid.UUID
    solicitante_nombre: str
    evaluador_id: uuid.UUID
    evaluador_nombre: str
    pregunta: str
    fecha: date
    estado: str


# ---------- utilidades ----------


def _yo(principal: Principal) -> uuid.UUID:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador", codigo="sin_colaborador")
    return principal.colaborador_id


async def jefe_actual(session: AsyncSession, colaborador_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Contrato.jefe_inmediato_id).where(
            Contrato.colaborador_id == colaborador_id, Contrato.estado == EstadoContrato.VIGENTE
        )
    )


async def _nombres(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    return {
        c.id: f"{c.nombres} {c.apellidos}"
        for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(ids)))
    }


async def _companero(session: AsyncSession, yo: uuid.UUID, otro: uuid.UUID) -> Colaborador:
    if otro == yo:
        raise ReglaNegocio("No puede hacerlo consigo mismo")
    mio = await crud.obtener(session, Colaborador, yo, "Colaborador")
    persona = await crud.obtener(session, Colaborador, otro, "Colaborador")
    if persona.empresa_id != mio.empresa_id or persona.estado != EstadoColaborador.ACTIVO:
        raise ReglaNegocio("Solo con compañeros activos de su empresa")
    return persona


# ---------- 1:1 ----------


async def _salida_reuniones(
    session: AsyncSession, yo: uuid.UUID, reuniones: list[ReunionUnoAUno]
) -> list[ReunionOut]:
    nombres = await _nombres(session, {r.jefe_id for r in reuniones} | {r.colaborador_id for r in reuniones})
    return [
        ReunionOut(
            id=r.id,
            jefe_id=r.jefe_id,
            jefe_nombre=nombres.get(r.jefe_id, ""),
            colaborador_id=r.colaborador_id,
            colaborador_nombre=nombres.get(r.colaborador_id, ""),
            fecha=r.fecha,
            temas=r.temas,
            notas_compartidas=r.notas_compartidas,
            notas_privadas=r.notas_privadas if r.jefe_id == yo else None,
            soy_jefe=r.jefe_id == yo,
            acuerdos=[AcuerdoOut.model_validate(a) for a in r.acuerdos],
        )
        for r in reuniones
    ]


async def listar_reuniones(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID | None
) -> list[ReunionOut]:
    yo = _yo(principal)
    consulta = select(ReunionUnoAUno).where(
        or_(ReunionUnoAUno.jefe_id == yo, ReunionUnoAUno.colaborador_id == yo)
    )
    if colaborador_id:
        consulta = consulta.where(
            or_(ReunionUnoAUno.colaborador_id == colaborador_id, ReunionUnoAUno.jefe_id == colaborador_id)
        )
    reuniones = list(await session.scalars(consulta.order_by(ReunionUnoAUno.fecha.desc())))
    return await _salida_reuniones(session, yo, reuniones)


async def crear_reunion(session: AsyncSession, principal: Principal, datos: ReunionIn) -> ReunionOut:
    yo = _yo(principal)
    if await jefe_actual(session, datos.colaborador_id) != yo:
        raise Prohibido(
            "Solo el jefe inmediato (según el contrato vigente) agenda el 1:1", codigo="no_es_jefe"
        )
    r = ReunionUnoAUno(jefe_id=yo, colaborador_id=datos.colaborador_id, fecha=datos.fecha, temas=datos.temas)
    r.acuerdos = []
    session.add(r)
    await session.commit()
    return (await _salida_reuniones(session, yo, [r]))[0]


async def _reunion(session: AsyncSession, yo: uuid.UUID, reunion_id: uuid.UUID) -> ReunionUnoAUno:
    r = await session.get(ReunionUnoAUno, reunion_id)
    if r is None or yo not in (r.jefe_id, r.colaborador_id):
        raise NoEncontrado("Reunión no encontrada")
    return r


async def actualizar_reunion(
    session: AsyncSession, principal: Principal, reunion_id: uuid.UUID, datos: ReunionCambios
) -> ReunionOut:
    yo = _yo(principal)
    r = await _reunion(session, yo, reunion_id)
    cambios = datos.model_dump(exclude_unset=True)
    if r.jefe_id != yo and set(cambios) - {"temas"}:
        raise Prohibido("El colaborador solo edita los temas de la agenda", codigo="solo_jefe")
    for campo, valor in cambios.items():
        setattr(r, campo, valor)
    await session.commit()
    return (await _salida_reuniones(session, yo, [r]))[0]


async def agregar_acuerdo(
    session: AsyncSession, principal: Principal, reunion_id: uuid.UUID, datos: AcuerdoIn
) -> ReunionOut:
    yo = _yo(principal)
    r = await _reunion(session, yo, reunion_id)
    responsable = r.jefe_id if datos.responsable == "jefe" else r.colaborador_id
    r.acuerdos.append(
        AcuerdoUnoAUno(
            reunion_id=r.id,
            descripcion=datos.descripcion,
            responsable_id=responsable,
            fecha_limite=datos.fecha_limite,
        )
    )
    await session.commit()
    return (await _salida_reuniones(session, yo, [r]))[0]


async def cumplir_acuerdo(
    session: AsyncSession, principal: Principal, acuerdo_id: uuid.UUID, hoy: date
) -> AcuerdoOut:
    yo = _yo(principal)
    a = await session.get(AcuerdoUnoAUno, acuerdo_id)
    if a is None:
        raise NoEncontrado("Acuerdo no encontrado")
    await _reunion(session, yo, a.reunion_id)
    a.cumplido_el = None if a.cumplido_el else hoy
    await session.commit()
    return AcuerdoOut.model_validate(a)


async def acuerdos_vencidos(
    session: AsyncSession, colaborador_id: uuid.UUID, hoy: date
) -> list[AcuerdoUnoAUno]:
    return list(
        await session.scalars(
            select(AcuerdoUnoAUno).where(
                AcuerdoUnoAUno.responsable_id == colaborador_id,
                AcuerdoUnoAUno.cumplido_el.is_(None),
                AcuerdoUnoAUno.fecha_limite < hoy,
            )
        )
    )


# ---------- retroalimentación ----------


async def _salida_feedback(session: AsyncSession, registros: list[Feedback]) -> list[FeedbackOut]:
    nombres = await _nombres(session, {f.de_id for f in registros} | {f.para_id for f in registros})
    preguntas = {
        x.id: x.pregunta
        for x in await session.scalars(
            select(SolicitudFeedback).where(
                SolicitudFeedback.id.in_({f.solicitud_id for f in registros if f.solicitud_id})
            )
        )
    }
    return [
        FeedbackOut(
            id=f.id,
            de_id=f.de_id,
            de_nombre=nombres.get(f.de_id, ""),
            para_id=f.para_id,
            para_nombre=nombres.get(f.para_id, ""),
            tipo=f.tipo,
            mensaje=f.mensaje,
            compartir_con_jefe=f.compartir_con_jefe,
            fecha=f.fecha,
            pregunta=preguntas.get(f.solicitud_id) if f.solicitud_id else None,
        )
        for f in registros
    ]


async def dar_feedback(
    session: AsyncSession, principal: Principal, datos: FeedbackIn, hoy: date
) -> FeedbackOut:
    yo = _yo(principal)
    await _companero(session, yo, datos.para_id)
    if datos.solicitud_id:
        solicitud = await session.get(SolicitudFeedback, datos.solicitud_id)
        if solicitud is None or solicitud.evaluador_id != yo or solicitud.solicitante_id != datos.para_id:
            raise NoEncontrado("Solicitud no encontrada")
        if solicitud.estado != "pendiente":
            raise ReglaNegocio("La solicitud ya fue atendida")
        solicitud.estado = "respondida"
    f = Feedback(de_id=yo, fecha=hoy, **datos.model_dump())
    session.add(f)
    await session.commit()
    return (await _salida_feedback(session, [f]))[0]


async def mis_feedback(session: AsyncSession, principal: Principal, recibido: bool) -> list[FeedbackOut]:
    yo = _yo(principal)
    columna = Feedback.para_id if recibido else Feedback.de_id
    registros = list(
        await session.scalars(select(Feedback).where(columna == yo).order_by(Feedback.fecha.desc()))
    )
    return await _salida_feedback(session, registros)


async def feedback_para_jefe(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID,
    desde: date | None,
    hasta: date | None,
) -> list[FeedbackOut]:
    """Lo que el jefe inmediato puede ver de su colaborador: solo lo que se autorizó compartirle."""
    yo = _yo(principal)
    if await jefe_actual(session, colaborador_id) != yo:
        raise Prohibido("Solo el jefe inmediato consulta esta retroalimentación", codigo="no_es_jefe")
    consulta = select(Feedback).where(
        Feedback.para_id == colaborador_id, Feedback.compartir_con_jefe.is_(True)
    )
    if desde:
        consulta = consulta.where(Feedback.fecha >= desde)
    if hasta:
        consulta = consulta.where(Feedback.fecha <= hasta)
    return await _salida_feedback(
        session, list(await session.scalars(consulta.order_by(Feedback.fecha.desc())))
    )


async def _salida_solicitudes(
    session: AsyncSession, registros: list[SolicitudFeedback]
) -> list[SolicitudOut]:
    nombres = await _nombres(
        session, {x.solicitante_id for x in registros} | {x.evaluador_id for x in registros}
    )
    return [
        SolicitudOut(
            id=x.id,
            solicitante_id=x.solicitante_id,
            solicitante_nombre=nombres.get(x.solicitante_id, ""),
            evaluador_id=x.evaluador_id,
            evaluador_nombre=nombres.get(x.evaluador_id, ""),
            pregunta=x.pregunta,
            fecha=x.fecha,
            estado=x.estado,
        )
        for x in registros
    ]


async def solicitar_feedback(
    session: AsyncSession, principal: Principal, datos: SolicitudIn, hoy: date
) -> list[SolicitudOut]:
    yo = _yo(principal)
    creadas = []
    for evaluador in dict.fromkeys(datos.evaluador_ids):
        await _companero(session, yo, evaluador)
        creadas.append(
            SolicitudFeedback(solicitante_id=yo, evaluador_id=evaluador, pregunta=datos.pregunta, fecha=hoy)
        )
    session.add_all(creadas)
    await session.commit()
    return await _salida_solicitudes(session, creadas)


async def solicitudes(session: AsyncSession, principal: Principal, para_mi: bool) -> list[SolicitudOut]:
    yo = _yo(principal)
    if para_mi:
        consulta = select(SolicitudFeedback).where(
            SolicitudFeedback.evaluador_id == yo, SolicitudFeedback.estado == "pendiente"
        )
    else:
        consulta = select(SolicitudFeedback).where(SolicitudFeedback.solicitante_id == yo)
    return await _salida_solicitudes(
        session, list(await session.scalars(consulta.order_by(SolicitudFeedback.fecha.desc())))
    )


async def declinar(session: AsyncSession, principal: Principal, solicitud_id: uuid.UUID) -> None:
    yo = _yo(principal)
    x = await session.get(SolicitudFeedback, solicitud_id)
    if x is None or x.evaluador_id != yo:
        raise NoEncontrado("Solicitud no encontrada")
    if x.estado == "pendiente":
        x.estado = "declinada"
        await session.commit()
