import base64
import os
import tempfile

# Configuración de pruebas: debe definirse antes de importar la app.
os.environ.update(
    {
        "APP_ENV": "pruebas",
        "DATABASE_URL": "postgresql+asyncpg://pruebas:pruebas@localhost:5432/pruebas",
        "JWT_SECRET": "secreto-de-pruebas-con-mas-de-32-caracteres",
        "DATA_ENCRYPTION_KEYS": "1:"
        + base64.b64encode(b"k" * 32).decode()
        + ",2:"
        + base64.b64encode(b"n" * 32).decode(),
        "DATA_ENCRYPTION_KEY_ACTIVA": "2",
        "DATA_HASH_KEY": "llave-hash-de-pruebas",
        "COOKIE_SECURE": "false",
        "ALMACENAMIENTO_DIR": tempfile.mkdtemp(prefix="th-archivos-"),
    }
)

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import column, select, table, text  # noqa: E402

from app.core.db import Base, db, esquemas  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import (  # noqa: E402
    crear_admin_inicial,
    sembrar_documentos,
    sembrar_parametros,
    sembrar_seguridad,
    sembrar_tiempos,
)


def consulta_cruda(conn, esquema_tabla: str, *columnas: str):
    """Consulta los valores tal como quedaron guardados (sin descifrar), para comprobar el cifrado en reposo.
    `table()`/`column()` livianos no aplican tipos: devuelven el texto cifrado. En SQLite los esquemas se aplanan."""
    esquema, nombre = esquema_tabla.split(".")
    esquema = esquema if conn.dialect.name == "postgresql" else None
    return select(*(column(c) for c in columnas)).select_from(table(nombre, schema=esquema))


ADMIN_EMAIL = "admin@empresa.com.co"
ADMIN_PASSWORD = "AdminSeguro2026"


@pytest.fixture
async def base_datos(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'pruebas.db'}"
    db.configurar(url)
    es_postgres = url.startswith("postgresql")
    async with db.engine.begin() as conn:
        if es_postgres:
            for esquema in esquemas():
                await conn.execute(text(f'DROP SCHEMA IF EXISTS "{esquema}" CASCADE'))
                await conn.execute(text(f'CREATE SCHEMA "{esquema}"'))
        await conn.run_sync(Base.metadata.create_all)
    async with db.sessionmaker() as session:
        await sembrar_seguridad(session)
        await sembrar_parametros(session)
        await sembrar_tiempos(session)
        await sembrar_documentos(session)
        await crear_admin_inicial(session, ADMIN_EMAIL, ADMIN_PASSWORD, "Admin Pruebas")
    yield db
    await db.cerrar()


@pytest.fixture
async def cliente(base_datos):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def iniciar_sesion(cliente: AsyncClient, email: str, password: str) -> dict[str, str]:
    r = await cliente.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
async def admin(cliente) -> dict[str, str]:
    return await iniciar_sesion(cliente, ADMIN_EMAIL, ADMIN_PASSWORD)


async def crear_usuario(cliente, admin, email: str, roles: list[dict], password="ClaveSegura123") -> dict:
    r = await cliente.post(
        "/api/v1/usuarios",
        json={
            "email": email,
            "nombre": "Usuario " + email.split("@")[0],
            "password": password,
            "roles": roles,
        },
        headers=admin,
    )
    assert r.status_code == 201, r.text
    return r.json()
