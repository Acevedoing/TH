import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.organizacion import schemas, service
from app.modules.organizacion.models import Area, Cargo, CentroCosto, Empresa, Sede
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/organizacion", tags=["Organización"])

Leer = Annotated[Principal, Depends(requiere("colaboradores:leer"))]
Gestionar = Annotated[Principal, Depends(requiere("colaboradores:gestionar", Alcance.EMPRESA))]


def _registrar(
    ruta: str,
    modelo: type,
    entrada: type[BaseModel],
    actualizacion: type[BaseModel],
    salida: type[BaseModel],
) -> None:
    """Expone listar / crear / actualizar para una entidad organizacional."""

    @router.get(ruta, response_model=list[salida], name=f"listar_{ruta.strip('/')}")
    async def _listar(_: Leer, session: SessionDep, empresa_id: uuid.UUID | None = None):
        return await service.listar(session, modelo, empresa_id)

    @router.post(
        ruta, response_model=salida, status_code=status.HTTP_201_CREATED, name=f"crear_{ruta.strip('/')}"
    )
    async def _crear(datos: entrada, _: Gestionar, session: SessionDep):  # type: ignore[valid-type]
        return await service.crear(session, modelo, datos)

    @router.patch(ruta + "/{id_}", response_model=salida, name=f"actualizar_{ruta.strip('/')}")
    async def _actualizar(id_: uuid.UUID, datos: actualizacion, _: Gestionar, session: SessionDep):  # type: ignore[valid-type]
        return await service.actualizar(session, modelo, id_, datos)


_registrar("/empresas", Empresa, schemas.EmpresaIn, schemas.EmpresaActualizar, schemas.EmpresaOut)
_registrar("/sedes", Sede, schemas.SedeIn, schemas.SedeActualizar, schemas.SedeOut)
_registrar("/areas", Area, schemas.AreaIn, schemas.AreaActualizar, schemas.AreaOut)
_registrar(
    "/centros-costo",
    CentroCosto,
    schemas.CentroCostoIn,
    schemas.CentroCostoActualizar,
    schemas.CentroCostoOut,
)
_registrar("/cargos", Cargo, schemas.CargoIn, schemas.CargoActualizar, schemas.CargoOut)
