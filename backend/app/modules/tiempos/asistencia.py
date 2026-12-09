"""Asistencia: puntos de marcación (QR rotativo y geocerca), marcas de entrada y salida, jornadas del
día y su aprobación, que genera los registros de horas (recargos y, si se autorizan, horas extra)."""

import hashlib
import time as reloj
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos.models import Contrato
from app.modules.organizacion.models import Empresa, Sede
from app.modules.personal.alcance import con_filtro
from app.modules.personal.models import Colaborador
from app.modules.personal.service import obtener_visible
from app.modules.tiempos import comun
from app.modules.tiempos import schemas as ts
from app.modules.tiempos import service as tiempos
from app.modules.tiempos.models import JornadaAprobada, Marcacion, PuntoMarcacion
from app.reglas_legales import asistencia as reglas
from app.reglas_legales import formacion as qr
from app.reglas_legales import jornada as reglas_jornada
from app.shared import crud
from app.shared.types import ahora_utc

MAX_DIAS_CONSULTA = 31
# Margen de práctica (no legal) para avisar en la bandeja: unos minutos de más al marcar no son horas extra pedidas.
AVISO_EXTRA_MIN = Decimal("0.25")
DUPLICADO = timedelta(minutes=2)

# ---------- esquemas ----------


class PuntoIn(BaseModel):
    empresa_id: uuid.UUID
    sede_id: uuid.UUID | None = None
    nombre: str = Field(min_length=2, max_length=120)
    latitud: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=9, decimal_places=6)
    longitud: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=9, decimal_places=6)
    radio_m: int | None = Field(default=None, ge=20, le=2000)

    @model_validator(mode="after")
    def _geocerca(self) -> "PuntoIn":
        datos = (self.latitud, self.longitud, self.radio_m)
        if any(x is not None for x in datos) and not all(x is not None for x in datos):
            raise ValueError("La geocerca necesita latitud, longitud y radio")
        return self


class PuntoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    sede_id: uuid.UUID | None
    nombre: str
    latitud: Decimal | None
    longitud: Decimal | None
    radio_m: int | None


class QrMarcacion(BaseModel):
    token: str
    url: str
    expira_en_segundos: int


class MarcarIn(BaseModel):
    metodo: str = Field(pattern=r"^(qr|gps)$")
    punto_id: uuid.UUID | None = None
    token: str | None = Field(default=None, max_length=64)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    tipo: str | None = Field(default=None, pattern=r"^(entrada|salida)$")


class MarcaManualIn(BaseModel):
    colaborador_id: uuid.UUID
    tipo: str = Field(pattern=r"^(entrada|salida)$")
    instante: datetime  # si no trae zona, se entiende hora de Colombia
    motivo: str = Field(min_length=5, max_length=500)


class AnularIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=500)


class MarcacionOut(BaseModel):
    id: uuid.UUID
    colaborador_id: uuid.UUID
    tipo: str
    instante: datetime
    hora_local: str
    metodo: str
    punto: str | None
    distancia_m: int | None
    motivo: str | None
    anulada: bool


class EstadoMarcacion(BaseModel):
    dentro: bool  # tiene una entrada abierta
    siguiente: str
    marcas: list[MarcacionOut]


class JornadaOut(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    fecha: date
    intervalos: list[tuple[str, str]]  # HH:MM locales
    horas: Decimal
    ordinarias: Decimal | None
    extra: Decimal
    incompleta: bool
    observaciones: list[str]
    aprobada: bool
    extra_autorizada: bool | None


class AprobarIn(BaseModel):
    colaborador_id: uuid.UUID
    fecha: date
    incluir_extra: bool = True


# ---------- utilidades ----------


def _zona() -> ZoneInfo:
    return ZoneInfo(get_settings().zona_horaria)


def _local(instante: datetime) -> datetime:
    return instante.astimezone(_zona()).replace(tzinfo=None)


def _utc(local: datetime) -> datetime:
    return (local if local.tzinfo else local.replace(tzinfo=_zona())).astimezone(ZoneInfo("UTC"))


def _secreto() -> bytes:
    return hashlib.sha256(b"qr-marcacion:" + get_settings().jwt_secret.get_secret_value().encode()).digest()


async def _salida(session: AsyncSession, marcas: list[Marcacion]) -> list[MarcacionOut]:
    puntos = {
        p.id: p.nombre
        for p in await session.scalars(select(PuntoMarcacion).where(PuntoMarcacion.id.in_({m.punto_id for m in marcas if m.punto_id})))
    }  # fmt: skip
    return [
        MarcacionOut(
            id=m.id,
            colaborador_id=m.colaborador_id,
            tipo=m.tipo,
            instante=m.instante,
            hora_local=f"{_local(m.instante):%d/%m/%Y %H:%M}",
            metodo=m.metodo,
            punto=puntos.get(m.punto_id) if m.punto_id else None,
            distancia_m=m.distancia_m,
            motivo=m.motivo,
            anulada=m.anulada,
        )
        for m in marcas
    ]


async def _ultima(session: AsyncSession, colaborador_id: uuid.UUID) -> Marcacion | None:
    return await session.scalar(
        select(Marcacion)
        .where(Marcacion.colaborador_id == colaborador_id, Marcacion.anulada.is_(False))
        .order_by(Marcacion.instante.desc())
        .limit(1)
    )


# ---------- puntos ----------


async def listar_puntos(session: AsyncSession, empresa_id: uuid.UUID) -> list[PuntoMarcacion]:
    return list(
        await session.scalars(
            select(PuntoMarcacion)
            .where(PuntoMarcacion.empresa_id == empresa_id, PuntoMarcacion.deleted_at.is_(None))
            .order_by(PuntoMarcacion.nombre)
        )
    )


async def crear_punto(session: AsyncSession, datos: PuntoIn) -> PuntoMarcacion:
    await crud.obtener(session, Empresa, datos.empresa_id, "Empresa")
    if (
        datos.sede_id
        and (await crud.obtener(session, Sede, datos.sede_id, "Sede")).empresa_id != datos.empresa_id
    ):
        raise ReglaNegocio("La sede pertenece a otra empresa")
    return await crud.guardar(session, PuntoMarcacion(**datos.model_dump()), "Punto duplicado")


async def retirar_punto(session: AsyncSession, punto_id: uuid.UUID) -> None:
    punto = await crud.obtener(session, PuntoMarcacion, punto_id, "Punto de marcación")
    punto.deleted_at = ahora_utc()
    await session.commit()


async def qr_punto(session: AsyncSession, punto_id: uuid.UUID) -> QrMarcacion:
    punto = await crud.obtener(session, PuntoMarcacion, punto_id, "Punto de marcación")
    ahora = reloj.time()
    ventana = qr.ventana_actual(ahora)
    token = qr.token_qr(_secreto(), str(punto.id), ventana)
    return QrMarcacion(
        token=token,
        url=f"{get_settings().url_publica}/marcar?p={punto.id}&t={token}",
        expira_en_segundos=int((ventana + 1) * qr.VENTANA_QR_SEGUNDOS - ahora),
    )


# ---------- marcar ----------


async def marcar(session: AsyncSession, principal: Principal, datos: MarcarIn) -> MarcacionOut:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador", codigo="sin_colaborador")
    yo = await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")
    ahora = ahora_utc()
    await comun.contrato_que_cubre(session, yo.id, _local(ahora).date(), _local(ahora).date())

    distancia: int | None = None
    if datos.metodo == "qr":
        if not datos.punto_id or not datos.token:
            raise ReglaNegocio("Escanee el código QR del punto de marcación")
        punto = await crud.obtener(session, PuntoMarcacion, datos.punto_id, "Punto de marcación")
        if punto.empresa_id != yo.empresa_id:
            raise NoEncontrado("Punto de marcación no encontrado")
        if not qr.token_valido(_secreto(), str(punto.id), datos.token, reloj.time()):
            raise ReglaNegocio(
                "El código QR venció; escanéelo de nuevo en la pantalla del punto", codigo="qr_vencido"
            )
    else:
        if datos.latitud is None or datos.longitud is None:
            raise ReglaNegocio("No se recibió la ubicación del teléfono")
        cercas = [p for p in await listar_puntos(session, yo.empresa_id) if p.radio_m]
        if not cercas:
            raise ReglaNegocio("La empresa no tiene puntos con geocerca; marque con el código QR")
        punto, metros = min(
            ((p, reglas.distancia_m(datos.latitud, datos.longitud, float(p.latitud), float(p.longitud))) for p in cercas),
            key=lambda x: x[1],
        )  # fmt: skip
        if metros > punto.radio_m:
            raise ReglaNegocio(
                f"Está a {round(metros)} m de «{punto.nombre}»; debe estar a menos de {punto.radio_m} m para marcar",
                codigo="fuera_de_geocerca",
            )
        distancia = round(metros)

    ultima = await _ultima(session, yo.id)
    previa = reglas.Marca(ultima.tipo, _local(ultima.instante)) if ultima else None
    tipo = datos.tipo or reglas.siguiente_tipo(previa, _local(ahora))
    if ultima and ultima.tipo == tipo and ahora - ultima.instante < DUPLICADO:
        raise Conflicto(f"Ya registró una {tipo} hace un momento")
    marca = Marcacion(colaborador_id=yo.id, tipo=tipo, instante=ahora, metodo=datos.metodo, punto_id=punto.id, distancia_m=distancia)  # fmt: skip
    session.add(marca)
    await session.commit()
    return (await _salida(session, [marca]))[0]


async def marcar_manual(session: AsyncSession, principal: Principal, datos: MarcaManualIn) -> MarcacionOut:
    colaborador = await obtener_visible(session, principal, datos.colaborador_id, "horas:registrar")
    instante = _utc(datos.instante)
    if instante > ahora_utc() + timedelta(minutes=5):
        raise ReglaNegocio("No se puede registrar una marca en el futuro")
    await comun.contrato_que_cubre(session, colaborador.id, _local(instante).date(), _local(instante).date())
    marca = Marcacion(
        colaborador_id=colaborador.id, tipo=datos.tipo, instante=instante, metodo="manual",
        registrada_por=principal.usuario_id, motivo=datos.motivo,
    )  # fmt: skip
    session.add(marca)
    await session.commit()
    return (await _salida(session, [marca]))[0]


async def anular(
    session: AsyncSession, principal: Principal, marca_id: uuid.UUID, datos: AnularIn
) -> MarcacionOut:
    marca = await crud.obtener(session, Marcacion, marca_id, "Marcación")
    await obtener_visible(session, principal, marca.colaborador_id, "horas:registrar")
    fecha = _local(marca.instante).date()
    if await session.scalar(
        select(JornadaAprobada.id).where(
            JornadaAprobada.colaborador_id == marca.colaborador_id,
            JornadaAprobada.fecha.between(fecha - timedelta(days=1), fecha),
        )
    ):
        raise ReglaNegocio("La jornada de esa marca ya fue aprobada; anule primero los registros de horas")
    marca.anulada, marca.motivo_anulacion = True, datos.motivo
    await session.commit()
    return (await _salida(session, [marca]))[0]


async def mis_marcas(
    session: AsyncSession, principal: Principal, desde: date, hasta: date
) -> EstadoMarcacion:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador", codigo="sin_colaborador")
    inicio = _utc(datetime.combine(desde, time.min))
    fin = _utc(datetime.combine(hasta + timedelta(days=1), time.min))
    marcas = list(
        await session.scalars(
            select(Marcacion)
            .where(Marcacion.colaborador_id == principal.colaborador_id, Marcacion.instante >= inicio, Marcacion.instante < fin)
            .order_by(Marcacion.instante.desc())
        )
    )  # fmt: skip
    ultima = await _ultima(session, principal.colaborador_id)
    previa = reglas.Marca(ultima.tipo, _local(ultima.instante)) if ultima else None
    siguiente = reglas.siguiente_tipo(previa, _local(ahora_utc()))
    return EstadoMarcacion(
        dentro=siguiente == "salida", siguiente=siguiente, marcas=await _salida(session, marcas)
    )


# ---------- jornadas ----------


async def _jornadas(
    session: AsyncSession, colaborador_ids: set[uuid.UUID], desde: date, hasta: date
) -> list[JornadaOut]:
    if not colaborador_ids:
        return []
    inicio = _utc(datetime.combine(desde, time.min))
    fin = _utc(datetime.combine(hasta + timedelta(days=1), time(14, 0)))  # cierre de turnos nocturnos
    por_persona: dict[uuid.UUID, list[reglas.Marca]] = defaultdict(list)
    for m in await session.scalars(
        select(Marcacion).where(
            Marcacion.colaborador_id.in_(colaborador_ids),
            Marcacion.anulada.is_(False),
            Marcacion.instante >= inicio,
            Marcacion.instante < fin,
        )
    ):
        por_persona[m.colaborador_id].append(reglas.Marca(m.tipo, _local(m.instante)))
    aprobadas = {
        (j.colaborador_id, j.fecha): j
        for j in await session.scalars(
            select(JornadaAprobada).where(
                JornadaAprobada.colaborador_id.in_(por_persona), JornadaAprobada.fecha.between(desde, hasta)
            )
        )
    }
    contratos: dict[uuid.UUID, list[Contrato]] = defaultdict(list)
    for k in await session.scalars(select(Contrato).where(Contrato.colaborador_id.in_(por_persona))):
        contratos[k.colaborador_id].append(k)
    nombres = await comun.nombres(session, set(por_persona))
    salida = []
    for colaborador_id, marcas in por_persona.items():
        for fecha in sorted(
            {m.instante.date() for m in marcas if m.tipo == "entrada" and desde <= m.instante.date() <= hasta}
        ):
            j = reglas.emparejar(marcas, fecha)
            contrato = next((k for k in contratos[colaborador_id] if comun.cubre(k, fecha, fecha)), None)
            ordinarias = (
                reglas.horas_ordinarias_diarias(contrato.horas_semanales, contrato.sabado_laboral)
                if contrato
                else None
            )
            aprobada = aprobadas.get((colaborador_id, fecha))
            salida.append(
                JornadaOut(
                    colaborador_id=colaborador_id,
                    colaborador_nombre=nombres.get(colaborador_id, ""),
                    fecha=fecha,
                    intervalos=[(f"{a:%H:%M}", f"{b:%H:%M}") for a, b in j.intervalos],
                    horas=j.horas,
                    ordinarias=ordinarias,
                    extra=max(Decimal(0), j.horas - ordinarias) if ordinarias is not None else Decimal(0),
                    incompleta=j.incompleta,
                    observaciones=j.observaciones + ([] if contrato else ["Sin contrato que cubra la fecha"]),
                    aprobada=aprobada is not None,
                    extra_autorizada=aprobada.extra_autorizada if aprobada else None,
                )
            )  # fmt: skip
    return sorted(salida, key=lambda x: (x.fecha, x.colaborador_nombre), reverse=True)


async def jornadas(
    session: AsyncSession, principal: Principal, desde: date, hasta: date, colaborador_id: uuid.UUID | None
) -> list[JornadaOut]:
    if hasta < desde or (hasta - desde).days >= MAX_DIAS_CONSULTA:
        raise ReglaNegocio(f"Consulte como máximo {MAX_DIAS_CONSULTA} días")
    consulta = con_filtro(select(Colaborador.id), principal, "novedades:leer")
    if colaborador_id:
        consulta = consulta.where(Colaborador.id == colaborador_id)
    return await _jornadas(session, set(await session.scalars(consulta)), desde, hasta)


async def _tiene_recargo(session: AsyncSession, inicio: datetime, fin: datetime) -> bool:
    fechas = {inicio.date(), fin.date()}
    params = {f: await comun.params_jornada(session, f) for f in fechas}
    festivos = await comun.festivos(session, min(fechas), max(fechas))
    horas = reglas_jornada.clasificar(inicio, fin, False, festivos, params)
    return any(h > 0 for c, h in horas.items() if c != reglas_jornada.Concepto.HOD)


async def aprobar(session: AsyncSession, principal: Principal, datos: AprobarIn) -> JornadaOut:
    """Convierte la jornada marcada en registros de horas: los tramos ordinarios solo si generan
    recargo (nocturno o dominical/festivo) y las horas extra solo si el jefe las autoriza."""
    colaborador = await obtener_visible(session, principal, datos.colaborador_id, "horas:registrar")
    if colaborador.id == principal.colaborador_id:
        raise Prohibido(
            "Nadie aprueba su propia jornada; la aprueba su jefe o Talento Humano", codigo="autoaprobacion"
        )
    if await session.scalar(
        select(JornadaAprobada.id).where(
            JornadaAprobada.colaborador_id == colaborador.id, JornadaAprobada.fecha == datos.fecha
        )
    ):
        raise Conflicto("Esa jornada ya fue aprobada")
    encontradas = [
        j
        for j in await _jornadas(session, {colaborador.id}, datos.fecha, datos.fecha)
        if j.fecha == datos.fecha
    ]
    if not encontradas:
        raise NoEncontrado("No hay marcas de entrada ese día")
    resumen = encontradas[0]
    if resumen.incompleta:
        raise ReglaNegocio("La jornada está incompleta: registre la marca faltante antes de aprobarla")
    if resumen.ordinarias is None:
        raise ReglaNegocio("El colaborador no tiene un contrato que cubra esa fecha")

    marcas = [
        reglas.Marca(m.tipo, _local(m.instante))
        for m in await session.scalars(
            select(Marcacion).where(
                Marcacion.colaborador_id == colaborador.id,
                Marcacion.anulada.is_(False),
                Marcacion.instante >= _utc(datetime.combine(datos.fecha, time.min)),
                Marcacion.instante < _utc(datetime.combine(datos.fecha + timedelta(days=1), time(14, 0))),
            )
        )
    ]
    jornada = reglas.emparejar(marcas, datos.fecha)
    registros = []
    for inicio, fin, es_extra in reglas.segmentos(jornada.intervalos, resumen.ordinarias):
        inicio, fin = inicio.replace(second=0, microsecond=0), fin.replace(second=0, microsecond=0)
        if fin <= inicio or (es_extra and not datos.incluir_extra):
            continue
        if not es_extra and not await _tiene_recargo(session, inicio, fin):
            continue  # la hora ordinaria diurna no es novedad de nómina
        registro = await tiempos.registrar_horas_sin_confirmar(
            session,
            colaborador.id,
            ts.HorasIn(
                colaborador_id=colaborador.id, fecha=inicio.date(), hora_inicio=inicio.time(), hora_fin=fin.time(),
                es_extra=es_extra, motivo=f"Jornada marcada del {datos.fecha:%d/%m/%Y}",
            ),
        )  # fmt: skip
        registros.append(str(registro.id))
    session.add(
        JornadaAprobada(
            colaborador_id=colaborador.id,
            fecha=datos.fecha,
            horas_trabajadas=resumen.horas,
            horas_extra=resumen.extra if datos.incluir_extra else Decimal(0),
            extra_autorizada=datos.incluir_extra,
            registros=registros,
            aprobada_por=principal.usuario_id,
        )
    )
    await session.commit()
    return resumen.model_copy(update={"aprobada": True, "extra_autorizada": datos.incluir_extra})


async def por_aprobar(session: AsyncSession, principal: Principal, hoy: date) -> list[JornadaOut]:
    """Jornadas completas de la última semana con horas por encima de la jornada, sin aprobar."""
    try:
        consulta = con_filtro(select(Colaborador.id), principal, "horas:registrar")
    except Prohibido:
        return []
    ids = set(await session.scalars(consulta))
    ids.discard(principal.colaborador_id)  # nadie aprueba sus propias horas extra
    jornadas_ = await _jornadas(session, ids, hoy - timedelta(days=7), hoy - timedelta(days=1))
    return [j for j in jornadas_ if j.extra >= AVISO_EXTRA_MIN and not j.aprobada and not j.incompleta]
