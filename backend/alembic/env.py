import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

import app.models  # noqa: F401  registra las tablas
from app.core.config import get_settings
from app.core.db import Base, esquemas

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
URL = get_settings().database_url
ESQUEMAS = esquemas()


def _incluir(nombre: str | None, tipo: str, _padres: dict) -> bool:
    """Al comparar modelos y base solo se miran los esquemas de la aplicación; la tabla de control de
    Alembic (`public.alembic_version`) no es un modelo y no debe proponerse como tabla «eliminada»."""
    if tipo == "schema":
        return nombre in ESQUEMAS
    if tipo == "table":
        return nombre != "alembic_version"
    return True


def _configurar(**kwargs) -> None:
    context.configure(
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=_incluir,
        compare_type=True,
        version_table_schema="public",
        **kwargs,
    )


def run_migrations_offline() -> None:
    _configurar(url=URL, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def _ejecutar(conexion) -> None:
    _configurar(connection=conexion)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(URL)
    async with engine.connect() as conexion:
        await conexion.run_sync(_ejecutar)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
