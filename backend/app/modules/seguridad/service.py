import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import Cambio
from app.core.config import get_settings
from app.core.errors import Conflicto, NoAutenticado, NoEncontrado, ReglaNegocio
from app.core.rbac import Alcance, AlcanceOtorgado, Principal
from app.core.security import (
    crear_access_token,
    generar_refresh_token,
    hash_password,
    hash_token,
    necesita_rehash,
    verificar_password,
)
from app.modules.seguridad import schemas
from app.modules.seguridad.models import RefreshToken, Rol, Usuario, UsuarioRol
from app.shared.ids import uuid7
from app.shared.paginacion import Pagina, ParamsPagina
from app.shared.types import ahora_utc

_CREDENCIALES_INVALIDAS = "Correo o contraseña incorrectos"


@dataclass
class Sesion:
    access_token: str
    expira_en: int
    refresh_token: str
    debe_cambiar_password: bool


# ---------- consultas ----------


async def _usuario_por_email(session: AsyncSession, email: str) -> Usuario | None:
    return await session.scalar(select(Usuario).where(Usuario.email == email.lower()))


async def obtener_usuario(session: AsyncSession, usuario_id: uuid.UUID) -> Usuario:
    usuario = await session.get(Usuario, usuario_id)
    if usuario is None or usuario.deleted_at is not None:
        raise NoEncontrado("Usuario no encontrado")
    return usuario


def construir_principal(usuario: Usuario) -> Principal:
    permisos: dict[str, set[AlcanceOtorgado]] = defaultdict(set)
    for asignacion in usuario.asignaciones:
        otorgado = AlcanceOtorgado(asignacion.alcance, asignacion.alcance_ref_id)
        for permiso in asignacion.rol.permisos:
            permisos[permiso.codigo].add(otorgado)
    return Principal(
        usuario_id=usuario.id,
        email=usuario.email,
        nombre=usuario.nombre,
        colaborador_id=usuario.colaborador_id,
        roles=frozenset(a.rol.codigo for a in usuario.asignaciones),
        permisos={k: frozenset(v) for k, v in permisos.items()},
        debe_cambiar_password=usuario.debe_cambiar_password,
    )


async def cargar_principal(session: AsyncSession, usuario_id: uuid.UUID, token_version: int) -> Principal:
    usuario = await session.get(Usuario, usuario_id)
    if (
        usuario is None
        or usuario.deleted_at is not None
        or not usuario.activo
        or usuario.token_version != token_version
    ):
        raise NoAutenticado("La sesión ya no es válida", codigo="sesion_invalida")
    return construir_principal(usuario)


# ---------- autenticación ----------


async def _emitir(
    session: AsyncSession, usuario: Usuario, familia: uuid.UUID, ip: str | None, user_agent: str | None
) -> Sesion:
    refresh = generar_refresh_token()
    session.add(
        RefreshToken(
            usuario_id=usuario.id,
            familia=familia,
            token_hash=hash_token(refresh),
            expira_at=ahora_utc() + timedelta(days=get_settings().refresh_token_dias),
            ip=ip,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    access, expira_en = crear_access_token(usuario.id, usuario.token_version)
    return Sesion(access, expira_en, refresh, usuario.debe_cambiar_password)


async def login(
    session: AsyncSession, email: str, password: str, ip: str | None, user_agent: str | None
) -> Sesion:
    settings = get_settings()
    usuario = await _usuario_por_email(session, email)
    password_ok = verificar_password(usuario.password_hash if usuario else None, password)
    if usuario is None or not usuario.activo:
        raise NoAutenticado(_CREDENCIALES_INVALIDAS, codigo="credenciales_invalidas")

    ahora = ahora_utc()
    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora:
        raise NoAutenticado(_CREDENCIALES_INVALIDAS, codigo="credenciales_invalidas")

    if not password_ok:
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= settings.login_max_intentos:
            usuario.bloqueado_hasta = ahora + timedelta(minutes=settings.login_bloqueo_minutos)
            usuario.intentos_fallidos = 0
        await session.commit()
        raise NoAutenticado(_CREDENCIALES_INVALIDAS, codigo="credenciales_invalidas")

    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.ultimo_acceso = ahora
    if necesita_rehash(usuario.password_hash):
        usuario.password_hash = hash_password(password)
    session.info["usuario_id"] = usuario.id
    resultado = await _emitir(session, usuario, uuid7(), ip, user_agent)
    await session.commit()
    return resultado


async def _revocar_familia(session: AsyncSession, familia: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.familia == familia, RefreshToken.revocado_at.is_(None))
        .values(revocado_at=ahora_utc())
    )


async def refrescar(
    session: AsyncSession, refresh: str | None, ip: str | None, user_agent: str | None
) -> Sesion:
    if not refresh:
        raise NoAutenticado("Sesión no iniciada", codigo="sin_refresh")
    token = await session.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh)))
    if token is None:
        raise NoAutenticado("Sesión inválida", codigo="refresh_invalido")
    if token.revocado_at is not None:
        # Reuso de un token ya rotado: posible robo. Se cierra toda la familia.
        await _revocar_familia(session, token.familia)
        await session.commit()
        raise NoAutenticado("Sesión inválida", codigo="refresh_reusado")
    if token.expira_at <= ahora_utc():
        raise NoAutenticado("La sesión expiró", codigo="refresh_expirado")

    usuario = await session.get(Usuario, token.usuario_id)
    if usuario is None or usuario.deleted_at is not None or not usuario.activo:
        await _revocar_familia(session, token.familia)
        await session.commit()
        raise NoAutenticado("Sesión inválida", codigo="refresh_invalido")

    token.revocado_at = ahora_utc()
    resultado = await _emitir(session, usuario, token.familia, ip, user_agent)
    await session.commit()
    return resultado


async def logout(session: AsyncSession, refresh: str | None) -> None:
    if not refresh:
        return
    token = await session.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh)))
    if token is not None:
        await _revocar_familia(session, token.familia)
        await session.commit()


async def _cerrar_todas_las_sesiones(session: AsyncSession, usuario: Usuario) -> None:
    usuario.token_version += 1
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.usuario_id == usuario.id, RefreshToken.revocado_at.is_(None))
        .values(revocado_at=ahora_utc())
    )


async def cambiar_password(session: AsyncSession, principal: Principal, actual: str, nueva: str) -> None:
    usuario = await obtener_usuario(session, principal.usuario_id)
    if not verificar_password(usuario.password_hash, actual):
        raise ReglaNegocio("La contraseña actual no es correcta", codigo="password_incorrecta")
    if actual == nueva:
        raise ReglaNegocio("La nueva contraseña debe ser distinta de la actual")
    usuario.password_hash = hash_password(nueva)
    usuario.debe_cambiar_password = False
    await _cerrar_todas_las_sesiones(session, usuario)
    await session.commit()


# ---------- administración de usuarios ----------


def usuario_a_out(usuario: Usuario) -> schemas.UsuarioOut:
    return schemas.UsuarioOut(
        id=usuario.id,
        email=usuario.email,
        nombre=usuario.nombre,
        colaborador_id=usuario.colaborador_id,
        activo=usuario.activo,
        debe_cambiar_password=usuario.debe_cambiar_password,
        ultimo_acceso=usuario.ultimo_acceso,
        bloqueado_hasta=usuario.bloqueado_hasta,
        roles=[
            schemas.AsignacionRolOut(rol=a.rol.codigo, alcance=a.alcance, alcance_ref_id=a.alcance_ref_id)
            for a in usuario.asignaciones
        ],
        version=usuario.version,
    )


async def listar_usuarios(
    session: AsyncSession, pagina: ParamsPagina, buscar: str | None
) -> Pagina[schemas.UsuarioOut]:
    consulta = select(Usuario)
    if buscar:
        patron = f"%{buscar.lower()}%"
        consulta = consulta.where(func.lower(Usuario.nombre).like(patron) | Usuario.email.like(patron))
    total = await session.scalar(select(func.count()).select_from(consulta.subquery()))
    filas = await session.scalars(
        consulta.order_by(Usuario.nombre).offset(pagina.offset).limit(pagina.tamano)
    )
    return Pagina(
        items=[usuario_a_out(u) for u in filas],
        total=total or 0,
        pagina=pagina.pagina,
        tamano=pagina.tamano,
    )


async def _asignaciones(
    session: AsyncSession, entrada: list[schemas.AsignacionRolIn]
) -> list[tuple[Rol, Alcance, uuid.UUID | None]]:
    codigos = {a.rol for a in entrada}
    if len(codigos) != len(entrada):
        raise ReglaNegocio("Un rol no puede asignarse dos veces al mismo usuario")
    roles = {r.codigo: r for r in await session.scalars(select(Rol).where(Rol.codigo.in_(codigos)))}
    faltantes = codigos - roles.keys()
    if faltantes:
        raise ReglaNegocio("Roles inexistentes", detalle=sorted(faltantes))
    resultado = []
    for a in entrada:
        alcance = a.alcance or roles[a.rol].alcance_por_defecto
        if alcance in (Alcance.SEDE, Alcance.AREA) and a.alcance_ref_id is None:
            raise ReglaNegocio(f"El alcance '{alcance}' requiere indicar la sede o el área (alcance_ref_id)")
        resultado.append((roles[a.rol], alcance, a.alcance_ref_id))
    return resultado


async def crear_usuario(session: AsyncSession, datos: schemas.UsuarioCrear) -> schemas.UsuarioOut:
    if await _usuario_por_email(session, datos.email):
        raise Conflicto("Ya existe un usuario con ese correo")
    asignaciones = await _asignaciones(session, datos.roles)
    usuario = Usuario(
        email=datos.email.lower(),
        nombre=datos.nombre,
        password_hash=hash_password(datos.password),
        colaborador_id=datos.colaborador_id,
        debe_cambiar_password=True,
        activo=True,
        intentos_fallidos=0,
        token_version=1,
        asignaciones=[UsuarioRol(rol=r, alcance=al, alcance_ref_id=ref) for r, al, ref in asignaciones],
    )
    session.add(usuario)
    await session.commit()
    return usuario_a_out(usuario)


async def _admins_activos(session: AsyncSession, excluir: uuid.UUID) -> int:
    consulta = (
        select(func.count(func.distinct(Usuario.id)))
        .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .join(Rol, Rol.id == UsuarioRol.rol_id)
        .where(Rol.codigo == "ADMIN_TH", Usuario.activo.is_(True), Usuario.id != excluir)
    )
    return await session.scalar(consulta) or 0


async def actualizar_usuario(
    session: AsyncSession, principal: Principal, usuario_id: uuid.UUID, datos: schemas.UsuarioActualizar
) -> schemas.UsuarioOut:
    usuario = await obtener_usuario(session, usuario_id)
    if datos.nombre is not None:
        usuario.nombre = datos.nombre
    if "colaborador_id" in datos.model_fields_set:
        usuario.colaborador_id = datos.colaborador_id
    if datos.activo is not None and datos.activo != usuario.activo:
        if not datos.activo:
            if usuario.id == principal.usuario_id:
                raise ReglaNegocio("No puede desactivar su propio usuario")
            if await _admins_activos(session, usuario.id) == 0:
                raise ReglaNegocio("Debe quedar al menos un ADMIN_TH activo")
            await _cerrar_todas_las_sesiones(session, usuario)
        usuario.activo = datos.activo
    await session.commit()
    return usuario_a_out(usuario)


async def reemplazar_roles(
    session: AsyncSession,
    principal: Principal,
    usuario_id: uuid.UUID,
    entrada: list[schemas.AsignacionRolIn],
) -> schemas.UsuarioOut:
    usuario = await obtener_usuario(session, usuario_id)
    nuevas = await _asignaciones(session, entrada)
    if "ADMIN_TH" not in {r.codigo for r, _, _ in nuevas} and await _admins_activos(session, usuario.id) == 0:
        raise ReglaNegocio("Debe quedar al menos un ADMIN_TH activo")

    actuales = {a.rol.codigo: a for a in usuario.asignaciones}
    deseadas = {r.codigo: (r, al, ref) for r, al, ref in nuevas}
    for codigo, asignacion in actuales.items():
        if codigo not in deseadas:
            usuario.asignaciones.remove(asignacion)
            await session.delete(asignacion)  # explícito para que quede en auditoría
    for codigo, (rol, alcance, ref) in deseadas.items():
        if codigo in actuales:
            actuales[codigo].alcance = alcance
            actuales[codigo].alcance_ref_id = ref
        else:
            usuario.asignaciones.append(UsuarioRol(rol=rol, alcance=alcance, alcance_ref_id=ref))
    await session.commit()
    return usuario_a_out(usuario)


async def listar_roles(session: AsyncSession) -> list[schemas.RolOut]:
    roles = await session.scalars(select(Rol).order_by(Rol.codigo))
    return [
        schemas.RolOut(
            codigo=r.codigo,
            nombre=r.nombre,
            alcance_por_defecto=r.alcance_por_defecto,
            es_sistema=r.es_sistema,
            permisos=sorted(p.codigo for p in r.permisos),
        )
        for r in roles
    ]


async def listar_auditoria(
    session: AsyncSession, pagina: ParamsPagina, tabla: str | None, registro_id: uuid.UUID | None
) -> Pagina[schemas.CambioOut]:
    consulta = select(Cambio)
    if tabla:
        consulta = consulta.where(Cambio.tabla == tabla)
    if registro_id:
        consulta = consulta.where(Cambio.registro_id == registro_id)
    total = await session.scalar(select(func.count()).select_from(consulta.subquery()))
    filas = await session.scalars(
        consulta.order_by(Cambio.ocurrido_at.desc()).offset(pagina.offset).limit(pagina.tamano)
    )
    return Pagina(
        items=[schemas.CambioOut.model_validate(c) for c in filas],
        total=total or 0,
        pagina=pagina.pagina,
        tamano=pagina.tamano,
    )
