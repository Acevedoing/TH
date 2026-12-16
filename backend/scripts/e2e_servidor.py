"""Servidor de las pruebas de punta a punta: base SQLite nueva con los datos de demostración y la API.

Uso (lo arranca Playwright): python -m scripts.e2e_servidor [puerto]
Cada ejecución borra y recrea backend/.env.e2e, backend/dev_e2e.db y backend/archivos_e2e: las pruebas
parten siempre del mismo estado y nunca tocan la base de demostración (backend/.env, dev.db).
"""

import asyncio
import os
import shutil
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ENV = BACKEND / ".env.e2e"
os.environ["TH_ARCHIVO_ENV"] = str(ENV)  # antes de importar la configuración de la app

for ruta in (ENV, BACKEND / "dev_e2e.db"):
    ruta.unlink(missing_ok=True)
shutil.rmtree(BACKEND / "archivos_e2e", ignore_errors=True)


async def _admin_sin_cambio_obligatorio() -> None:
    """El primer administrador debe cambiar su contraseña al entrar (eso lo prueban las pruebas del
    backend); aquí se omite para que los escenarios lleguen a lo que prueban."""
    from sqlalchemy import update

    from app.core.config import get_settings
    from app.core.db import db
    from app.modules.seguridad.models import Usuario

    db.configurar(get_settings().database_url)
    async with db.sessionmaker() as session:
        await session.execute(update(Usuario).values(debe_cambiar_password=False))
        await session.commit()
    await db.cerrar()


def main() -> None:
    import uvicorn

    from scripts import dev_sqlite

    asyncio.run(dev_sqlite.main())
    asyncio.run(_admin_sin_cambio_obligatorio())
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8100
    uvicorn.run("app.main:app", host="127.0.0.1", port=puerto, log_level="warning")


if __name__ == "__main__":
    main()
