"""Operaciones genéricas para catálogos simples (sin reglas de negocio propias)."""

import uuid
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado


async def obtener[M](session: AsyncSession, modelo: type[M], id_: uuid.UUID, nombre: str) -> M:
    obj = await session.get(modelo, id_)
    if obj is None or getattr(obj, "deleted_at", None) is not None:
        raise NoEncontrado(f"{nombre} no encontrado(a)")
    return obj


async def listar[M](session: AsyncSession, modelo: type[M], *filtros: Any, orden: Any = None) -> list[M]:
    consulta = select(modelo).where(*filtros)
    if orden is not None:
        consulta = consulta.order_by(orden)
    return list(await session.scalars(consulta))


async def guardar[M](session: AsyncSession, obj: M, mensaje_conflicto: str) -> M:
    session.add(obj)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise Conflicto(mensaje_conflicto) from exc
    return obj


def aplicar(obj: Any, datos: BaseModel) -> None:
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(obj, campo, valor)
