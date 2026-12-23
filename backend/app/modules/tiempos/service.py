import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Principal
from app.modules.parametros.models import Festivo
from app.modules.personal.alcance import con_filtro
from app.modules.personal.models import Colaborador, EntidadSS, TipoEntidadSS
from app.modules.personal.service import obtener_visible
from app.modules.tiempos import comun
from app.modules.tiempos import schemas as s
from app.modules.tiempos.models import (
    CategoriaNovedad,
    EstadoCobro,
    EstadoSolicitud,
    Incapacidad,
    RegistroHoras,
    SolicitudNovedad,
    TipoNovedad,
    Unidad,
)
from app.reglas_legales import incapacidades as reglas_inc
from app.reglas_legales import jornada as reglas_jornada
from app.reglas_legales import vacaciones as reglas_vac
from app.reglas_legales.codigos import CodigoParametro as C
from app.reglas_legales.festivos import dias_habiles, siguiente_dia_habil
from app.shared import crud
from app.shared.types import ahora_utc

DOS_DECIMALES = Decimal("0.01")
_ACTIVAS = (EstadoSolicitud.PENDIENTE, EstadoSolicitud.APROBADA)
_NO_COMPUTABLES = (CategoriaNovedad.LICENCIA_NO_REMUNERADA, CategoriaNovedad.SUSPENSION)

# ======================= novedades =======================


async def listar_tipos(session: AsyncSession) -> list[TipoNovedad]:
    return await crud.listar(session, TipoNovedad, TipoNovedad.activo.is_(True), orden=TipoNovedad.nombre)


async def _autorizar_registro(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> Colaborador:
    """El colaborador solicita lo propio; un líder o TH puede registrar por alguien dentro de su alcance."""
    if principal.colaborador_id == colaborador_id and principal.tiene("novedades:solicitar"):
        return await obtener_visible(session, principal, colaborador_id, "novedades:solicitar")
    return await obtener_visible(session, principal, colaborador_id, "novedades:aprobar")


async def _cantidad(
    session: AsyncSession, tipo: TipoNovedad, datos: s.SolicitudIn, sabado: bool
) -> tuple[Decimal, date | None]:
    if tipo.unidad == Unidad.HORAS:
        if datos.horas is None or datos.fecha_inicio != datos.fecha_fin:
            raise ReglaNegocio("Los permisos por horas se registran en un solo día e indicando las horas")
        return datos.horas.quantize(DOS_DECIMALES), None
    festivos = await comun.festivos(session, datos.fecha_inicio, datos.fecha_fin + timedelta(days=30))
    if tipo.unidad == Unidad.DIAS_HABILES:
        cantidad = Decimal(dias_habiles(datos.fecha_inicio, datos.fecha_fin, festivos, sabado))
        if cantidad == 0:
            raise ReglaNegocio("El rango no contiene días hábiles")
    else:
        cantidad = Decimal((datos.fecha_fin - datos.fecha_inicio).days + 1)
    return cantidad.quantize(DOS_DECIMALES), siguiente_dia_habil(datos.fecha_fin, festivos, sabado)


async def _tope(session: AsyncSession, tipo: TipoNovedad, fecha: date) -> Decimal | None:
    if not tipo.parametro_dias_max:
        return None
    parametro = await comun.valor_vigente_o_error(session, tipo.parametro_dias_max, fecha)
    return parametro.valor * 7 if parametro.unidad == "semanas" else parametro.valor


async def _validar_solapamiento(
    session: AsyncSession, colaborador_id: uuid.UUID, desde: date, hasta: date, excluir=None
):
    otras = await session.scalars(
        select(SolicitudNovedad).where(
            SolicitudNovedad.colaborador_id == colaborador_id,
            SolicitudNovedad.estado.in_(_ACTIVAS),
            SolicitudNovedad.fecha_inicio <= hasta,
            SolicitudNovedad.fecha_fin >= desde,
        )
    )
    for otra in otras:
        if otra.id != excluir and otra.tipo.unidad != Unidad.HORAS:
            raise Conflicto(f"Se cruza con {otra.tipo.nombre} del {otra.fecha_inicio} al {otra.fecha_fin}")
    incapacidad = await session.scalar(
        select(Incapacidad).where(
            Incapacidad.colaborador_id == colaborador_id,
            Incapacidad.anulada.is_(False),
            Incapacidad.fecha_inicio <= hasta,
            Incapacidad.fecha_fin >= desde,
        )
    )
    if incapacidad:
        raise Conflicto(
            f"Se cruza con una incapacidad del {incapacidad.fecha_inicio} al {incapacidad.fecha_fin}"
        )


async def solicitar(session: AsyncSession, principal: Principal, datos: s.SolicitudIn) -> s.SolicitudOut:
    colaborador = await _autorizar_registro(session, principal, datos.colaborador_id)
    tipo = await crud.obtener(session, TipoNovedad, datos.tipo_novedad_id, "Tipo de novedad")
    contrato = await comun.contrato_que_cubre(session, colaborador.id, datos.fecha_inicio, datos.fecha_fin)
    cantidad, reintegro = await _cantidad(session, tipo, datos, contrato.sabado_laboral)

    tope = await _tope(session, tipo, datos.fecha_inicio)
    if tope is not None and cantidad > tope:
        raise ReglaNegocio(
            f"{tipo.nombre}: máximo {tope.normalize():f} {tipo.unidad.value.replace('_', ' ')} ({tipo.norma})"
        )
    if tipo.unidad != Unidad.HORAS:
        await _validar_solapamiento(session, colaborador.id, datos.fecha_inicio, datos.fecha_fin)

    advertencias: list[str] = []
    if tipo.categoria == CategoriaNovedad.VACACIONES:
        saldo = await saldo_vacaciones(
            session, principal, colaborador.id, datos.fecha_inicio, verificar=False
        )
        minimo = int(await comun.numero(session, C.VACACIONES_MIN_DIAS_CONTINUOS, datos.fecha_inicio))
        try:
            advertencias = reglas_vac.validar_vacaciones(cantidad, saldo.saldo_disponible, minimo)
        except ValueError as exc:
            raise ReglaNegocio(str(exc), codigo="saldo_insuficiente") from exc

    solicitud = SolicitudNovedad(
        colaborador_id=colaborador.id,
        tipo_novedad_id=tipo.id,
        tipo=tipo,
        fecha_inicio=datos.fecha_inicio,
        fecha_fin=datos.fecha_fin,
        horas=datos.horas,
        cantidad=cantidad,
        fecha_reintegro=reintegro,
        motivo=datos.motivo,
        estado=EstadoSolicitud.PENDIENTE,
        solicitada_por=principal.usuario_id,
    )
    session.add(solicitud)
    await session.commit()
    salida = s.SolicitudOut.model_validate(solicitud)
    salida.colaborador_nombre = f"{colaborador.nombres} {colaborador.apellidos}"
    salida.advertencias = advertencias
    return salida


async def _solicitud(session: AsyncSession, solicitud_id: uuid.UUID) -> SolicitudNovedad:
    return await crud.obtener(session, SolicitudNovedad, solicitud_id, "Solicitud")


async def decidir(
    session: AsyncSession, principal: Principal, solicitud_id: uuid.UUID, datos: s.DecisionIn
) -> SolicitudNovedad:
    solicitud = await _solicitud(session, solicitud_id)
    await obtener_visible(session, principal, solicitud.colaborador_id, "novedades:aprobar")
    if solicitud.colaborador_id == principal.colaborador_id:
        raise Prohibido("Nadie aprueba sus propias novedades", codigo="autoaprobacion")
    if solicitud.estado != EstadoSolicitud.PENDIENTE:
        raise ReglaNegocio(f"La solicitud ya está {solicitud.estado.value}")
    if datos.aprobar and solicitud.tipo.unidad != Unidad.HORAS:
        await _validar_solapamiento(
            session,
            solicitud.colaborador_id,
            solicitud.fecha_inicio,
            solicitud.fecha_fin,
            excluir=solicitud.id,
        )
    solicitud.estado = EstadoSolicitud.APROBADA if datos.aprobar else EstadoSolicitud.RECHAZADA
    solicitud.decidida_por = principal.usuario_id
    solicitud.decidida_at = ahora_utc()
    solicitud.comentario_decision = datos.comentario
    await session.commit()
    return solicitud


async def anular(session: AsyncSession, principal: Principal, solicitud_id: uuid.UUID) -> SolicitudNovedad:
    solicitud = await _solicitud(session, solicitud_id)
    propia = solicitud.colaborador_id == principal.colaborador_id
    if propia and solicitud.estado == EstadoSolicitud.PENDIENTE:
        pass  # el titular puede retirar su solicitud mientras no se decida
    else:
        await obtener_visible(session, principal, solicitud.colaborador_id, "novedades:aprobar")
        if propia:
            raise Prohibido("Una novedad propia ya decidida la anula su líder o Talento Humano")
    if solicitud.estado not in _ACTIVAS:
        raise ReglaNegocio(f"La solicitud ya está {solicitud.estado.value}")
    solicitud.estado = EstadoSolicitud.ANULADA
    await session.commit()
    return solicitud


async def listar(
    session: AsyncSession,
    principal: Principal,
    *,
    colaborador_id: uuid.UUID | None,
    estado: EstadoSolicitud | None,
    por_aprobar: bool,
    desde: date | None,
    hasta: date | None,
) -> list[s.SolicitudOut]:
    permiso = "novedades:aprobar" if por_aprobar else "novedades:leer"
    consulta = con_filtro(
        select(SolicitudNovedad).join(Colaborador, Colaborador.id == SolicitudNovedad.colaborador_id),
        principal,
        permiso,
    )
    if por_aprobar:
        consulta = consulta.where(SolicitudNovedad.estado == EstadoSolicitud.PENDIENTE)
        if principal.colaborador_id:
            consulta = consulta.where(SolicitudNovedad.colaborador_id != principal.colaborador_id)
    if colaborador_id:
        consulta = consulta.where(SolicitudNovedad.colaborador_id == colaborador_id)
    if estado:
        consulta = consulta.where(SolicitudNovedad.estado == estado)
    if desde:
        consulta = consulta.where(SolicitudNovedad.fecha_fin >= desde)
    if hasta:
        consulta = consulta.where(SolicitudNovedad.fecha_inicio <= hasta)
    filas = list(await session.scalars(consulta.order_by(SolicitudNovedad.fecha_inicio.desc()).limit(500)))
    mapa = await comun.nombres(session, {f.colaborador_id for f in filas})
    salida = []
    for f in filas:
        o = s.SolicitudOut.model_validate(f)
        o.colaborador_nombre = mapa.get(f.colaborador_id)
        salida.append(o)
    return salida


# ======================= vacaciones =======================


async def saldo_vacaciones(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID,
    corte: date,
    verificar: bool = True,
) -> s.SaldoVacacionesOut:
    colaborador = (
        await obtener_visible(session, principal, colaborador_id, "novedades:leer")
        if verificar
        else await crud.obtener(session, Colaborador, colaborador_id, "Colaborador")
    )
    ingreso = colaborador.fecha_ingreso_empresa
    if ingreso is None:
        raise NoEncontrado("El colaborador no tiene fecha de ingreso (sin contrato)")

    novedades = list(
        await session.scalars(
            select(SolicitudNovedad).where(
                SolicitudNovedad.colaborador_id == colaborador_id,
                SolicitudNovedad.estado.in_(_ACTIVAS),
                SolicitudNovedad.fecha_fin >= ingreso,
            )
        )
    )
    no_computables = 0
    disfrutados = pendientes = Decimal(0)
    for n in novedades:
        if n.tipo.categoria == CategoriaNovedad.VACACIONES:
            if n.estado == EstadoSolicitud.APROBADA:
                disfrutados += n.cantidad
            else:
                pendientes += n.cantidad
        elif n.tipo.categoria in _NO_COMPUTABLES and n.estado == EstadoSolicitud.APROBADA:
            tramo = comun.interseccion(n.fecha_inicio, n.fecha_fin, ingreso, corte)
            if tramo:
                no_computables += (tramo[1] - tramo[0]).days + 1

    r = reglas_vac.saldo_vacaciones(
        ingreso,
        corte,
        await comun.numero(session, C.VACACIONES_DIAS_HABILES_ANIO, corte),
        int(await comun.numero(session, C.DIAS_ANIO_COMERCIAL, corte)),
        no_computables,
        disfrutados,
    )
    return s.SaldoVacacionesOut(
        colaborador_id=colaborador_id,
        fecha_ingreso=ingreso,
        corte=corte,
        dias_servicio=r.dias_servicio,
        dias_no_computables=r.dias_no_computables,
        causados=r.causados,
        disfrutados=r.disfrutados,
        pendientes=pendientes,
        saldo=r.saldo,
        saldo_disponible=r.saldo - pendientes,
    )


# ======================= incapacidades =======================


async def _incapacidad_out(
    session: AsyncSession, principal: Principal, inc: Incapacidad, nombre: str | None
) -> s.IncapacidadOut:
    params = await comun.params_incapacidad(session, inc.fecha_inicio)
    tramos = reglas_inc.distribuir(inc.origen, inc.fecha_inicio, inc.dias, inc.dias_previos, params)
    salario = smlmv = None
    try:
        contrato = await comun.contrato_que_cubre(
            session, inc.colaborador_id, inc.fecha_inicio, inc.fecha_inicio
        )
        salario = contrato.salario
        smlmv = await comun.smlmv(session, inc.fecha_inicio.year)
    except ReglaNegocio:
        pass
    salida_tramos = []
    for t in tramos:
        diario = (
            reglas_inc.valor_diario(salario, t.porcentaje, smlmv, inc.origen)
            if salario is not None and smlmv
            else None
        )
        salida_tramos.append(
            s.TramoOut(
                pagador=t.pagador,
                dia_desde=t.dia_desde,
                dia_hasta=t.dia_hasta,
                dias=t.dias,
                fecha_desde=t.fecha_desde,
                fecha_hasta=t.fecha_hasta,
                porcentaje=t.porcentaje,
                valor_diario=diario,
                valor_estimado=diario * t.dias if diario is not None else None,
            )
        )
    return s.IncapacidadOut(
        id=inc.id,
        colaborador_id=inc.colaborador_id,
        colaborador_nombre=nombre,
        origen=inc.origen,
        tipo=inc.tipo,
        prorroga_de_id=inc.prorroga_de_id,
        fecha_inicio=inc.fecha_inicio,
        fecha_fin=inc.fecha_fin,
        dias=inc.dias,
        dias_previos=inc.dias_previos,
        diagnostico_cie10=inc.diagnostico_cie10 if principal.tiene("datos_sensibles:leer") else None,
        entidad_id=inc.entidad_id,
        numero_radicado=inc.numero_radicado,
        estado_cobro=inc.estado_cobro,
        valor_reconocido=inc.valor_reconocido,
        anulada=inc.anulada,
        tramos=salida_tramos,
    )


async def registrar_incapacidad(
    session: AsyncSession, principal: Principal, datos: s.IncapacidadIn
) -> s.IncapacidadOut:
    colaborador = await obtener_visible(session, principal, datos.colaborador_id, "incapacidades:gestionar")
    await comun.contrato_que_cubre(session, colaborador.id, datos.fecha_inicio, datos.fecha_inicio)

    if datos.entidad_id:
        entidad = await crud.obtener(session, EntidadSS, datos.entidad_id, "Entidad")
        esperado = TipoEntidadSS.ARL if datos.origen == reglas_inc.Origen.LABORAL else TipoEntidadSS.EPS
        if entidad.tipo != esperado:
            raise ReglaNegocio(
                f"Una incapacidad de origen {datos.origen.value} se tramita ante una {esperado.value}"
            )

    solapada = await session.scalar(
        select(Incapacidad).where(
            Incapacidad.colaborador_id == colaborador.id,
            Incapacidad.anulada.is_(False),
            Incapacidad.fecha_inicio <= datos.fecha_fin,
            Incapacidad.fecha_fin >= datos.fecha_inicio,
        )
    )
    if solapada:
        raise Conflicto(f"Se cruza con la incapacidad del {solapada.fecha_inicio} al {solapada.fecha_fin}")

    dias_previos = 0
    if datos.prorroga_de_id:
        anterior = await crud.obtener(session, Incapacidad, datos.prorroga_de_id, "Incapacidad inicial")
        maximo = int(await comun.numero(session, C.INCAP_PRORROGA_MAX_INTERRUPCION_DIAS, datos.fecha_inicio))
        if anterior.colaborador_id != colaborador.id or anterior.origen != datos.origen or anterior.anulada:
            raise ReglaNegocio(
                "La prórroga debe ser del mismo colaborador y origen, sobre una incapacidad vigente"
            )
        if not reglas_inc.es_prorroga(anterior.fecha_fin, datos.fecha_inicio, maximo):
            raise ReglaNegocio(f"Para ser prórroga no puede haber más de {maximo} días entre una y otra")
        dias_previos = anterior.dias_previos + anterior.dias

    inc = Incapacidad(
        colaborador_id=colaborador.id,
        origen=datos.origen,
        tipo=datos.tipo,
        prorroga_de_id=datos.prorroga_de_id,
        fecha_inicio=datos.fecha_inicio,
        fecha_fin=datos.fecha_fin,
        dias=(datos.fecha_fin - datos.fecha_inicio).days + 1,
        dias_previos=dias_previos,
        diagnostico_cie10=datos.diagnostico_cie10,
        entidad_id=datos.entidad_id,
        numero_radicado=datos.numero_radicado,
        estado_cobro=EstadoCobro.PENDIENTE,
        anulada=False,
    )
    session.add(inc)
    await session.commit()
    return await _incapacidad_out(session, principal, inc, f"{colaborador.nombres} {colaborador.apellidos}")


async def listar_incapacidades(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID | None, desde: date | None
) -> list[s.IncapacidadOut]:
    consulta = con_filtro(
        select(Incapacidad).join(Colaborador, Colaborador.id == Incapacidad.colaborador_id),
        principal,
        "novedades:leer",
    )
    if colaborador_id:
        consulta = consulta.where(Incapacidad.colaborador_id == colaborador_id)
    if desde:
        consulta = consulta.where(Incapacidad.fecha_fin >= desde)
    filas = list(await session.scalars(consulta.order_by(Incapacidad.fecha_inicio.desc()).limit(500)))
    mapa = await comun.nombres(session, {f.colaborador_id for f in filas})
    return [await _incapacidad_out(session, principal, f, mapa.get(f.colaborador_id)) for f in filas]


async def gestionar_incapacidad(
    session: AsyncSession,
    principal: Principal,
    incapacidad_id: uuid.UUID,
    datos: s.IncapacidadGestionIn,
    anular: bool = False,
) -> s.IncapacidadOut:
    inc = await crud.obtener(session, Incapacidad, incapacidad_id, "Incapacidad")
    colaborador = await obtener_visible(session, principal, inc.colaborador_id, "incapacidades:gestionar")
    if anular:
        inc.anulada = True
    else:
        crud.aplicar(inc, datos)
    await session.commit()
    return await _incapacidad_out(session, principal, inc, f"{colaborador.nombres} {colaborador.apellidos}")


# ======================= horas extra y recargos =======================


async def _horas_extra(session: AsyncSession, colaborador_id: uuid.UUID, desde: date, hasta: date) -> Decimal:
    registros = await session.scalars(
        select(RegistroHoras).where(
            RegistroHoras.colaborador_id == colaborador_id,
            RegistroHoras.es_extra.is_(True),
            RegistroHoras.anulado.is_(False),
            RegistroHoras.fecha >= desde,
            RegistroHoras.fecha <= hasta,
        )
    )
    return sum((Decimal(r.calculo["total_horas"]) for r in registros), Decimal(0))


async def registrar_horas(session: AsyncSession, principal: Principal, datos: s.HorasIn) -> RegistroHoras:
    colaborador = await obtener_visible(session, principal, datos.colaborador_id, "horas:registrar")
    registro = await registrar_horas_sin_confirmar(session, colaborador.id, datos)
    await session.commit()
    return registro


async def registrar_horas_sin_confirmar(
    session: AsyncSession, colaborador_id: uuid.UUID, datos: s.HorasIn
) -> RegistroHoras:
    """Clasifica y valida los topes legales sin confirmar la transacción (la aprobación de una
    jornada marcada registra varios tramos de una vez)."""
    await comun.contrato_que_cubre(session, colaborador_id, datos.fecha, datos.fecha)

    inicio, fin = reglas_jornada.intervalo(datos.fecha, datos.hora_inicio, datos.hora_fin)
    if fin - inicio > timedelta(hours=16):
        raise ReglaNegocio("Un registro no puede superar 16 horas continuas")
    fechas = {inicio.date(), fin.date()}
    params = {f: await comun.params_jornada(session, f) for f in fechas}
    festivos = await comun.festivos(session, min(fechas), max(fechas))
    horas = reglas_jornada.clasificar(inicio, fin, datos.es_extra, festivos, params)
    total = sum(horas.values(), Decimal(0))

    if datos.es_extra:
        max_dia = await comun.numero(session, C.HE_MAX_DIARIAS, datos.fecha)
        max_semana = await comun.numero(session, C.HE_MAX_SEMANALES, datos.fecha)
        semana = comun.lunes(datos.fecha)
        errores = reglas_jornada.validar_limite_extras(
            await _horas_extra(session, colaborador_id, datos.fecha, datos.fecha) + total,
            await _horas_extra(session, colaborador_id, semana, semana + timedelta(days=6)) + total,
            max_dia,
            max_semana,
        )
        if errores:
            raise ReglaNegocio("Límite legal de horas extra", codigo="limite_horas_extra", detalle=errores)

    p = params[datos.fecha]
    registro = RegistroHoras(
        colaborador_id=colaborador_id,
        fecha=datos.fecha,
        hora_inicio=datos.hora_inicio,
        hora_fin=datos.hora_fin,
        es_extra=datos.es_extra,
        motivo=datos.motivo,
        anulado=False,
        calculo={
            "total_horas": str(total),
            "horas": {c.value: str(h) for c, h in horas.items()},
            # Porcentajes del día de inicio del turno (trazabilidad de la vigencia aplicada).
            "porcentajes": {c.value: str(reglas_jornada.porcentaje(c, p)) for c in horas},
            "parametros": {
                "fecha": datos.fecha.isoformat(),
                "inicio_nocturno": p.inicio_nocturno.isoformat(timespec="minutes"),
                "recargo_dominical": str(p.recargo_dominical),
                "recargo_nocturno": str(p.recargo_nocturno),
            },
        },
    )
    session.add(registro)
    await session.flush()
    return registro


async def listar_horas(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID | None,
    desde: date | None,
    hasta: date | None,
) -> list[s.HorasOut]:
    consulta = con_filtro(
        select(RegistroHoras).join(Colaborador, Colaborador.id == RegistroHoras.colaborador_id),
        principal,
        "novedades:leer",
    )
    if colaborador_id:
        consulta = consulta.where(RegistroHoras.colaborador_id == colaborador_id)
    if desde:
        consulta = consulta.where(RegistroHoras.fecha >= desde)
    if hasta:
        consulta = consulta.where(RegistroHoras.fecha <= hasta)
    filas = list(await session.scalars(consulta.order_by(RegistroHoras.fecha.desc()).limit(500)))
    mapa = await comun.nombres(session, {f.colaborador_id for f in filas})
    salida = []
    for f in filas:
        o = s.HorasOut.model_validate(f)
        o.colaborador_nombre = mapa.get(f.colaborador_id)
        salida.append(o)
    return salida


async def anular_horas(session: AsyncSession, principal: Principal, registro_id: uuid.UUID) -> RegistroHoras:
    registro = await crud.obtener(session, RegistroHoras, registro_id, "Registro de horas")
    await obtener_visible(session, principal, registro.colaborador_id, "horas:registrar")
    registro.anulado = True
    await session.commit()
    return registro


# ======================= calendario de ausencias =======================

_CLASE = {
    CategoriaNovedad.VACACIONES: ("vacaciones", None),
    CategoriaNovedad.LICENCIA_REMUNERADA: ("licencia", None),
    CategoriaNovedad.LICENCIA_NO_REMUNERADA: ("licencia", None),
    CategoriaNovedad.PERMISO: ("permiso", None),
    CategoriaNovedad.SUSPENSION: ("no_disponible", "No disponible"),
    CategoriaNovedad.AUSENCIA: ("no_disponible", "No disponible"),
}


async def festivos_calendario(session: AsyncSession, desde: date, hasta: date) -> list[Festivo]:
    if hasta < desde or (hasta - desde).days > 62:
        raise ReglaNegocio("Consulte un rango de hasta dos meses")
    return list(
        await session.scalars(
            select(Festivo).where(Festivo.fecha >= desde, Festivo.fecha <= hasta).order_by(Festivo.fecha)
        )
    )


async def ausencias(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None, desde: date, hasta: date
) -> list[s.Ausencia]:
    """Quién no está entre dos fechas, dentro del alcance de `novedades:leer` (equipo, área, empresa…)."""
    if hasta < desde or (hasta - desde).days > 62:
        raise ReglaNegocio("Consulte un rango de hasta dos meses")
    base = con_filtro(select(Colaborador.id), principal, "novedades:leer")
    if empresa_id:
        base = base.where(Colaborador.empresa_id == empresa_id)
    visibles = set(await session.scalars(base))
    if not visibles:
        return []
    salida: list[s.Ausencia] = []
    solicitudes = await session.scalars(
        select(SolicitudNovedad).where(
            SolicitudNovedad.colaborador_id.in_(visibles),
            SolicitudNovedad.estado.in_([EstadoSolicitud.APROBADA, EstadoSolicitud.PENDIENTE]),
            SolicitudNovedad.fecha_inicio <= hasta,
            SolicitudNovedad.fecha_fin >= desde,
        )
    )
    filas = list(solicitudes)
    tipos = {t.id: t for t in await session.scalars(select(TipoNovedad))}
    for f in filas:
        tipo = tipos.get(f.tipo_novedad_id)
        clase, nombre = (
            _CLASE.get(tipo.categoria, ("no_disponible", "No disponible"))
            if tipo
            else ("no_disponible", "No disponible")
        )
        salida.append(
            s.Ausencia(
                colaborador_id=f.colaborador_id,
                colaborador_nombre="",
                clase=clase,
                nombre=nombre or tipo.nombre,
                desde=f.fecha_inicio,
                hasta=f.fecha_fin,
                pendiente=f.estado == EstadoSolicitud.PENDIENTE,
            )
        )
    incapacidades = await session.scalars(
        select(Incapacidad).where(
            Incapacidad.colaborador_id.in_(visibles),
            Incapacidad.anulada.is_(False),
            Incapacidad.fecha_inicio <= hasta,
            Incapacidad.fecha_fin >= desde,
        )
    )
    for i in incapacidades:
        salida.append(
            s.Ausencia(
                colaborador_id=i.colaborador_id,
                colaborador_nombre="",
                clase="no_disponible",
                nombre="No disponible",
                desde=i.fecha_inicio,
                hasta=i.fecha_fin,
                pendiente=False,
            )
        )
    mapa = await comun.nombres(session, {a.colaborador_id for a in salida})
    for a in salida:
        a.colaborador_nombre = mapa.get(a.colaborador_id, "")
    return sorted(salida, key=lambda a: (a.desde, a.colaborador_nombre))
