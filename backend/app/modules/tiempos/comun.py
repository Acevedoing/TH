"""Consultas compartidas por novedades, incapacidades, horas y pre-nómina."""

import uuid
from datetime import date, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoEncontrado, ReglaNegocio
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.parametros.models import Festivo, ParametroLegal, Smlmv
from app.modules.parametros.service import valor_vigente
from app.modules.personal.models import Colaborador
from app.reglas_legales.codigos import CodigoParametro as C
from app.reglas_legales.incapacidades import ParamsIncapacidad
from app.reglas_legales.jornada import ParamsJornada


async def valor_vigente_o_error(session: AsyncSession, codigo: str, fecha: date) -> ParametroLegal:
    """Parámetro vigente; si falta es un dato por cargar (422), no un recurso inexistente."""
    try:
        return await valor_vigente(session, codigo, fecha)
    except NoEncontrado as exc:
        raise ReglaNegocio(exc.mensaje, codigo="parametro_sin_vigencia") from exc


async def numero(session: AsyncSession, codigo: C, fecha: date) -> Decimal:
    return (await valor_vigente_o_error(session, codigo, fecha)).valor


async def hora(session: AsyncSession, codigo: C, fecha: date) -> time:
    return time.fromisoformat((await valor_vigente_o_error(session, codigo, fecha)).valor_texto)


async def festivos(session: AsyncSession, desde: date, hasta: date) -> set[date]:
    filas = await session.scalars(select(Festivo.fecha).where(Festivo.fecha >= desde, Festivo.fecha <= hasta))
    return set(filas)


async def smlmv(session: AsyncSession, anio: int) -> Decimal | None:
    return await session.scalar(select(Smlmv.valor).where(Smlmv.anio == anio))


def fin_contrato(c: Contrato) -> date | None:
    if c.terminacion is not None:
        return c.terminacion.fecha
    return c.fecha_fin_vigente


def cubre(c: Contrato, desde: date, hasta: date) -> bool:
    fin = fin_contrato(c)
    return c.estado != EstadoContrato.ANULADO and c.fecha_inicio <= desde and (fin is None or fin >= hasta)


async def contrato_que_cubre(
    session: AsyncSession, colaborador_id: uuid.UUID, desde: date, hasta: date
) -> Contrato:
    contratos = await session.scalars(select(Contrato).where(Contrato.colaborador_id == colaborador_id))
    for c in contratos:
        if cubre(c, desde, hasta):
            return c
    raise ReglaNegocio(
        f"El colaborador no tiene un contrato que cubra del {desde} al {hasta}", codigo="sin_contrato"
    )


async def nombres(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    filas = await session.execute(
        select(Colaborador.id, Colaborador.nombres, Colaborador.apellidos).where(Colaborador.id.in_(ids))
    )
    return {i: f"{n} {a}" for i, n, a in filas}


async def params_incapacidad(session: AsyncSession, fecha: date) -> ParamsIncapacidad:
    return ParamsIncapacidad(
        dias_empleador=int(await numero(session, C.INCAP_COMUN_DIAS_EMPLEADOR, fecha)),
        porcentaje_comun=await numero(session, C.INCAP_COMUN_PORCENTAJE_EPS, fecha),
        dia_inicio_afp=int(await numero(session, C.INCAP_DIA_INICIO_AFP, fecha)),
        dia_fin_afp=int(await numero(session, C.INCAP_DIA_FIN_AFP, fecha)),
        porcentaje_laboral=await numero(session, C.INCAP_LABORAL_PORCENTAJE, fecha),
    )


async def params_jornada(session: AsyncSession, fecha: date) -> ParamsJornada:
    return ParamsJornada(
        inicio_nocturno=await hora(session, C.HORA_INICIO_NOCTURNO, fecha),
        fin_nocturno=await hora(session, C.HORA_FIN_NOCTURNO, fecha),
        recargo_nocturno=await numero(session, C.RECARGO_NOCTURNO, fecha),
        recargo_dominical=await numero(session, C.RECARGO_DOMINICAL_FESTIVO, fecha),
        extra_diurna=await numero(session, C.HE_DIURNA, fecha),
        extra_nocturna=await numero(session, C.HE_NOCTURNA, fecha),
    )


def solapan(a_desde: date, a_hasta: date, b_desde: date, b_hasta: date) -> bool:
    return a_desde <= b_hasta and b_desde <= a_hasta


def interseccion(a_desde: date, a_hasta: date, b_desde: date, b_hasta: date) -> tuple[date, date] | None:
    desde, hasta = max(a_desde, b_desde), min(a_hasta, b_hasta)
    return (desde, hasta) if desde <= hasta else None


def lunes(fecha: date) -> date:
    return fecha - timedelta(days=fecha.weekday())
