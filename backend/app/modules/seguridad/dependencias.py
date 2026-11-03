import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.db import SessionDep
from app.core.errors import NoAutenticado, Prohibido
from app.core.rbac import Alcance, Principal
from app.core.security import decodificar_access_token
from app.modules.seguridad import service

_bearer = HTTPBearer(auto_error=False)


async def obtener_principal(
    session: SessionDep,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credenciales is None:
        raise NoAutenticado("Se requiere autenticación")
    payload = decodificar_access_token(credenciales.credentials)
    try:
        usuario_id = uuid.UUID(payload["sub"])
    except ValueError as exc:
        raise NoAutenticado("Token inválido", codigo="token_invalido") from exc
    principal = await service.cargar_principal(session, usuario_id, int(payload["tv"]))
    session.info["usuario_id"] = principal.usuario_id  # para la auditoría
    return principal


PrincipalDep = Annotated[Principal, Depends(obtener_principal)]


def requiere(permiso: str, alcance: Alcance = Alcance.PROPIO):
    """Dependencia que exige el permiso con al menos el alcance indicado."""

    async def _verificar(principal: PrincipalDep) -> Principal:
        if not principal.tiene(permiso, alcance):
            raise Prohibido(f"No tiene el permiso '{permiso}' con alcance '{alcance}'", codigo="sin_permiso")
        return principal

    return _verificar
