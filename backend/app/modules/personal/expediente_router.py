"""Rutas del expediente: /colaboradores/{id}/{seccion}[/{registro_id}] para cada sección de SECCIONES.

El permiso fino (alcance, autoservicio, antecedentes solo para gestión) se valida en el servicio: aquí solo
se exige una sesión válida.
"""

import uuid
from datetime import date

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.core.db import SessionDep
from app.modules.personal import expediente_service as service
from app.modules.seguridad.dependencias import PrincipalDep

router = APIRouter(prefix="/colaboradores", tags=["Expediente"])


def _registrar(seccion: str, entrada: type[BaseModel], salida: type[BaseModel]) -> None:
    async def listar(colaborador_id: uuid.UUID, principal: PrincipalDep, session: SessionDep):
        return await service.listar(session, principal, seccion, colaborador_id, date.today())

    async def crear(colaborador_id: uuid.UUID, datos: entrada, principal: PrincipalDep, session: SessionDep):  # type: ignore[valid-type]
        return await service.crear(session, principal, seccion, colaborador_id, datos, date.today())

    async def actualizar(
        colaborador_id: uuid.UUID,
        registro_id: uuid.UUID,
        datos: entrada,  # type: ignore[valid-type]
        principal: PrincipalDep,
        session: SessionDep,
    ):
        return await service.actualizar(
            session, principal, seccion, colaborador_id, registro_id, datos, date.today()
        )

    async def retirar(
        colaborador_id: uuid.UUID, registro_id: uuid.UUID, principal: PrincipalDep, session: SessionDep
    ):
        await service.retirar(session, principal, seccion, colaborador_id, registro_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    base = f"/{{colaborador_id}}/{seccion}"
    nombre = seccion.replace("-", "_")
    router.add_api_route(base, listar, methods=["GET"], response_model=list[salida], name=f"listar_{nombre}")
    router.add_api_route(
        base, crear, methods=["POST"], response_model=list[salida], status_code=201, name=f"crear_{nombre}"
    )
    router.add_api_route(
        f"{base}/{{registro_id}}",
        actualizar,
        methods=["PUT"],
        response_model=list[salida],
        name=f"actualizar_{nombre}",
    )
    router.add_api_route(
        f"{base}/{{registro_id}}", retirar, methods=["DELETE"], status_code=204, name=f"retirar_{nombre}"
    )


for _seccion, _s in service.SECCIONES.items():
    _registrar(_seccion, _s.entrada, _s.salida)
