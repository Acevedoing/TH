"""Planes de acción sobre los resultados de las encuestas (cerrar el ciclo «escuchar → actuar»).

Se construyen solo con los agregados que ya respetan el mínimo de respuestas (k): una dimensión de un
segmento suprimido no se puede ver ni usar para un plan.
"""

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.encuestas import service
from app.modules.encuestas.models import AccionPlan, Aplicacion, Encuesta, EstadoPlan, PlanAccion
from app.modules.personal.models import Colaborador
from app.shared import crud

# Referencia de práctica (no legal): por debajo de este % favorable la dimensión se sugiere para un plan.
FAVORABLE_BAJO = Decimal(60)
DOS = Decimal("0.01")


class Dimension(BaseModel):
    segmento: str
    dimension: str
    favorable: Decimal | None
    n: int
    bajo: bool


class AccionIn(BaseModel):
    descripcion: str = Field(min_length=5, max_length=1000)
    responsable_id: uuid.UUID
    fecha_limite: date


class PlanIn(BaseModel):
    dimension: str = Field(min_length=1, max_length=80)
    segmentar_por: str | None = Field(default=None, pattern=r"^(area|sede|antiguedad)$")
    segmento: str | None = Field(default=None, max_length=150)
    objetivo: str = Field(min_length=10, max_length=2000)
    responsable_id: uuid.UUID
    fecha_limite: date
    acciones: list[AccionIn] = Field(default_factory=list, max_length=20)


class CompletarIn(BaseModel):
    evidencia: str = Field(min_length=5, max_length=2000)


class CerrarIn(BaseModel):
    cierre: str = Field(min_length=10, max_length=2000)


class AccionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    descripcion: str
    responsable_id: uuid.UUID
    responsable_nombre: str = ""
    fecha_limite: date
    completada_el: date | None
    evidencia: str | None


class PlanOut(BaseModel):
    id: uuid.UUID
    aplicacion_id: uuid.UUID
    encuesta: str
    dimension: str
    segmento: str | None
    favorable_inicial: Decimal | None
    n_respuestas: int
    objetivo: str
    responsable_id: uuid.UUID
    responsable_nombre: str
    fecha_limite: date
    estado: str
    cierre: str | None
    avance: int  # % de acciones completadas
    acciones: list[AccionOut]


async def dimensiones(
    session: AsyncSession, aplicacion_id: uuid.UUID, segmentar_por: str | None
) -> list[Dimension]:
    """% favorable por dimensión en cada grupo publicable, de menor a mayor."""
    resultado = await service.resultados(session, aplicacion_id, segmentar_por)
    salida = []
    for g in resultado.grupos:
        if g.suprimido:
            continue
        por_dim: dict[str, list[Decimal]] = defaultdict(list)
        for p in g.preguntas:
            if p.dimension and p.favorable is not None:
                por_dim[p.dimension].append(p.favorable)
        for dim, valores in por_dim.items():
            favorable = (sum(valores) / len(valores)).quantize(DOS)
            salida.append(
                Dimension(
                    segmento=g.segmento,
                    dimension=dim,
                    favorable=favorable,
                    n=g.n,
                    bajo=favorable < FAVORABLE_BAJO,
                )
            )
    return sorted(salida, key=lambda d: (d.favorable is None, d.favorable))


async def _salida(session: AsyncSession, planes: list[PlanAccion]) -> list[PlanOut]:
    ids = {p.responsable_id for p in planes} | {a.responsable_id for p in planes for a in p.acciones}
    nombres = {c.id: f"{c.nombres} {c.apellidos}" for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(ids)))} if ids else {}  # fmt: skip
    encuestas = dict(
        (await session.execute(
            select(Aplicacion.id, Encuesta.nombre).join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
            .where(Aplicacion.id.in_({p.aplicacion_id for p in planes}))
        )).all()
    ) if planes else {}  # fmt: skip
    salida = []
    for p in planes:
        acciones = [AccionOut.model_validate(a).model_copy(update={"responsable_nombre": nombres.get(a.responsable_id, "")}) for a in p.acciones]  # fmt: skip
        hechas = sum(1 for a in p.acciones if a.completada_el)
        salida.append(
            PlanOut(
                id=p.id,
                aplicacion_id=p.aplicacion_id,
                encuesta=encuestas.get(p.aplicacion_id, ""),
                dimension=p.dimension,
                segmento=p.segmento,
                favorable_inicial=p.favorable_inicial,
                n_respuestas=p.n_respuestas,
                objetivo=p.objetivo,
                responsable_id=p.responsable_id,
                responsable_nombre=nombres.get(p.responsable_id, ""),
                fecha_limite=p.fecha_limite,
                estado=p.estado.value,
                cierre=p.cierre,
                avance=round(hechas * 100 / len(p.acciones)) if p.acciones else 0,
                acciones=acciones,
            )
        )
    return salida


async def _responsable_valido(
    session: AsyncSession, empresa_id: uuid.UUID, colaborador_id: uuid.UUID
) -> None:
    c = await crud.obtener(session, Colaborador, colaborador_id, "Responsable")
    if c.empresa_id != empresa_id:
        raise ReglaNegocio("El responsable pertenece a otra empresa")


async def crear_plan(session: AsyncSession, aplicacion_id: uuid.UUID, datos: PlanIn) -> PlanOut:
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Aplicación")
    disponibles = await dimensiones(session, aplicacion_id, datos.segmentar_por)
    segmento = datos.segmento if datos.segmentar_por else "Total"
    base = next((d for d in disponibles if d.dimension == datos.dimension and d.segmento == segmento), None)
    if base is None:
        raise ReglaNegocio(
            "Esa dimensión no tiene resultados publicables para el grupo elegido "
            f"(se requieren al menos {aplicacion.umbral_minimo_reporte} respuestas)"
        )
    empresa_id = aplicacion.encuesta.empresa_id
    await _responsable_valido(session, empresa_id, datos.responsable_id)
    plan = PlanAccion(
        aplicacion_id=aplicacion.id,
        dimension=datos.dimension,
        segmento=None if segmento == "Total" else f"{datos.segmentar_por}: {segmento}",
        favorable_inicial=base.favorable,
        n_respuestas=base.n,
        objetivo=datos.objetivo,
        responsable_id=datos.responsable_id,
        fecha_limite=datos.fecha_limite,
    )
    plan.acciones = []
    for a in datos.acciones:
        await _responsable_valido(session, empresa_id, a.responsable_id)
        plan.acciones.append(AccionPlan(**a.model_dump()))
    session.add(plan)
    await session.commit()
    return (await _salida(session, [plan]))[0]


async def listar(
    session: AsyncSession, empresa_id: uuid.UUID, aplicacion_id: uuid.UUID | None
) -> list[PlanOut]:
    consulta = (
        select(PlanAccion)
        .join(Aplicacion, Aplicacion.id == PlanAccion.aplicacion_id)
        .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
        .where(Encuesta.empresa_id == empresa_id)
    )
    if aplicacion_id:
        consulta = consulta.where(PlanAccion.aplicacion_id == aplicacion_id)
    return await _salida(
        session, list(await session.scalars(consulta.order_by(PlanAccion.estado, PlanAccion.fecha_limite)))
    )


async def mios(session: AsyncSession, principal: Principal) -> list[PlanOut]:
    """Planes que lidera el usuario o donde tiene acciones a cargo."""
    yo = principal.colaborador_id
    if yo is None:
        return []
    consulta = (
        select(PlanAccion)
        .outerjoin(AccionPlan, AccionPlan.plan_id == PlanAccion.id)
        .where(or_(PlanAccion.responsable_id == yo, AccionPlan.responsable_id == yo))
        .distinct()
    )
    return await _salida(session, list(await session.scalars(consulta.order_by(PlanAccion.fecha_limite))))


def _gestiona(principal: Principal) -> bool:
    return principal.tiene("encuestas:gestionar", Alcance.EMPRESA)


async def _plan_editable(session: AsyncSession, principal: Principal, plan_id: uuid.UUID) -> PlanAccion:
    plan = await session.get(PlanAccion, plan_id)
    if plan is None:
        raise NoEncontrado("Plan no encontrado")
    if not (_gestiona(principal) or plan.responsable_id == principal.colaborador_id):
        raise Prohibido("Solo Talento Humano o el responsable del plan lo modifican", codigo="no_responsable")
    if plan.estado == EstadoPlan.CERRADO:
        raise ReglaNegocio("El plan está cerrado")
    return plan


async def agregar_accion(
    session: AsyncSession, principal: Principal, plan_id: uuid.UUID, datos: AccionIn
) -> PlanOut:
    plan = await _plan_editable(session, principal, plan_id)
    aplicacion = await crud.obtener(session, Aplicacion, plan.aplicacion_id, "Aplicación")
    await _responsable_valido(session, aplicacion.encuesta.empresa_id, datos.responsable_id)
    plan.acciones.append(AccionPlan(plan_id=plan.id, **datos.model_dump()))
    await session.commit()
    return (await _salida(session, [plan]))[0]


async def completar_accion(
    session: AsyncSession, principal: Principal, accion_id: uuid.UUID, datos: CompletarIn, hoy: date
) -> PlanOut:
    accion = await session.get(AccionPlan, accion_id)
    if accion is None:
        raise NoEncontrado("Acción no encontrada")
    plan = await session.get(PlanAccion, accion.plan_id)
    if not (_gestiona(principal) or principal.colaborador_id in (plan.responsable_id, accion.responsable_id)):
        raise Prohibido("Solo el responsable de la acción o del plan la completa", codigo="no_responsable")
    if plan.estado == EstadoPlan.CERRADO:
        raise ReglaNegocio("El plan está cerrado")
    accion.completada_el, accion.evidencia = hoy, datos.evidencia
    await session.commit()
    return (await _salida(session, [plan]))[0]


async def cerrar(session: AsyncSession, principal: Principal, plan_id: uuid.UUID, datos: CerrarIn) -> PlanOut:
    plan = await _plan_editable(session, principal, plan_id)
    if any(a.completada_el is None for a in plan.acciones):
        raise ReglaNegocio("Hay acciones sin completar; complételas antes de cerrar el plan")
    plan.estado, plan.cierre = EstadoPlan.CERRADO, datos.cierre
    await session.commit()
    return (await _salida(session, [plan]))[0]


async def acciones_vencidas(session: AsyncSession, colaborador_id: uuid.UUID, hoy: date) -> list[AccionPlan]:
    return list(
        await session.scalars(
            select(AccionPlan)
            .join(PlanAccion, PlanAccion.id == AccionPlan.plan_id)
            .where(
                AccionPlan.responsable_id == colaborador_id,
                AccionPlan.completada_el.is_(None),
                AccionPlan.fecha_limite < hoy,
                PlanAccion.estado == EstadoPlan.ABIERTO,
            )
        )
    )
