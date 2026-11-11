"""SG-SST: exámenes médicos ocupacionales, restricciones, dotación y EPP, batería psicosocial."""

import uuid
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AccesoSensible
from app.core.errors import ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos.models import Contrato, EstadoContrato, Terminacion
from app.modules.organizacion.models import Area, Cargo
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.sst import schemas as s
from app.modules.sst.models import (
    ActividadIntervencion,
    ConceptoAptitud,
    Elemento,
    ElementoCargo,
    EntregaElemento,
    EstadoOrden,
    MomentoExamen,
    MotivoEntrega,
    OrdenExamen,
    OrigenRestriccion,
    PsicosocialAplicacion,
    PsicosocialResultado,
    RestriccionMedica,
    ResultadoExamen,
    TipoElemento,
)
from app.modules.tiempos.comun import festivos, nombres, numero, smlmv, valor_vigente_o_error
from app.reglas_legales import sst as reglas
from app.reglas_legales.codigos import CodigoParametro as C
from app.shared import crud

UMBRAL_REPORTE_PSICOSOCIAL = 5  # resultados por área con menos personas no se registran (reidentificación)

# ======================= exámenes médicos =======================


async def _ordenes_out(session: AsyncSession, ordenes: list[OrdenExamen], hoy: date) -> list[s.OrdenOut]:
    if not ordenes:
        return []
    nombres_col = await nombres(session, {o.colaborador_id for o in ordenes})
    resultados = {
        r.orden_id: r
        for r in await session.scalars(
            select(ResultadoExamen).where(ResultadoExamen.orden_id.in_([o.id for o in ordenes]))
        )
    }
    cargos = dict(
        (
            await session.execute(
                select(Contrato.colaborador_id, Cargo.nombre)
                .join(Cargo, Cargo.id == Contrato.cargo_id)
                .where(Contrato.colaborador_id.in_({o.colaborador_id for o in ordenes}))
                .order_by(Contrato.fecha_inicio)
            )
        ).all()
    )
    salida = []
    for o in ordenes:
        out = s.OrdenOut.model_validate(o)
        out.colaborador_nombre = nombres_col.get(o.colaborador_id, "")
        out.cargo_nombre = cargos.get(o.colaborador_id)
        r = resultados.get(o.id)
        if r is not None:
            out.resultado = s.ResultadoOut.model_validate(r)
            out.resultado.tiene_recomendaciones = bool(r.recomendaciones)
        out.vencida = o.estado == EstadoOrden.ORDENADA and o.fecha_limite is not None and o.fecha_limite < hoy
        salida.append(out)
    return salida


async def listar_ordenes(
    session: AsyncSession,
    empresa_id: uuid.UUID,
    hoy: date,
    estado: EstadoOrden | None = None,
    momento: MomentoExamen | None = None,
    colaborador_id: uuid.UUID | None = None,
) -> list[s.OrdenOut]:
    consulta = select(OrdenExamen).where(OrdenExamen.empresa_id == empresa_id)
    if estado:
        consulta = consulta.where(OrdenExamen.estado == estado)
    if momento:
        consulta = consulta.where(OrdenExamen.momento == momento)
    if colaborador_id:
        consulta = consulta.where(OrdenExamen.colaborador_id == colaborador_id)
    ordenes = list(await session.scalars(consulta.order_by(OrdenExamen.fecha_orden.desc())))
    return await _ordenes_out(session, ordenes, hoy)


async def crear_orden(session: AsyncSession, datos: s.OrdenIn, hoy: date) -> s.OrdenOut:
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if datos.fecha_programada and datos.fecha_programada < datos.fecha_orden:
        raise ReglaNegocio("La fecha programada no puede ser anterior a la orden")
    orden = OrdenExamen(**datos.model_dump(), empresa_id=colaborador.empresa_id, estado=EstadoOrden.ORDENADA)
    if datos.momento == MomentoExamen.EGRESO and colaborador.fecha_retiro_empresa:
        orden.fecha_limite = await _limite_egreso(session, colaborador.fecha_retiro_empresa)
    session.add(orden)
    await session.commit()
    return (await _ordenes_out(session, [orden], hoy))[0]


async def _limite_egreso(session: AsyncSession, fecha_retiro: date) -> date:
    dias = int(await numero(session, C.EXAMEN_EGRESO_DIAS_HABILES, fecha_retiro))
    return reglas.limite_examen_egreso(
        fecha_retiro, dias, await festivos(session, fecha_retiro, fecha_retiro + timedelta(days=60))
    )


async def ordenar_egreso(session: AsyncSession, contrato: Contrato, fecha_retiro: date) -> OrdenExamen:
    """Al terminar el contrato se ordena el examen de egreso; el trabajador tiene N días hábiles
    para practicárselo. Sin `commit`: lo hace el caso de uso que termina el contrato."""
    orden = OrdenExamen(
        empresa_id=contrato.empresa_id,
        colaborador_id=contrato.colaborador_id,
        momento=MomentoExamen.EGRESO,
        examenes=["Examen médico ocupacional de egreso"],
        fecha_orden=fecha_retiro,
        fecha_limite=await _limite_egreso(session, fecha_retiro),
        estado=EstadoOrden.ORDENADA,
        observacion="Ordenada automáticamente al terminar el contrato",
    )
    session.add(orden)
    return orden


async def registrar_resultado(
    session: AsyncSession, orden_id: uuid.UUID, datos: s.ResultadoIn, hoy: date
) -> s.OrdenOut:
    orden = await crud.obtener(session, OrdenExamen, orden_id, "Orden de examen")
    if orden.estado != EstadoOrden.ORDENADA:
        raise ReglaNegocio("La orden no está pendiente")
    if datos.fecha_realizacion < orden.fecha_orden or datos.fecha_realizacion > hoy:
        raise ReglaNegocio("La fecha de realización debe estar entre la orden y hoy")
    if datos.proximo_examen and datos.proximo_examen <= datos.fecha_realizacion:
        raise ReglaNegocio("El próximo examen debe ser posterior al realizado")
    if datos.concepto == ConceptoAptitud.APTO_CON_RESTRICCIONES and datos.restriccion is None:
        raise ReglaNegocio("Registre la restricción indicada en el concepto", codigo="falta_restriccion")
    resultado = ResultadoExamen(
        orden_id=orden.id,
        fecha_realizacion=datos.fecha_realizacion,
        concepto=datos.concepto,
        recomendaciones=datos.recomendaciones or None,
        proximo_examen=datos.proximo_examen,
    )
    session.add(resultado)
    await session.flush()
    if datos.restriccion is not None:
        session.add(
            RestriccionMedica(
                colaborador_id=orden.colaborador_id,
                origen=OrigenRestriccion.EXAMEN,
                resultado_id=resultado.id,
                descripcion=datos.restriccion.descripcion,
                desde=datos.fecha_realizacion,
                hasta=datos.restriccion.hasta,
            )
        )
    orden.estado = EstadoOrden.REALIZADA
    await session.commit()
    return (await _ordenes_out(session, [orden], hoy))[0]


async def anular_orden(
    session: AsyncSession, orden_id: uuid.UUID, datos: s.AnularIn, hoy: date
) -> s.OrdenOut:
    orden = await crud.obtener(session, OrdenExamen, orden_id, "Orden de examen")
    if orden.estado != EstadoOrden.ORDENADA:
        raise ReglaNegocio("Solo se anula una orden pendiente")
    orden.estado = EstadoOrden.ANULADA
    orden.observacion = datos.observacion
    await session.commit()
    return (await _ordenes_out(session, [orden], hoy))[0]


def _registrar_acceso(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, recurso: str, finalidad: str
):
    session.add(
        AccesoSensible(
            usuario_id=principal.usuario_id,
            colaborador_id=colaborador_id,
            recurso=recurso,
            finalidad=finalidad,
            ip=session.info.get("ip"),
        )
    )


async def leer_recomendaciones(
    session: AsyncSession, principal: Principal, orden_id: uuid.UUID, finalidad: str
) -> s.RecomendacionesOut:
    orden = await crud.obtener(session, OrdenExamen, orden_id, "Orden de examen")
    resultado = await session.scalar(select(ResultadoExamen).where(ResultadoExamen.orden_id == orden.id))
    _registrar_acceso(session, principal, orden.colaborador_id, "sst.resultado_examen", finalidad)
    await session.commit()
    return s.RecomendacionesOut(
        orden_id=orden.id, recomendaciones=resultado.recomendaciones if resultado else None
    )


# ======================= restricciones =======================


async def listar_restricciones(
    session: AsyncSession, empresa_id: uuid.UUID, hoy: date, solo_vigentes: bool = True
) -> list[s.RestriccionOut]:
    consulta = (
        select(RestriccionMedica)
        .join(Colaborador, Colaborador.id == RestriccionMedica.colaborador_id)
        .where(Colaborador.empresa_id == empresa_id)
    )
    if solo_vigentes:
        consulta = consulta.where(or_(RestriccionMedica.hasta.is_(None), RestriccionMedica.hasta >= hoy))
    filas = list(await session.scalars(consulta.order_by(RestriccionMedica.desde.desc())))
    nombres_col = await nombres(session, {r.colaborador_id for r in filas})
    cargos = dict(
        (
            await session.execute(
                select(Cargo.id, Cargo.nombre).where(
                    Cargo.id.in_({r.reubicacion_cargo_id for r in filas if r.reubicacion_cargo_id})
                )
            )
        ).all()
    )
    salida = []
    for r in filas:
        out = s.RestriccionOut.model_validate(r)
        out.colaborador_nombre = nombres_col.get(r.colaborador_id, "")
        out.reubicacion_cargo_nombre = cargos.get(r.reubicacion_cargo_id)
        out.vigente = r.hasta is None or r.hasta >= hoy
        salida.append(out)
    return salida


async def crear_restriccion(session: AsyncSession, datos: s.RestriccionIn, hoy: date) -> s.RestriccionOut:
    await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if datos.hasta and datos.hasta < datos.desde:
        raise ReglaNegocio("La fecha final no puede ser anterior a la inicial")
    restriccion = RestriccionMedica(**datos.model_dump())
    session.add(restriccion)
    await session.commit()
    out = s.RestriccionOut.model_validate(restriccion)
    out.vigente = restriccion.hasta is None or restriccion.hasta >= hoy
    return out


async def leer_restriccion(
    session: AsyncSession, principal: Principal, restriccion_id: uuid.UUID, finalidad: str
) -> s.RestriccionDetalle:
    r = await crud.obtener(session, RestriccionMedica, restriccion_id, "Restricción")
    _registrar_acceso(session, principal, r.colaborador_id, "sst.restriccion_medica", finalidad)
    await session.commit()
    return s.RestriccionDetalle(id=r.id, descripcion=r.descripcion, seguimiento=r.seguimiento)


async def seguimiento_restriccion(
    session: AsyncSession, restriccion_id: uuid.UUID, datos: s.SeguimientoIn
) -> None:
    r = await crud.obtener(session, RestriccionMedica, restriccion_id, "Restricción")
    if datos.hasta and datos.hasta < r.desde:
        raise ReglaNegocio("La fecha final no puede ser anterior a la inicial")
    previo = f"{r.seguimiento}\n" if r.seguimiento else ""
    r.seguimiento = f"{previo}{datos.seguimiento}"
    if datos.hasta:
        r.hasta = datos.hasta
    await session.commit()


# ======================= alertas =======================


async def alertas(session: AsyncSession, empresa_id: uuid.UUID, hoy: date, dias: int = 30) -> s.AlertasSst:
    vencidas = list(
        await session.scalars(
            select(OrdenExamen).where(
                OrdenExamen.empresa_id == empresa_id,
                OrdenExamen.estado == EstadoOrden.ORDENADA,
                OrdenExamen.fecha_limite < hoy,
            )
        )
    )
    # Último resultado de cada colaborador activo y su próximo examen periódico.
    filas = (
        await session.execute(
            select(OrdenExamen.colaborador_id, func.max(ResultadoExamen.proximo_examen))
            .join(ResultadoExamen, ResultadoExamen.orden_id == OrdenExamen.id)
            .join(Colaborador, Colaborador.id == OrdenExamen.colaborador_id)
            .where(OrdenExamen.empresa_id == empresa_id, Colaborador.estado == EstadoColaborador.ACTIVO)
            .group_by(OrdenExamen.colaborador_id)
        )
    ).all()
    pendientes = set(
        await session.scalars(
            select(OrdenExamen.colaborador_id).where(
                OrdenExamen.empresa_id == empresa_id,
                OrdenExamen.estado == EstadoOrden.ORDENADA,
                OrdenExamen.momento == MomentoExamen.PERIODICO,
            )
        )
    )
    proximos = [(c, f) for c, f in filas if f and f <= hoy + timedelta(days=dias) and c not in pendientes]
    nombres_col = await nombres(session, {c for c, _ in proximos})
    restricciones = await session.scalar(
        select(func.count())
        .select_from(RestriccionMedica)
        .join(Colaborador, Colaborador.id == RestriccionMedica.colaborador_id)
        .where(
            Colaborador.empresa_id == empresa_id,
            or_(RestriccionMedica.hasta.is_(None), RestriccionMedica.hasta >= hoy),
        )
    )
    bateria = await session.scalar(
        select(func.max(PsicosocialAplicacion.proxima_aplicacion)).where(
            PsicosocialAplicacion.empresa_id == empresa_id
        )
    )
    return s.AlertasSst(
        ordenes_vencidas=await _ordenes_out(session, vencidas, hoy),
        periodicos_proximos=sorted(
            (
                s.PeriodicoProximo(
                    colaborador_id=c,
                    colaborador_nombre=nombres_col.get(c, ""),
                    proximo_examen=f,
                    dias=(f - hoy).days,
                )
                for c, f in proximos
            ),
            key=lambda x: x.proximo_examen,
        ),
        restricciones_vigentes=restricciones or 0,
        proxima_bateria=bateria,
    )


# ======================= dotación y EPP =======================


async def listar_elementos(session: AsyncSession, empresa_id: uuid.UUID) -> list[Elemento]:
    return await crud.listar(
        session,
        Elemento,
        Elemento.empresa_id == empresa_id,
        Elemento.deleted_at.is_(None),
        orden=Elemento.nombre,
    )


async def crear_elemento(session: AsyncSession, datos: s.ElementoIn) -> Elemento:
    return await crud.guardar(session, Elemento(**datos.model_dump()), "Elemento duplicado")


async def listar_matriz(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.MatrizOut]:
    filas = await session.execute(
        select(ElementoCargo, Cargo.nombre, Elemento)
        .join(Cargo, Cargo.id == ElementoCargo.cargo_id)
        .join(Elemento, Elemento.id == ElementoCargo.elemento_id)
        .where(Elemento.empresa_id == empresa_id, Elemento.deleted_at.is_(None))
        .order_by(Cargo.nombre, Elemento.nombre)
    )
    return [
        s.MatrizOut(
            id=m.id,
            cargo_id=m.cargo_id,
            cargo_nombre=cargo,
            elemento_id=e.id,
            elemento_nombre=e.nombre,
            tipo=e.tipo,
            cantidad=m.cantidad,
        )
        for m, cargo, e in filas
    ]


async def agregar_matriz(session: AsyncSession, datos: s.MatrizIn) -> None:
    elemento = await crud.obtener(session, Elemento, datos.elemento_id, "Elemento")
    cargo = await crud.obtener(session, Cargo, datos.cargo_id, "Cargo")
    if cargo.empresa_id != elemento.empresa_id:
        raise ReglaNegocio("El cargo y el elemento son de empresas distintas")
    await crud.guardar(session, ElementoCargo(**datos.model_dump()), "El cargo ya tiene ese elemento")


async def quitar_matriz(session: AsyncSession, matriz_id: uuid.UUID) -> None:
    fila = await crud.obtener(session, ElementoCargo, matriz_id, "Fila de la matriz")
    await session.delete(fila)  # la matriz es configuración, no un registro histórico de SST
    await session.commit()


async def _params_dotacion(session: AsyncSession, fecha: date) -> reglas.ParamsDotacion:
    valor = await smlmv(session, fecha.year)
    if valor is None:
        raise ReglaNegocio(f"No está registrado el SMLMV de {fecha.year}", codigo="smlmv_no_registrado")
    return reglas.ParamsDotacion(
        smlmv=valor,
        tope_smlmv=await numero(session, C.DOTACION_TOPE_SMLMV, fecha),
        antiguedad_min_meses=int(await numero(session, C.DOTACION_ANTIGUEDAD_MIN_MESES, fecha)),
    )


async def _fechas(session: AsyncSession, anio: int) -> list[date]:
    texto = (await valor_vigente_o_error(session, C.DOTACION_FECHAS_ENTREGA, date(anio, 1, 1))).valor_texto
    return reglas.fechas_entrega(anio, texto)


async def periodo_dotacion(
    session: AsyncSession, empresa_id: uuid.UUID, anio: int, numero_entrega: int
) -> s.PeriodoDotacion:
    fechas = await _fechas(session, anio)
    if not 1 <= numero_entrega <= len(fechas):
        raise ReglaNegocio(f"El año tiene {len(fechas)} entregas de dotación")
    limite = fechas[numero_entrega - 1]
    params = await _params_dotacion(session, limite)

    # Contratos vigentes en la fecha límite de la entrega.
    filas = (
        await session.execute(
            select(Contrato, Colaborador, Cargo.nombre)
            .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
            .join(Cargo, Cargo.id == Contrato.cargo_id)
            .outerjoin(Terminacion, Terminacion.contrato_id == Contrato.id)
            .where(
                Contrato.empresa_id == empresa_id,
                Contrato.estado != EstadoContrato.ANULADO,
                Contrato.fecha_inicio <= limite,
                or_(Terminacion.id.is_(None), Terminacion.fecha >= limite),
            )
            .order_by(Colaborador.apellidos, Colaborador.nombres)
        )
    ).all()
    matriz: dict[uuid.UUID, list[s.ElementoRequerido]] = {}
    for m, e in await session.execute(
        select(ElementoCargo, Elemento)
        .join(Elemento, Elemento.id == ElementoCargo.elemento_id)
        .where(
            Elemento.empresa_id == empresa_id,
            Elemento.tipo == TipoElemento.DOTACION,
            Elemento.deleted_at.is_(None),
        )
    ):
        matriz.setdefault(m.cargo_id, []).append(
            s.ElementoRequerido(
                elemento_id=e.id, nombre=e.nombre, cantidad=m.cantidad, requiere_talla=e.requiere_talla
            )
        )
    entregas = dict(
        (
            await session.execute(
                select(EntregaElemento.colaborador_id, func.max(EntregaElemento.fecha))
                .where(
                    EntregaElemento.motivo == MotivoEntrega.DOTACION_LEY,
                    EntregaElemento.dotacion_anio == anio,
                    EntregaElemento.dotacion_numero == numero_entrega,
                )
                .group_by(EntregaElemento.colaborador_id)
            )
        ).all()
    )
    salida = []
    vistos = set()
    for contrato, colaborador, cargo in filas:
        if colaborador.id in vistos:
            continue
        vistos.add(colaborador.id)
        ingreso = colaborador.fecha_ingreso_empresa or contrato.fecha_inicio
        e = reglas.elegible_dotacion(contrato.salario, ingreso, limite, params)
        salida.append(
            s.FilaDotacion(
                colaborador_id=colaborador.id,
                colaborador_nombre=f"{colaborador.nombres} {colaborador.apellidos}",
                cargo_nombre=cargo,
                ingreso=ingreso,
                elegible=e.elegible,
                motivo=e.motivo,
                elementos=matriz.get(contrato.cargo_id, []),
                entregado=colaborador.id in entregas,
                fecha_entrega=entregas.get(colaborador.id),
            )
        )
    return s.PeriodoDotacion(
        anio=anio,
        numero=numero_entrega,
        fecha_limite=limite,
        fechas=fechas,
        tope_salarial=params.smlmv * params.tope_smlmv,
        norma="CST art. 230: hasta 2 SMLMV y más de 3 meses de servicio; no se compensa en dinero",
        filas=salida,
        elegibles=sum(f.elegible for f in salida),
        entregados=sum(f.elegible and f.entregado for f in salida),
    )


async def registrar_entrega(session: AsyncSession, datos: s.EntregaIn, hoy: date) -> s.EntregaOut:
    elemento = await crud.obtener(session, Elemento, datos.elemento_id, "Elemento")
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if colaborador.empresa_id != elemento.empresa_id:
        raise ReglaNegocio("El elemento es de otra empresa")
    if datos.fecha > hoy:
        raise ReglaNegocio("No se registra una entrega futura")
    if elemento.requiere_talla and not datos.talla:
        raise ReglaNegocio(f"Indique la talla de {elemento.nombre}")
    if datos.motivo == MotivoEntrega.DOTACION_LEY:
        if elemento.tipo != TipoElemento.DOTACION:
            raise ReglaNegocio("Un elemento de protección personal no es dotación de ley")
        if datos.dotacion_anio is None or datos.dotacion_numero is None:
            raise ReglaNegocio("Indique a qué entrega de dotación corresponde")
        periodo = await periodo_dotacion(
            session, colaborador.empresa_id, datos.dotacion_anio, datos.dotacion_numero
        )
        fila = next((f for f in periodo.filas if f.colaborador_id == colaborador.id), None)
        if fila is None or not fila.elegible:
            raise ReglaNegocio(
                f"No tiene derecho a esta entrega de dotación: {fila.motivo if fila else 'sin contrato vigente'}",
                codigo="no_elegible_dotacion",
            )
    else:
        datos.dotacion_anio = datos.dotacion_numero = None
    entrega = EntregaElemento(
        **datos.model_dump(),
        proxima_reposicion=datos.fecha + timedelta(days=elemento.vida_util_dias)
        if elemento.vida_util_dias
        else None,
    )
    session.add(entrega)
    await session.commit()
    out = s.EntregaOut.model_validate(entrega)
    out.colaborador_nombre = f"{colaborador.nombres} {colaborador.apellidos}"
    out.elemento_nombre = elemento.nombre
    return out


async def listar_entregas(
    session: AsyncSession, empresa_id: uuid.UUID, colaborador_id: uuid.UUID | None = None
) -> list[s.EntregaOut]:
    consulta = (
        select(EntregaElemento, Elemento.nombre)
        .join(Elemento, Elemento.id == EntregaElemento.elemento_id)
        .where(Elemento.empresa_id == empresa_id)
    )
    if colaborador_id:
        consulta = consulta.where(EntregaElemento.colaborador_id == colaborador_id)
    filas = (await session.execute(consulta.order_by(EntregaElemento.fecha.desc()).limit(500))).all()
    nombres_col = await nombres(session, {e.colaborador_id for e, _ in filas})
    salida = []
    for e, nombre in filas:
        out = s.EntregaOut.model_validate(e)
        out.colaborador_nombre = nombres_col.get(e.colaborador_id, "")
        out.elemento_nombre = nombre
        salida.append(out)
    return salida


# ======================= batería psicosocial =======================


async def _psico_out(session: AsyncSession, a: PsicosocialAplicacion) -> s.PsicosocialOut:
    out = s.PsicosocialOut.model_validate(a)
    filas = await session.execute(
        select(PsicosocialResultado, Area.nombre)
        .outerjoin(Area, Area.id == PsicosocialResultado.area_id)
        .where(PsicosocialResultado.aplicacion_id == a.id)
        .order_by(PsicosocialResultado.dominio)
    )
    out.resultados = []
    for r, area in filas:
        o = s.PsicoResultadoOut.model_validate(r)
        o.area_nombre = area
        out.resultados.append(o)
    out.actividades = [
        s.ActividadOut.model_validate(x)
        for x in await crud.listar(
            session,
            ActividadIntervencion,
            ActividadIntervencion.aplicacion_id == a.id,
            orden=ActividadIntervencion.fecha,
        )
    ]
    return out


async def listar_psicosocial(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.PsicosocialOut]:
    aplicaciones = await crud.listar(
        session,
        PsicosocialAplicacion,
        PsicosocialAplicacion.empresa_id == empresa_id,
        orden=PsicosocialAplicacion.fecha_aplicacion.desc(),
    )
    return [await _psico_out(session, a) for a in aplicaciones]


async def crear_psicosocial(session: AsyncSession, datos: s.PsicosocialIn) -> s.PsicosocialOut:
    if datos.evaluados > datos.poblacion_objetivo:
        raise ReglaNegocio("Los evaluados no pueden superar la población objetivo")
    if datos.fecha_aplicacion.year != datos.anio:
        raise ReglaNegocio("La fecha de aplicación no corresponde al año indicado")
    fecha = datos.fecha_aplicacion
    meses_alto = int(await numero(session, C.PSICOSOCIAL_MESES_RIESGO_ALTO, fecha))
    meses_otro = int(await numero(session, C.PSICOSOCIAL_MESES_RIESGO_MEDIO_BAJO, fecha))
    aplicacion = PsicosocialAplicacion(
        **datos.model_dump(),
        cobertura_pct=reglas.cobertura(datos.evaluados, datos.poblacion_objetivo),
        proxima_aplicacion=reglas.proxima_bateria(fecha, datos.nivel_riesgo_general, meses_alto, meses_otro),
    )
    session.add(aplicacion)
    await session.commit()
    return await _psico_out(session, aplicacion)


async def agregar_resultado_psico(
    session: AsyncSession, aplicacion_id: uuid.UUID, datos: s.PsicoResultadoIn
) -> s.PsicosocialOut:
    aplicacion = await crud.obtener(session, PsicosocialAplicacion, aplicacion_id, "Aplicación")
    if datos.area_id is not None and datos.n < UMBRAL_REPORTE_PSICOSOCIAL:
        raise ReglaNegocio(
            f"Un resultado por área necesita al menos {UMBRAL_REPORTE_PSICOSOCIAL} evaluados: con menos se podría identificar a las personas",
            codigo="grupo_insuficiente",
        )
    if datos.n > aplicacion.evaluados:
        raise ReglaNegocio("El grupo no puede superar el total de evaluados")
    session.add(PsicosocialResultado(aplicacion_id=aplicacion.id, **datos.model_dump()))
    await session.commit()
    return await _psico_out(session, aplicacion)


async def agregar_actividad(
    session: AsyncSession, aplicacion_id: uuid.UUID, datos: s.ActividadIn
) -> s.PsicosocialOut:
    aplicacion = await crud.obtener(session, PsicosocialAplicacion, aplicacion_id, "Aplicación")
    session.add(ActividadIntervencion(aplicacion_id=aplicacion.id, **datos.model_dump()))
    await session.commit()
    return await _psico_out(session, aplicacion)


async def actualizar_actividad(
    session: AsyncSession, actividad_id: uuid.UUID, datos: s.ActividadActualizar
) -> None:
    actividad = await crud.obtener(session, ActividadIntervencion, actividad_id, "Actividad")
    if datos.estado.value == "cumplida" and not (datos.evidencia or actividad.evidencia):
        raise ReglaNegocio("Una actividad cumplida requiere evidencia")
    actividad.estado = datos.estado
    if datos.evidencia:
        actividad.evidencia = datos.evidencia
    await session.commit()
