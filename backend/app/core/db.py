from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import MetaData, event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import StaticPool

CONVENCION_NOMBRES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENCION_NOMBRES)


def esquemas() -> set[str]:
    return {t.schema for t in Base.metadata.tables.values() if t.schema}


class BaseDatos:
    def __init__(self) -> None:
        self.engine: AsyncEngine | None = None
        self.sessionmaker: async_sessionmaker[AsyncSession] | None = None

    @property
    def configurada(self) -> bool:
        return self.engine is not None

    def configurar(self, url: str) -> None:
        import app.models  # noqa: F401  registra todas las tablas antes de calcular esquemas

        opciones: dict = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            # SQLite (solo pruebas) no tiene esquemas: se aplanan.
            opciones["execution_options"] = {"schema_translate_map": dict.fromkeys(esquemas())}
            if ":memory:" in url:
                opciones["poolclass"] = StaticPool
            self.engine = create_async_engine(url, **opciones)
            event.listen(self.engine.sync_engine, "connect", _sqlite_fk_on)
        else:
            self.engine = create_async_engine(url, **opciones)
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    async def cerrar(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()
        self.engine = None
        self.sessionmaker = None


def _sqlite_fk_on(dbapi_conn, _) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


db = BaseDatos()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    if db.sessionmaker is None:
        raise RuntimeError("Base de datos no configurada")
    async with db.sessionmaker() as session:
        # La auditoría lee usuario e IP desde session.info (ver app/core/audit.py).
        session.info["ip"] = request.client.host if request.client else None
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def usuario_de_sesion(session: Session | AsyncSession):
    return session.info.get("usuario_id")
