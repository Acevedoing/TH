import uuid

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ReglaNegocio
from app.modules.organizacion.models import Area, Cargo, CentroCosto, Empresa, Sede
from app.shared import crud

NOMBRES = {Empresa: "Empresa", Sede: "Sede", Area: "Área", CentroCosto: "Centro de costo", Cargo: "Cargo"}


async def _validar_referencias(session: AsyncSession, obj) -> None:
    """Las referencias de una entidad organizacional deben pertenecer a la misma empresa."""
    empresa_id = getattr(obj, "empresa_id", None)
    if empresa_id is not None:
        await crud.obtener(session, Empresa, empresa_id, "Empresa")
    for campo in ("area_id", "padre_id"):
        ref = getattr(obj, campo, None)
        if ref is None:
            continue
        area = await crud.obtener(session, Area, ref, "Área")
        if area.empresa_id != empresa_id:
            raise ReglaNegocio("El área pertenece a otra empresa")
    if isinstance(obj, Area) and obj.padre_id is not None:
        await _validar_sin_ciclo(session, obj)


async def _validar_sin_ciclo(session: AsyncSession, area: Area) -> None:
    visitadas = {area.id}
    actual = area.padre_id
    while actual is not None:
        if actual in visitadas:
            raise ReglaNegocio("La jerarquía de áreas no puede tener ciclos")
        visitadas.add(actual)
        actual = (await crud.obtener(session, Area, actual, "Área")).padre_id


async def crear[M](session: AsyncSession, modelo: type[M], datos: BaseModel) -> M:
    obj = modelo(**datos.model_dump())
    await _validar_referencias(session, obj)
    return await crud.guardar(session, obj, f"Ya existe un(a) {NOMBRES[modelo].lower()} con esos datos")


async def actualizar[M](session: AsyncSession, modelo: type[M], id_: uuid.UUID, datos: BaseModel) -> M:
    obj = await crud.obtener(session, modelo, id_, NOMBRES[modelo])
    crud.aplicar(obj, datos)
    await _validar_referencias(session, obj)
    return await crud.guardar(session, obj, f"Ya existe un(a) {NOMBRES[modelo].lower()} con esos datos")


async def listar[M](session: AsyncSession, modelo: type[M], empresa_id: uuid.UUID | None) -> list[M]:
    filtros = [modelo.empresa_id == empresa_id] if empresa_id and modelo is not Empresa else []
    return await crud.listar(session, modelo, *filtros, orden=modelo.created_at)
