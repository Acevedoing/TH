"""Bienestar: plan anual con presupuesto y ejecución, actividades, asistencia, satisfacción y beneficios."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, ReglaNegocio
from app.modules.bienestar import schemas as s
from app.modules.bienestar.models import (
    ActividadBienestar,
    AsistenciaBienestar,
    Beneficio,
    BeneficioOtorgado,
    EstadoActividad,
    PlanBienestar,
    TipoBeneficio,
)
from app.modules.contratos.models import Contrato, EstadoContrato, Modalidad
from app.modules.encuestas import schemas as encuestas_s
from app.modules.encuestas import service as encuestas
from app.modules.encuestas.models import Encuesta, TipoEncuesta
from app.modules.encuestas.plantillas import PLANTILLAS
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.tiempos.comun import nombres
from app.shared import crud

# Auxilio de conectividad: solo para quien trabaja desde casa o en remoto (Ley 2088/2021, Ley 2121/2021).
MODALIDADES_CONECTIVIDAD = {Modalidad.TRABAJO_EN_CASA, Modalidad.TELETRABAJO, Modalidad.REMOTO}

# ======================= plan y actividades =======================


async def _planes_out(session: AsyncSession, planes: list[PlanBienestar]) -> list[s.PlanOut]:
    salida = []
    for p in planes:
        o = s.PlanOut.model_validate(p)
        actividades = list(
            await session.scalars(select(ActividadBienestar).where(ActividadBienestar.plan_id == p.id))
        )
        vigentes = [a for a in actividades if a.estado != EstadoActividad.CANCELADA]
        realizadas = [a for a in actividades if a.estado == EstadoActividad.REALIZADA]
        o.actividades, o.realizadas = len(vigentes), len(realizadas)
        o.presupuesto_programado = sum((a.presupuesto for a in vigentes), Decimal(0))
        o.costo_ejecutado = sum((a.costo_real or Decimal(0) for a in realizadas), Decimal(0))
        participantes = set()
        if realizadas:
            filas = await session.scalars(
                select(AsistenciaBienestar.colaborador_id).where(
                    AsistenciaBienestar.actividad_id.in_([a.id for a in realizadas])
                )
            )
            lista = list(filas)
            o.participaciones, participantes = len(lista), set(lista)
        activos = await session.scalar(
            select(func.count()).where(
                Colaborador.empresa_id == p.empresa_id, Colaborador.estado == EstadoColaborador.ACTIVO
            )
        )
        if activos:
            o.cobertura_pct = (Decimal(len(participantes)) * 100 / activos).quantize(Decimal("0.01"))
        salida.append(o)
    return salida


async def listar_planes(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.PlanOut]:
    planes = await crud.listar(
        session, PlanBienestar, PlanBienestar.empresa_id == empresa_id, orden=PlanBienestar.anio.desc()
    )
    return await _planes_out(session, planes)


async def crear_plan(session: AsyncSession, datos: s.PlanIn) -> s.PlanOut:
    plan = await crud.guardar(session, PlanBienestar(**datos.model_dump()), "Ya existe el plan de ese año")
    return (await _planes_out(session, [plan]))[0]


async def _actividades_out(
    session: AsyncSession, actividades: list[ActividadBienestar]
) -> list[s.ActividadOut]:
    conteos = {
        a: (n, acomp)
        for a, n, acomp in await session.execute(
            select(
                AsistenciaBienestar.actividad_id,
                func.count(),
                func.coalesce(func.sum(AsistenciaBienestar.acompanantes), 0),
            )
            .where(AsistenciaBienestar.actividad_id.in_([a.id for a in actividades]))
            .group_by(AsistenciaBienestar.actividad_id)
        )
    }
    salida = []
    for a in actividades:
        o = s.ActividadOut.model_validate(a)
        o.asistentes, o.acompanantes = conteos.get(a.id, (0, 0))
        salida.append(o)
    return salida


async def listar_actividades(session: AsyncSession, plan_id: uuid.UUID) -> list[s.ActividadOut]:
    actividades = await crud.listar(
        session,
        ActividadBienestar,
        ActividadBienestar.plan_id == plan_id,
        orden=ActividadBienestar.fecha_programada,
    )
    return await _actividades_out(session, actividades)


async def crear_actividad(session: AsyncSession, datos: s.ActividadIn) -> s.ActividadOut:
    plan = await crud.obtener(session, PlanBienestar, datos.plan_id, "Plan")
    if datos.fecha_programada.year != plan.anio:
        raise ReglaNegocio(f"La actividad debe programarse en {plan.anio}")
    actividad = ActividadBienestar(**datos.model_dump(), estado=EstadoActividad.PROGRAMADA)
    session.add(actividad)
    await session.commit()
    return (await _actividades_out(session, [actividad]))[0]


async def actualizar_actividad(
    session: AsyncSession, actividad_id: uuid.UUID, datos: s.ActividadActualizar, hoy: date
) -> s.ActividadOut:
    a = await crud.obtener(session, ActividadBienestar, actividad_id, "Actividad")
    if a.estado != EstadoActividad.PROGRAMADA:
        raise ReglaNegocio("La actividad ya fue cerrada")
    if datos.estado == EstadoActividad.REALIZADA:
        if a.fecha_programada > hoy:
            raise ReglaNegocio("Una actividad futura no puede marcarse como realizada")
        if datos.costo_real is None:
            raise ReglaNegocio("Registre el costo real de la actividad", codigo="falta_costo")
    a.estado = datos.estado
    a.costo_real = datos.costo_real if datos.estado == EstadoActividad.REALIZADA else None
    await session.commit()
    return (await _actividades_out(session, [a]))[0]


async def asistentes(session: AsyncSession, actividad_id: uuid.UUID) -> list[s.AsistenteOut]:
    filas = list(
        await session.scalars(
            select(AsistenciaBienestar).where(AsistenciaBienestar.actividad_id == actividad_id)
        )
    )
    mapa = await nombres(session, {f.colaborador_id for f in filas})
    return sorted(
        (
            s.AsistenteOut(
                colaborador_id=f.colaborador_id,
                colaborador_nombre=mapa.get(f.colaborador_id, ""),
                acompanantes=f.acompanantes,
            )
            for f in filas
        ),
        key=lambda x: x.colaborador_nombre,
    )


async def registrar_asistencia(
    session: AsyncSession, actividad_id: uuid.UUID, datos: s.AsistenciaIn
) -> list[s.AsistenteOut]:
    a = await crud.obtener(session, ActividadBienestar, actividad_id, "Actividad")
    if a.estado == EstadoActividad.CANCELADA:
        raise ReglaNegocio("La actividad fue cancelada")
    if datos.acompanantes and not a.incluye_familia:
        raise ReglaNegocio("La actividad no incluye familia: no admite acompañantes")
    plan = await session.get(PlanBienestar, a.plan_id)
    validos = set(
        await session.scalars(
            select(Colaborador.id).where(
                Colaborador.id.in_(datos.colaborador_ids), Colaborador.empresa_id == plan.empresa_id
            )
        )
    )
    if len(validos) != len(set(datos.colaborador_ids)):
        raise ReglaNegocio("Hay colaboradores de otra empresa en la lista")
    ya = set(
        await session.scalars(
            select(AsistenciaBienestar.colaborador_id).where(AsistenciaBienestar.actividad_id == a.id)
        )
    )
    for cid in validos - ya:
        session.add(
            AsistenciaBienestar(actividad_id=a.id, colaborador_id=cid, acompanantes=datos.acompanantes)
        )
    await session.commit()
    return await asistentes(session, a.id)


async def lanzar_satisfaccion(
    session: AsyncSession, actividad_id: uuid.UUID, datos: s.SatisfaccionIn, hoy: date
) -> s.ActividadOut:
    """Encuesta anónima de satisfacción para los asistentes (motor de encuestas, mínimo 5 personas)."""
    a = await crud.obtener(session, ActividadBienestar, actividad_id, "Actividad")
    if a.estado != EstadoActividad.REALIZADA:
        raise ReglaNegocio("La encuesta se envía después de realizar la actividad")
    if a.aplicacion_encuesta_id:
        raise Conflicto("La actividad ya tiene encuesta de satisfacción")
    plan = await session.get(PlanBienestar, a.plan_id)
    ids = list(
        await session.scalars(
            select(AsistenciaBienestar.colaborador_id).where(AsistenciaBienestar.actividad_id == a.id)
        )
    )
    encuesta = await session.scalar(
        select(Encuesta)
        .where(Encuesta.empresa_id == plan.empresa_id, Encuesta.tipo == TipoEncuesta.SATISFACCION_EVENTO)
        .order_by(Encuesta.created_at.desc())
        .limit(1)
    )
    if encuesta is None:
        p = PLANTILLAS[TipoEncuesta.SATISFACCION_EVENTO.value]
        encuesta = Encuesta(
            empresa_id=plan.empresa_id,
            nombre=p["nombre"],
            tipo=TipoEncuesta.SATISFACCION_EVENTO,
            anonima=p["anonima"],
            descripcion=p.get("descripcion"),
            preguntas=p["preguntas"],
        )
        session.add(encuesta)
        await session.flush()
    # `lanzar` exige al menos 5 invitados en una encuesta anónima: con menos no hay anonimato real.
    aplicacion = await encuestas.lanzar(
        session,
        encuesta.id,
        encuestas_s.LanzarIn(desde=hoy, hasta=hoy + timedelta(days=datos.dias), colaborador_ids=ids),
    )
    a.aplicacion_encuesta_id = aplicacion.id
    await session.commit()
    return (await _actividades_out(session, [a]))[0]


# ======================= beneficios =======================


async def listar_beneficios(session: AsyncSession, empresa_id: uuid.UUID) -> list[Beneficio]:
    return await crud.listar(
        session,
        Beneficio,
        Beneficio.empresa_id == empresa_id,
        Beneficio.deleted_at.is_(None),
        orden=Beneficio.nombre,
    )


async def crear_beneficio(session: AsyncSession, datos: s.BeneficioIn) -> Beneficio:
    if datos.tipo == TipoBeneficio.AUXILIO_CONECTIVIDAD and datos.constituye_salario:
        raise ReglaNegocio("El auxilio de conectividad no constituye salario (Ley 2088/2021)")
    return await crud.guardar(session, Beneficio(**datos.model_dump()), "Beneficio duplicado")


async def _otorgados_out(session: AsyncSession, filas: list[BeneficioOtorgado]) -> list[s.OtorgadoOut]:
    beneficios = {
        b.id: b
        for b in await session.scalars(
            select(Beneficio).where(Beneficio.id.in_({f.beneficio_id for f in filas}))
        )
    }
    mapa = await nombres(session, {f.colaborador_id for f in filas})
    salida = []
    for f in filas:
        o = s.OtorgadoOut.model_validate(f)
        b = beneficios.get(f.beneficio_id)
        if b:
            o.beneficio_nombre, o.tipo, o.constituye_salario = b.nombre, b.tipo, b.constituye_salario
        o.colaborador_nombre = mapa.get(f.colaborador_id, "")
        salida.append(o)
    return salida


async def listar_otorgados(
    session: AsyncSession, empresa_id: uuid.UUID, anio: int, colaborador_id: uuid.UUID | None = None
) -> list[s.OtorgadoOut]:
    consulta = (
        select(BeneficioOtorgado)
        .join(Beneficio, Beneficio.id == BeneficioOtorgado.beneficio_id)
        .where(
            Beneficio.empresa_id == empresa_id,
            BeneficioOtorgado.fecha >= date(anio, 1, 1),
            BeneficioOtorgado.fecha <= date(anio, 12, 31),
        )
    )
    if colaborador_id:
        consulta = consulta.where(BeneficioOtorgado.colaborador_id == colaborador_id)
    filas = list(await session.scalars(consulta.order_by(BeneficioOtorgado.fecha.desc())))
    return await _otorgados_out(session, filas)


async def otorgar(session: AsyncSession, datos: s.OtorgarIn) -> s.OtorgadoOut:
    b = await crud.obtener(session, Beneficio, datos.beneficio_id, "Beneficio")
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if colaborador.empresa_id != b.empresa_id:
        raise ReglaNegocio("El beneficio es de otra empresa")
    contrato = await session.scalar(
        select(Contrato).where(
            Contrato.colaborador_id == colaborador.id,
            Contrato.estado == EstadoContrato.VIGENTE,
            Contrato.fecha_inicio <= datos.fecha,
        )
    )
    if contrato is None:
        raise ReglaNegocio("El colaborador no tiene contrato vigente en esa fecha")
    if b.tipo == TipoBeneficio.AUXILIO_CONECTIVIDAD and contrato.modalidad not in MODALIDADES_CONECTIVIDAD:
        raise ReglaNegocio(
            "El auxilio de conectividad aplica a trabajo en casa, teletrabajo o trabajo remoto",
            codigo="modalidad_no_aplica",
        )
    valor = datos.valor if datos.valor is not None else b.valor
    if datos.genera_novedad_prenomina and not valor:
        raise ReglaNegocio("Para llevarlo a prenómina indique el valor")
    otorgado = BeneficioOtorgado(**{**datos.model_dump(), "valor": valor}, anulado=False)
    session.add(otorgado)
    await session.commit()
    return (await _otorgados_out(session, [otorgado]))[0]


async def anular_otorgado(session: AsyncSession, otorgado_id: uuid.UUID) -> None:
    o = await crud.obtener(session, BeneficioOtorgado, otorgado_id, "Beneficio otorgado")
    o.anulado = True
    await session.commit()
