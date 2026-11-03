import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response, status

from app.core.config import get_settings
from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.seguridad import schemas, service
from app.modules.seguridad.dependencias import PrincipalDep, requiere
from app.shared.paginacion import Pagina, ParamsPagina, params_pagina

COOKIE_REFRESH = "th_refresh"
RUTA_COOKIE = "/api/v1/auth"

auth_router = APIRouter(prefix="/auth", tags=["Autenticación"])
usuarios_router = APIRouter(prefix="/usuarios", tags=["Usuarios"])
roles_router = APIRouter(prefix="/roles", tags=["Usuarios"])
auditoria_router = APIRouter(prefix="/auditoria", tags=["Auditoría"])


def _poner_cookie(response: Response, refresh: str) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE_REFRESH,
        refresh,
        max_age=settings.refresh_token_dias * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path=RUTA_COOKIE,
    )


def _respuesta(response: Response, sesion: service.Sesion) -> schemas.TokenOut:
    _poner_cookie(response, sesion.refresh_token)
    return schemas.TokenOut(
        access_token=sesion.access_token,
        expira_en=sesion.expira_en,
        debe_cambiar_password=sesion.debe_cambiar_password,
    )


def _cliente(request: Request) -> tuple[str | None, str | None]:
    return (request.client.host if request.client else None), request.headers.get("user-agent")


@auth_router.post("/login", response_model=schemas.TokenOut)
async def login(datos: schemas.LoginIn, request: Request, response: Response, session: SessionDep):
    sesion = await service.login(session, datos.email, datos.password, *_cliente(request))
    return _respuesta(response, sesion)


@auth_router.post("/refresh", response_model=schemas.TokenOut)
async def refrescar(
    request: Request,
    response: Response,
    session: SessionDep,
    th_refresh: Annotated[str | None, Cookie()] = None,
):
    sesion = await service.refrescar(session, th_refresh, *_cliente(request))
    return _respuesta(response, sesion)


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, session: SessionDep, th_refresh: Annotated[str | None, Cookie()] = None):
    await service.logout(session, th_refresh)
    response.delete_cookie(COOKIE_REFRESH, path=RUTA_COOKIE)


@auth_router.get("/me", response_model=schemas.MeOut)
async def me(principal: PrincipalDep):
    return schemas.MeOut(
        id=principal.usuario_id,
        email=principal.email,
        nombre=principal.nombre,
        colaborador_id=principal.colaborador_id,
        roles=sorted(principal.roles),
        permisos={
            p: sorted({o.alcance.value for o in otorgados})
            for p, otorgados in sorted(principal.permisos.items())
        },
        debe_cambiar_password=principal.debe_cambiar_password,
    )


@auth_router.post("/cambiar-password", status_code=status.HTTP_204_NO_CONTENT)
async def cambiar_password(
    datos: schemas.CambiarPasswordIn, response: Response, principal: PrincipalDep, session: SessionDep
):
    await service.cambiar_password(session, principal, datos.actual, datos.nueva)
    response.delete_cookie(COOKIE_REFRESH, path=RUTA_COOKIE)


LeerUsuarios = Annotated[Principal, Depends(requiere("usuarios:leer", Alcance.EMPRESA))]
GestionarUsuarios = Annotated[Principal, Depends(requiere("usuarios:gestionar", Alcance.EMPRESA))]


@usuarios_router.get("", response_model=Pagina[schemas.UsuarioOut])
async def listar_usuarios(
    _: LeerUsuarios,
    session: SessionDep,
    pagina: Annotated[ParamsPagina, Depends(params_pagina)],
    buscar: str | None = None,
):
    return await service.listar_usuarios(session, pagina, buscar)


@usuarios_router.post("", response_model=schemas.UsuarioOut, status_code=status.HTTP_201_CREATED)
async def crear_usuario(datos: schemas.UsuarioCrear, _: GestionarUsuarios, session: SessionDep):
    return await service.crear_usuario(session, datos)


@usuarios_router.get("/{usuario_id}", response_model=schemas.UsuarioOut)
async def obtener_usuario(usuario_id: uuid.UUID, _: LeerUsuarios, session: SessionDep):
    return service.usuario_a_out(await service.obtener_usuario(session, usuario_id))


@usuarios_router.patch("/{usuario_id}", response_model=schemas.UsuarioOut)
async def actualizar_usuario(
    usuario_id: uuid.UUID, datos: schemas.UsuarioActualizar, principal: GestionarUsuarios, session: SessionDep
):
    return await service.actualizar_usuario(session, principal, usuario_id, datos)


@usuarios_router.put("/{usuario_id}/roles", response_model=schemas.UsuarioOut)
async def reemplazar_roles(
    usuario_id: uuid.UUID,
    roles: list[schemas.AsignacionRolIn],
    principal: GestionarUsuarios,
    session: SessionDep,
):
    return await service.reemplazar_roles(session, principal, usuario_id, roles)


@roles_router.get("", response_model=list[schemas.RolOut])
async def listar_roles(
    _: Annotated[Principal, Depends(requiere("roles:leer", Alcance.EMPRESA))], session: SessionDep
):
    return await service.listar_roles(session)


@auditoria_router.get("", response_model=Pagina[schemas.CambioOut])
async def listar_auditoria(
    _: Annotated[Principal, Depends(requiere("auditoria:leer", Alcance.EMPRESA))],
    session: SessionDep,
    pagina: Annotated[ParamsPagina, Depends(params_pagina)],
    tabla: str | None = None,
    registro_id: uuid.UUID | None = None,
):
    return await service.listar_auditoria(session, pagina, tabla, registro_id)
