"""Onboarding, offboarding, paz y salvo y rotación.

Los procesos se instancian desde contratos: `iniciar_onboarding` al crear un contrato e
`iniciar_offboarding` al terminarlo. Ambas funciones solo agregan objetos a la sesión; el
caso de uso de contratos hace el único `commit`.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.ciclo_vida import analitica
from app.modules.ciclo_vida import schemas as s
from app.modules.ciclo_vida.models import (
    AccesoSistema,
    ActivoAsignado,
    AreaResponsable,
    EstadoPazSalvo,
    EstadoProceso,
    EstadoTarea,
    PazSalvo,
    PlantillaChecklist,
    PlantillaTarea,
    Proceso,
    ProcesoTarea,
    TipoProceso,
)
from app.modules.ciclo_vida.plantillas import AREAS_PAZ_SALVO, TAREAS_POR_DEFECTO
from app.modules.contratos.models import Contrato, Terminacion
from app.modules.encuestas.models import (
    Aplicacion,
    Encuesta,
    EstadoAplicacion,
    Participacion,
    RespuestaIdentificada,
    TipoEncuesta,
)
from app.modules.encuestas.plantillas import PLANTILLAS
from app.modules.organizacion.models import Area, Cargo
from app.modules.personal.models import Colaborador
from app.modules.seguridad.models import Usuario
from app.modules.sst import service as sst
from app.modules.tiempos.comun import festivos, nombres
from app.reglas_legales.festivos import sumar_dias_habiles
from app.shared import crud
from app.shared.ids import uuid7
from app.shared.types import ahora_utc

# Encuestas identificadas que acompañan cada proceso: (tipo, días desde el evento, días para responder)
_ENCUESTAS = {
    TipoProceso.ONBOARDING: [(TipoEncuesta.ONBOARDING_30, 30, 14), (TipoEncuesta.ONBOARDING_90, 90, 14)],
    TipoProceso.OFFBOARDING: [(TipoEncuesta.RETIRO, 0, 15)],
}


# ======================= instanciación (desde contratos) =======================


async def _tareas_plantilla(
    session: AsyncSession, empresa_id: uuid.UUID, tipo: TipoProceso, cargo_id: uuid.UUID | None
) -> list[tuple[str, AreaResponsable, int, bool]]:
    """Plantilla del cargo, si existe; si no, la general de la empresa; si no, la de la plataforma."""
    plantillas = list(
        await session.scalars(
            select(PlantillaChecklist).where(
                PlantillaChecklist.empresa_id == empresa_id,
                PlantillaChecklist.tipo == tipo,
                PlantillaChecklist.deleted_at.is_(None),
            )
        )
    )
    elegida = next(
        (p for p in plantillas if p.cargo_id is not None and p.cargo_id == cargo_id), None
    ) or next((p for p in plantillas if p.cargo_id is None), None)
    if elegida is None:
        return TAREAS_POR_DEFECTO[tipo]
    return [(t.nombre, t.area_responsable, t.dias_desde_evento, t.obligatoria) for t in elegida.tareas]


async def _encuesta_de_tipo(session: AsyncSession, empresa_id: uuid.UUID, tipo: TipoEncuesta) -> Encuesta:
    """La encuesta más reciente de ese tipo en la empresa; si no existe, se crea desde la plantilla."""
    encuesta = await session.scalar(
        select(Encuesta)
        .where(Encuesta.empresa_id == empresa_id, Encuesta.tipo == tipo)
        .order_by(Encuesta.created_at.desc())
        .limit(1)
    )
    if encuesta is None:
        p = PLANTILLAS[tipo.value]
        encuesta = Encuesta(
            id=uuid7(),
            empresa_id=empresa_id,
            nombre=p["nombre"],
            tipo=tipo,
            anonima=p["anonima"],
            descripcion=p.get("descripcion"),
            preguntas=p["preguntas"],
        )
        session.add(encuesta)
        await session.flush()
    return encuesta


async def _programar_encuestas(session: AsyncSession, proceso: Proceso) -> None:
    for tipo, dias, plazo in _ENCUESTAS[proceso.tipo]:
        encuesta = await _encuesta_de_tipo(session, proceso.empresa_id, tipo)
        if encuesta.anonima:
            continue  # una encuesta anónima nunca se aplica a una sola persona
        desde = proceso.fecha_evento + timedelta(days=dias)
        aplicacion = Aplicacion(
            id=uuid7(),
            encuesta_id=encuesta.id,
            desde=desde,
            # Si el evento se registra tarde, la persona conserva el plazo completo desde hoy.
            hasta=max(desde, date.today()) + timedelta(days=plazo),
            estado=EstadoAplicacion.ABIERTA,
            anonima=False,
            preguntas=encuesta.preguntas,
            umbral_minimo_reporte=1,
            poblacion={"proceso_id": str(proceso.id), "colaboradores": 1},
        )
        session.add(aplicacion)
        await session.flush()
        session.add(Participacion(aplicacion_id=aplicacion.id, colaborador_id=proceso.colaborador_id))


async def _instanciar(session: AsyncSession, contrato: Contrato, tipo: TipoProceso, fecha: date) -> Proceso:
    with session.no_autoflush:
        tareas = await _tareas_plantilla(session, contrato.empresa_id, tipo, contrato.cargo_id)
        dias_festivos = await festivos(session, fecha, fecha + timedelta(days=400))
        proceso = Proceso(
            id=uuid7(),
            empresa_id=contrato.empresa_id,
            colaborador_id=contrato.colaborador_id,
            contrato_id=contrato.id,
            tipo=tipo,
            fecha_evento=fecha,
            estado=EstadoProceso.ABIERTO,
        )
        proceso.tareas = [
            ProcesoTarea(
                orden=i,
                nombre=nombre,
                area_responsable=area,
                obligatoria=obligatoria,
                vence_el=sumar_dias_habiles(fecha, dias, dias_festivos, contrato.sabado_laboral),
                estado=EstadoTarea.PENDIENTE,
            )
            for i, (nombre, area, dias, obligatoria) in enumerate(tareas, start=1)
        ]
        proceso.paz_salvos = (
            [PazSalvo(area=a, estado=EstadoPazSalvo.PENDIENTE, pendientes=[]) for a in AREAS_PAZ_SALVO]
            if tipo == TipoProceso.OFFBOARDING
            else []
        )
        session.add(proceso)
    await session.flush()
    await _programar_encuestas(session, proceso)
    return proceso


async def iniciar_onboarding(session: AsyncSession, contrato: Contrato) -> Proceso:
    return await _instanciar(session, contrato, TipoProceso.ONBOARDING, contrato.fecha_inicio)


async def iniciar_offboarding(session: AsyncSession, contrato: Contrato, fecha_retiro: date) -> Proceso:
    # El onboarding que siga abierto deja de tener sentido.
    with session.no_autoflush:
        abiertos = await session.scalars(
            select(Proceso).where(
                Proceso.contrato_id == contrato.id,
                Proceso.tipo == TipoProceso.ONBOARDING,
                Proceso.estado == EstadoProceso.ABIERTO,
            )
        )
        for p in abiertos:
            p.estado = EstadoProceso.CANCELADO
            p.observaciones = "Cancelado por la terminación del contrato"
    await sst.ordenar_egreso(session, contrato, fecha_retiro)
    return await _instanciar(session, contrato, TipoProceso.OFFBOARDING, fecha_retiro)


# ======================= plantillas =======================


async def listar_plantillas(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.PlantillaOut]:
    plantillas = await crud.listar(
        session,
        PlantillaChecklist,
        PlantillaChecklist.empresa_id == empresa_id,
        PlantillaChecklist.deleted_at.is_(None),
        orden=PlantillaChecklist.nombre,
    )
    cargos = dict(
        (await session.execute(select(Cargo.id, Cargo.nombre).where(Cargo.empresa_id == empresa_id))).all()
    )
    salida = []
    for p in plantillas:
        o = s.PlantillaOut.model_validate(p)
        o.cargo_nombre = cargos.get(p.cargo_id)
        salida.append(o)
    return salida


def plantillas_por_defecto() -> dict[str, list[s.PlantillaTareaIn]]:
    return {
        tipo.value: [
            s.PlantillaTareaIn(nombre=n, area_responsable=a, dias_desde_evento=d, obligatoria=o)
            for n, a, d, o in tareas
        ]
        for tipo, tareas in TAREAS_POR_DEFECTO.items()
    }


async def crear_plantilla(session: AsyncSession, datos: s.PlantillaIn) -> s.PlantillaOut:
    existente = await session.scalar(
        select(PlantillaChecklist.id).where(
            PlantillaChecklist.empresa_id == datos.empresa_id,
            PlantillaChecklist.tipo == datos.tipo,
            PlantillaChecklist.deleted_at.is_(None),
            PlantillaChecklist.cargo_id.is_(None)
            if datos.cargo_id is None
            else PlantillaChecklist.cargo_id == datos.cargo_id,
        )
    )
    if existente:
        raise Conflicto("Ya existe una plantilla de ese tipo para ese cargo; retírela antes de crear otra")
    plantilla = PlantillaChecklist(**datos.model_dump(exclude={"tareas"}))
    plantilla.tareas = [
        PlantillaTarea(orden=i, **t.model_dump()) for i, t in enumerate(datos.tareas, start=1)
    ]
    session.add(plantilla)
    await session.commit()
    return next(p for p in await listar_plantillas(session, datos.empresa_id) if p.id == plantilla.id)


async def retirar_plantilla(session: AsyncSession, plantilla_id: uuid.UUID) -> None:
    plantilla = await crud.obtener(session, PlantillaChecklist, plantilla_id, "Plantilla")
    plantilla.deleted_at = ahora_utc()
    await session.commit()


# ======================= procesos =======================


def _bloqueos(proceso: Proceso, activos: list[ActivoAsignado], accesos: list[AccesoSistema]) -> list[str]:
    bloqueos = [
        f"Tarea pendiente: {t.nombre}"
        for t in proceso.tareas
        if t.obligatoria and t.estado == EstadoTarea.PENDIENTE
    ]
    if proceso.tipo == TipoProceso.OFFBOARDING:
        for p in proceso.paz_salvos:
            if p.estado == EstadoPazSalvo.PENDIENTE:
                bloqueos.append(f"Paz y salvo sin firmar: {p.area.value}")
            elif p.estado == EstadoPazSalvo.CON_PENDIENTES:
                bloqueos.append(f"Paz y salvo con pendientes: {p.area.value}")
        bloqueos += [f"Activo sin devolver: {a.descripcion}" for a in activos if a.devuelto_el is None]
        bloqueos += [f"Acceso sin bloquear: {a.sistema}" for a in accesos if a.bloqueado_el is None]
    return bloqueos


async def _resumenes(session: AsyncSession, procesos: list[Proceso], hoy: date) -> list[s.ProcesoResumen]:
    if not procesos:
        return []
    nombres_col = await nombres(session, {p.colaborador_id for p in procesos})
    filas = await session.execute(
        select(Contrato.id, Contrato.numero, Cargo.nombre, Area.nombre)
        .join(Cargo, Cargo.id == Contrato.cargo_id)
        .outerjoin(Area, Area.id == Contrato.area_id)
        .where(Contrato.id.in_({p.contrato_id for p in procesos}))
    )
    contratos = {i: (n, c, a) for i, n, c, a in filas}
    salida = []
    for p in procesos:
        numero, cargo, area = contratos[p.contrato_id]
        total = len(p.tareas)
        hechas = sum(t.estado != EstadoTarea.PENDIENTE for t in p.tareas)
        salida.append(
            s.ProcesoResumen(
                id=p.id,
                colaborador_id=p.colaborador_id,
                colaborador_nombre=nombres_col.get(p.colaborador_id, ""),
                cargo_nombre=cargo,
                area_nombre=area,
                contrato_id=p.contrato_id,
                contrato_numero=numero,
                tipo=p.tipo,
                fecha_evento=p.fecha_evento,
                estado=p.estado,
                cerrado_el=p.cerrado_el,
                tareas_total=total,
                tareas_hechas=hechas,
                tareas_vencidas=sum(t.estado == EstadoTarea.PENDIENTE and t.vence_el < hoy for t in p.tareas),
                avance=round(hechas * 100 / total) if total else 100,
            )
        )
    return salida


async def listar_procesos(
    session: AsyncSession,
    empresa_id: uuid.UUID,
    hoy: date,
    tipo: TipoProceso | None = None,
    estado: EstadoProceso | None = None,
) -> list[s.ProcesoResumen]:
    consulta = select(Proceso).where(Proceso.empresa_id == empresa_id)
    if tipo:
        consulta = consulta.where(Proceso.tipo == tipo)
    if estado:
        consulta = consulta.where(Proceso.estado == estado)
    procesos = list(await session.scalars(consulta.order_by(Proceso.fecha_evento.desc())))
    return await _resumenes(session, procesos, hoy)


async def _usuarios(session: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict((await session.execute(select(Usuario.id, Usuario.nombre).where(Usuario.id.in_(ids)))).all())


async def detalle(session: AsyncSession, proceso_id: uuid.UUID, hoy: date) -> s.ProcesoDetalle:
    proceso = await crud.obtener(session, Proceso, proceso_id, "Proceso")
    resumen = (await _resumenes(session, [proceso], hoy))[0]
    activos = await crud.listar(
        session,
        ActivoAsignado,
        ActivoAsignado.colaborador_id == proceso.colaborador_id,
        orden=ActivoAsignado.entregado_el,
    )
    accesos = await crud.listar(
        session,
        AccesoSistema,
        AccesoSistema.colaborador_id == proceso.colaborador_id,
        orden=AccesoSistema.sistema,
    )
    usuarios = await _usuarios(
        session, {t.completada_por for t in proceso.tareas} | {p.aprobador_id for p in proceso.paz_salvos}
    )
    tareas = []
    for t in proceso.tareas:
        o = s.TareaOut.model_validate(t)
        o.completada_por_nombre = usuarios.get(t.completada_por)
        tareas.append(o)
    paz = []
    for p in proceso.paz_salvos:
        o = s.PazSalvoOut.model_validate(p)
        o.aprobador_nombre = usuarios.get(p.aprobador_id)
        paz.append(o)
    encuestas = await session.execute(
        select(Aplicacion, Encuesta.nombre, Participacion.completada)
        .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
        .join(Participacion, Participacion.aplicacion_id == Aplicacion.id)
        .where(Participacion.colaborador_id == proceso.colaborador_id)
        .order_by(Aplicacion.desde)
    )
    vinculadas = [
        s.EncuestaVinculada(aplicacion_id=a.id, nombre=n, desde=a.desde, hasta=a.hasta, respondida=c)
        for a, n, c in encuestas
        if (a.poblacion or {}).get("proceso_id") == str(proceso.id)
    ]
    causal = None
    if proceso.tipo == TipoProceso.OFFBOARDING:
        causal = await session.scalar(
            select(Terminacion.causal).where(Terminacion.contrato_id == proceso.contrato_id)
        )
    return s.ProcesoDetalle(
        **resumen.model_dump(),
        causal_retiro=causal,
        tareas=tareas,
        paz_salvos=paz,
        activos=[s.ActivoOut.model_validate(a) for a in activos],
        accesos=[s.AccesoOut.model_validate(a) for a in accesos],
        encuestas=vinculadas,
        bloqueos=_bloqueos(proceso, activos, accesos) if proceso.estado == EstadoProceso.ABIERTO else [],
    )


def _abierto(proceso: Proceso) -> None:
    if proceso.estado != EstadoProceso.ABIERTO:
        raise ReglaNegocio("El proceso ya no está abierto")


async def actualizar_tarea(
    session: AsyncSession, principal: Principal, tarea_id: uuid.UUID, datos: s.TareaActualizar
) -> None:
    tarea = await crud.obtener(session, ProcesoTarea, tarea_id, "Tarea")
    _abierto(await crud.obtener(session, Proceso, tarea.proceso_id, "Proceso"))
    if datos.estado == EstadoTarea.NO_APLICA and tarea.obligatoria and not datos.observacion:
        raise ReglaNegocio("Indique por qué una tarea obligatoria no aplica")
    tarea.estado = datos.estado
    tarea.observacion = datos.observacion
    if datos.estado == EstadoTarea.PENDIENTE:
        tarea.completada_por, tarea.completada_at = None, None
    else:
        tarea.completada_por, tarea.completada_at = principal.usuario_id, ahora_utc()
    await session.commit()


async def cerrar_proceso(session: AsyncSession, proceso_id: uuid.UUID, hoy: date) -> s.ProcesoDetalle:
    proceso = await crud.obtener(session, Proceso, proceso_id, "Proceso")
    _abierto(proceso)
    info = await detalle(session, proceso_id, hoy)
    if info.bloqueos:
        raise ReglaNegocio(
            "El proceso tiene pendientes", codigo="proceso_con_pendientes", detalle=info.bloqueos
        )
    proceso.estado = EstadoProceso.CERRADO
    proceso.cerrado_el = hoy
    await session.commit()
    return await detalle(session, proceso_id, hoy)


# ======================= paz y salvo =======================


async def _puede_firmar(session: AsyncSession, principal: Principal, paz: PazSalvo, proceso: Proceso) -> None:
    """Con alcance empresa se firma cualquier área; un líder solo la de jefe inmediato de su equipo."""
    if principal.alcance_maximo("paz_salvo:aprobar") == Alcance.EMPRESA:
        return
    jefe = await session.scalar(select(Contrato.jefe_inmediato_id).where(Contrato.id == proceso.contrato_id))
    if paz.area != AreaResponsable.JEFE or jefe is None or jefe != principal.colaborador_id:
        raise Prohibido("Solo el jefe inmediato o Talento Humano pueden firmar este paz y salvo")


async def firmar_paz_salvo(
    session: AsyncSession, principal: Principal, paz_id: uuid.UUID, datos: s.PazSalvoIn
) -> s.PazSalvoOut:
    paz = await crud.obtener(session, PazSalvo, paz_id, "Paz y salvo")
    proceso = await crud.obtener(session, Proceso, paz.proceso_id, "Proceso")
    _abierto(proceso)
    await _puede_firmar(session, principal, paz, proceso)
    if datos.estado == EstadoPazSalvo.CON_PENDIENTES and not datos.pendientes:
        raise ReglaNegocio("Describa los pendientes")
    paz.estado = datos.estado
    paz.pendientes = datos.pendientes if datos.estado == EstadoPazSalvo.CON_PENDIENTES else []
    # Un descuento de nómina exige autorización escrita del trabajador (CST art. 149): aquí solo se informa.
    paz.valor_descuento = datos.valor_descuento if datos.estado == EstadoPazSalvo.CON_PENDIENTES else None
    paz.aprobador_id = principal.usuario_id
    paz.firmado_at = ahora_utc()
    await session.commit()
    salida = s.PazSalvoOut.model_validate(paz)
    salida.aprobador_nombre = principal.nombre
    return salida


async def paz_salvos_pendientes(session: AsyncSession, principal: Principal) -> list[s.PazSalvoOut]:
    consulta = (
        select(PazSalvo, Proceso)
        .join(Proceso, Proceso.id == PazSalvo.proceso_id)
        .where(Proceso.estado == EstadoProceso.ABIERTO, PazSalvo.estado != EstadoPazSalvo.APROBADO)
    )
    if principal.alcance_maximo("paz_salvo:aprobar") != Alcance.EMPRESA:
        if principal.colaborador_id is None:
            return []
        consulta = consulta.join(Contrato, Contrato.id == Proceso.contrato_id).where(
            PazSalvo.area == AreaResponsable.JEFE, Contrato.jefe_inmediato_id == principal.colaborador_id
        )
    filas = (await session.execute(consulta.order_by(Proceso.fecha_evento))).all()
    nombres_col = await nombres(session, {p.colaborador_id for _, p in filas})
    salida = []
    for paz, proceso in filas:
        o = s.PazSalvoOut.model_validate(paz)
        o.colaborador_nombre = nombres_col.get(proceso.colaborador_id)
        salida.append(o)
    return salida


# ======================= activos y accesos =======================


async def listar_activos(session: AsyncSession, colaborador_id: uuid.UUID) -> list[ActivoAsignado]:
    return await crud.listar(
        session,
        ActivoAsignado,
        ActivoAsignado.colaborador_id == colaborador_id,
        orden=ActivoAsignado.entregado_el,
    )


async def asignar_activo(session: AsyncSession, datos: s.ActivoIn) -> ActivoAsignado:
    return await crud.guardar(session, ActivoAsignado(**datos.model_dump()), "Activo duplicado")


async def devolver_activo(
    session: AsyncSession, activo_id: uuid.UUID, datos: s.DevolucionIn
) -> ActivoAsignado:
    activo = await crud.obtener(session, ActivoAsignado, activo_id, "Activo")
    if activo.devuelto_el is not None:
        raise ReglaNegocio("El activo ya fue devuelto")
    if datos.devuelto_el < activo.entregado_el:
        raise ReglaNegocio("La devolución no puede ser anterior a la entrega")
    activo.devuelto_el, activo.estado_devolucion = datos.devuelto_el, datos.estado_devolucion
    await session.commit()
    return activo


async def listar_accesos(session: AsyncSession, colaborador_id: uuid.UUID) -> list[AccesoSistema]:
    return await crud.listar(
        session, AccesoSistema, AccesoSistema.colaborador_id == colaborador_id, orden=AccesoSistema.sistema
    )


async def otorgar_acceso(session: AsyncSession, datos: s.AccesoIn) -> AccesoSistema:
    return await crud.guardar(session, AccesoSistema(**datos.model_dump()), "Acceso duplicado")


async def bloquear_acceso(session: AsyncSession, acceso_id: uuid.UUID, datos: s.BloqueoIn) -> AccesoSistema:
    acceso = await crud.obtener(session, AccesoSistema, acceso_id, "Acceso")
    if acceso.bloqueado_el is not None:
        raise ReglaNegocio("El acceso ya está bloqueado")
    if datos.bloqueado_el < acceso.otorgado_el:
        raise ReglaNegocio("El bloqueo no puede ser anterior al otorgamiento")
    acceso.bloqueado_el = datos.bloqueado_el
    await session.commit()
    return acceso


# ======================= rotación =======================


async def rotacion(session: AsyncSession, empresa_id: uuid.UUID, anio: int, hoy: date) -> s.Rotacion:
    if anio > hoy.year:
        raise NoEncontrado("No hay datos de un año futuro")

    filas = await session.execute(
        select(Contrato, Area.nombre, Colaborador.fecha_ingreso_empresa)
        .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
        .outerjoin(Area, Area.id == Contrato.area_id)
        .where(Contrato.empresa_id == empresa_id)
    )
    vinculos = [
        analitica.Vinculo(
            colaborador_id=c.colaborador_id,
            inicio=c.fecha_inicio,
            retiro=c.terminacion.fecha if c.terminacion else None,
            clasificacion=c.terminacion.clasificacion.value if c.terminacion else None,
            causal=c.terminacion.causal.value if c.terminacion else None,
            area=area,
            ingreso_empresa=ingreso if ingreso and ingreso <= c.fecha_inicio else c.fecha_inicio,
        )
        for c, area, ingreso in filas
    ]
    r = analitica.resumen_anual(vinculos, anio, hoy)

    # Motivo principal declarado en las entrevistas de retiro del año (encuesta identificada). Cuentan en el
    # año en que se enviaron, igual que las enviadas: un retiro de diciembre se puede responder en enero.
    respuestas = await session.scalars(
        select(RespuestaIdentificada.respuestas)
        .join(Aplicacion, Aplicacion.id == RespuestaIdentificada.aplicacion_id)
        .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
        .where(
            Encuesta.empresa_id == empresa_id,
            Encuesta.tipo == TipoEncuesta.RETIRO,
            Aplicacion.desde >= date(anio, 1, 1),
            Aplicacion.desde <= date(anio, 12, 31),
        )
    )
    motivos: dict[str, int] = {}
    respondidas = 0
    for resp in respuestas:
        respondidas += 1
        motivo = (resp or {}).get("motivo")
        if motivo:
            motivos[motivo] = motivos.get(motivo, 0) + 1
    enviadas = await session.scalar(
        select(func.count())
        .select_from(Participacion)
        .join(Aplicacion, Aplicacion.id == Participacion.aplicacion_id)
        .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
        .where(
            Encuesta.empresa_id == empresa_id,
            Encuesta.tipo == TipoEncuesta.RETIRO,
            Aplicacion.desde >= date(anio, 1, 1),
            Aplicacion.desde <= date(anio, 12, 31),
        )
    )
    return s.Rotacion(
        anio=anio,
        meses=[s.PeriodoOut.model_validate(m) for m in r.meses],
        anual=s.PeriodoOut.model_validate(r.anual),
        por_area=[s.PeriodoOut.model_validate(a) for a in r.por_area],
        por_causal=r.por_causal,
        por_antiguedad=r.por_antiguedad,
        retiro_temprano_pct=r.retiro_temprano_pct,
        motivos_entrevista=dict(sorted(motivos.items(), key=lambda x: -x[1])),
        entrevistas_respondidas=respondidas,
        entrevistas_enviadas=enviadas or 0,
    )
