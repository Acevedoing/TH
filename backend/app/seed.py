"""Carga idempotente de datos base: `python -m app.seed`.

- Sincroniza permisos y roles del sistema con app/modules/seguridad/permisos.py.
- Carga parámetros legales y SMLMV iniciales si el código aún no existe.
- Genera festivos del año anterior al actual hasta 4 años adelante.
- Crea el primer ADMIN_TH con ADMIN_EMAIL / ADMIN_PASSWORD si no hay usuarios.
"""

import asyncio
import os
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import db
from app.core.rbac import Alcance
from app.core.security import hash_password
from app.modules.documentos.models import TipoDocumento
from app.modules.documentos.semilla import TIPOS_DOCUMENTO
from app.modules.parametros import semilla
from app.modules.parametros import service as parametros_service
from app.modules.parametros.models import ParametroLegal, Smlmv
from app.modules.seguridad.models import Permiso, Rol, Usuario, UsuarioRol
from app.modules.seguridad.permisos import PERMISOS, ROLES
from app.modules.tiempos.models import TipoNovedad
from app.modules.tiempos.semilla import TIPOS_NOVEDAD


async def sembrar_seguridad(session: AsyncSession) -> None:
    permisos = {p.codigo: p for p in await session.scalars(select(Permiso))}
    for codigo, (modulo, descripcion) in PERMISOS.items():
        if codigo in permisos:
            permisos[codigo].modulo, permisos[codigo].descripcion = modulo, descripcion
        else:
            permisos[codigo] = Permiso(codigo=codigo, modulo=modulo, descripcion=descripcion)
            session.add(permisos[codigo])

    roles = {r.codigo: r for r in await session.scalars(select(Rol))}
    for codigo, (nombre, alcance, lista) in ROLES.items():
        rol = roles.get(codigo) or Rol(codigo=codigo)
        rol.nombre, rol.alcance_por_defecto, rol.es_sistema = nombre, alcance, True
        rol.permisos = [permisos[p] for p in lista]
        session.add(rol)
    await session.commit()


async def sembrar_parametros(session: AsyncSession) -> None:
    existentes = set(await session.scalars(select(ParametroLegal.codigo).distinct()))
    for codigo, valor, unidad, desde, hasta, norma, obs in semilla.PARAMETROS:
        if codigo.value in existentes:
            continue
        session.add(
            ParametroLegal(
                codigo=codigo.value,
                valor=valor if isinstance(valor, Decimal) else None,
                valor_texto=valor if isinstance(valor, str) else None,
                unidad=unidad,
                vigente_desde=desde,
                vigente_hasta=hasta,
                norma_fuente=norma,
                observacion=obs,
            )
        )
    anios = set(await session.scalars(select(Smlmv.anio)))
    for anio, valor, auxilio, decreto in semilla.SMLMV:
        if anio not in anios:
            session.add(Smlmv(anio=anio, valor=valor, auxilio_transporte=auxilio, decreto=decreto))
    await session.commit()

    hoy = date.today().year
    for anio in range(hoy - 1, hoy + 5):
        await parametros_service.generar_festivos(session, anio)


async def sembrar_tiempos(session: AsyncSession) -> None:
    existentes = set(await session.scalars(select(TipoNovedad.codigo)))
    for codigo, nombre, categoria, remunerada, unidad, parametro, soporte, norma in TIPOS_NOVEDAD:
        if codigo in existentes:
            continue
        session.add(
            TipoNovedad(
                codigo=codigo,
                nombre=nombre,
                categoria=categoria,
                remunerada=remunerada,
                unidad=unidad,
                parametro_dias_max=parametro.value if parametro else None,
                requiere_soporte=soporte,
                norma=norma,
                codigo_exportacion=codigo,
                activo=True,
            )
        )
    await session.commit()


async def sembrar_documentos(session: AsyncSession) -> None:
    existentes = set(await session.scalars(select(TipoDocumento.codigo)))
    for codigo, nombre, categoria, sensible, vence, titular in TIPOS_DOCUMENTO:
        if codigo not in existentes:
            session.add(
                TipoDocumento(
                    codigo=codigo,
                    nombre=nombre,
                    categoria=categoria,
                    es_sensible=sensible,
                    controla_vencimiento=vence,
                    titular_puede_cargar=titular,
                )
            )
    await session.commit()


async def crear_admin_inicial(
    session: AsyncSession, email: str, password: str, nombre: str
) -> Usuario | None:
    if await session.scalar(select(func.count()).select_from(Usuario)):
        return None
    rol = await session.scalar(select(Rol).where(Rol.codigo == "ADMIN_TH"))
    usuario = Usuario(
        email=email.lower(),
        nombre=nombre,
        password_hash=hash_password(password),
        activo=True,
        debe_cambiar_password=True,
        intentos_fallidos=0,
        token_version=1,
        asignaciones=[UsuarioRol(rol=rol, alcance=Alcance.EMPRESA)],
    )
    session.add(usuario)
    await session.commit()
    return usuario


async def main() -> None:
    db.configurar(get_settings().database_url)
    if db.sessionmaker is None:
        raise RuntimeError("Base de datos no configurada")
    async with db.sessionmaker() as session:
        await sembrar_seguridad(session)
        await sembrar_parametros(session)
        await sembrar_tiempos(session)
        await sembrar_documentos(session)
        email, password = os.environ.get("ADMIN_EMAIL"), os.environ.get("ADMIN_PASSWORD")
        if email and password:
            if await crear_admin_inicial(session, email, password, "Administrador TH"):
                print(f"Usuario ADMIN_TH creado: {email} (deberá cambiar la contraseña)")
        elif not await session.scalar(select(func.count()).select_from(Usuario)):
            print("No hay usuarios. Defina ADMIN_EMAIL y ADMIN_PASSWORD y ejecute de nuevo.")
    await db.cerrar()
    print("Semilla aplicada.")


if __name__ == "__main__":
    asyncio.run(main())
