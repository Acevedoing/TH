from datetime import date

from sqlalchemy import extract, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado
from app.modules.parametros import schemas
from app.modules.parametros.models import Festivo, ParametroLegal, Smlmv
from app.reglas_legales import festivos as reglas_festivos
from app.reglas_legales.vigencias import VigenciaSolapada, planificar_nueva_vigencia, resolver_vigente


async def _vigencias(session: AsyncSession, codigo: str) -> list[ParametroLegal]:
    filas = await session.scalars(
        select(ParametroLegal).where(ParametroLegal.codigo == codigo).order_by(ParametroLegal.vigente_desde)
    )
    return list(filas)


async def valor_vigente(session: AsyncSession, codigo: str, fecha: date) -> ParametroLegal:
    """Parámetro legal aplicable a un hecho ocurrido en `fecha`."""
    vigente = resolver_vigente(await _vigencias(session, codigo), fecha)
    if vigente is None:
        raise NoEncontrado(f"No hay valor vigente de {codigo} para {fecha}", codigo="parametro_sin_vigencia")
    return vigente


async def listar(session: AsyncSession, codigo: str | None, fecha: date | None) -> list[ParametroLegal]:
    consulta = select(ParametroLegal).order_by(ParametroLegal.codigo, ParametroLegal.vigente_desde)
    if codigo:
        consulta = consulta.where(ParametroLegal.codigo == codigo)
    if fecha:
        consulta = consulta.where(
            ParametroLegal.vigente_desde <= fecha,
            (ParametroLegal.vigente_hasta.is_(None)) | (ParametroLegal.vigente_hasta >= fecha),
        )
    return list(await session.scalars(consulta))


async def crear_vigencia(session: AsyncSession, datos: schemas.ParametroCrear) -> ParametroLegal:
    existentes = await _vigencias(session, datos.codigo)
    try:
        plan = planificar_nueva_vigencia(existentes, datos.vigente_desde, datos.vigente_hasta)
    except VigenciaSolapada as exc:
        raise Conflicto(str(exc), codigo="vigencia_solapada") from exc
    if plan.cerrar_id is not None:
        anterior = next(v for v in existentes if v.id == plan.cerrar_id)
        anterior.vigente_hasta = plan.cerrar_hasta
    nuevo = ParametroLegal(**datos.model_dump())
    session.add(nuevo)
    await session.commit()
    return nuevo


async def listar_festivos(session: AsyncSession, anio: int) -> list[Festivo]:
    return list(
        await session.scalars(
            select(Festivo).where(extract("year", Festivo.fecha) == anio).order_by(Festivo.fecha)
        )
    )


async def generar_festivos(session: AsyncSession, anio: int) -> list[Festivo]:
    """Inserta los festivos calculados del año que aún no existan (no toca los editados a mano)."""
    existentes = {f.fecha for f in await listar_festivos(session, anio)}
    for f in reglas_festivos.festivos_colombia(anio):
        if f.fecha not in existentes:
            session.add(Festivo(fecha=f.fecha, nombre=f.nombre, tipo=f.tipo))
    await session.commit()
    return await listar_festivos(session, anio)


async def listar_smlmv(session: AsyncSession) -> list[Smlmv]:
    return list(await session.scalars(select(Smlmv).order_by(Smlmv.anio)))


async def registrar_smlmv(session: AsyncSession, datos: schemas.SmlmvIn) -> Smlmv:
    if await session.scalar(select(Smlmv).where(Smlmv.anio == datos.anio)):
        raise Conflicto(f"Ya está registrado el SMLMV de {datos.anio}")
    smlmv = Smlmv(**datos.model_dump())
    session.add(smlmv)
    await session.commit()
    return smlmv
