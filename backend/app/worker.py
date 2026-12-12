"""Worker de alertas: proceso separado del API.

    python -m app.worker            # corre todos los días a ALERTAS_HORA (hora de Bogotá)
    python -m app.worker --una-vez  # una sola corrida (p. ej. desde cron o el programador de tareas)

Es idempotente: si corre dos veces el mismo día no duplica notificaciones. Con SMTP configurado envía
a cada usuario un resumen de sus alertas de aviso y urgentes.
"""

import argparse
import asyncio
import logging
import signal
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from app import models  # noqa: F401 — registra todos los modelos
from app.core.config import get_settings
from app.core.db import db
from app.modules.notificaciones import service
from app.modules.notificaciones.correo import remitente_smtp
from app.modules.seleccion import service as seleccion

log = logging.getLogger("alertas")


def proxima_corrida(ahora: datetime, hora: time) -> datetime:
    """Siguiente instante (con zona) en que toca correr."""
    candidata = ahora.replace(hour=hora.hour, minute=hora.minute, second=0, microsecond=0)
    return candidata if candidata > ahora else candidata + timedelta(days=1)


async def una_corrida(origen: str = "programada") -> None:
    settings = get_settings()
    hoy = datetime.now(ZoneInfo(settings.zona_horaria)).date()
    async with db.sessionmaker() as session:
        e = await service.ejecutar(session, hoy, origen, remitente_smtp(settings))
        depurados = await seleccion.depurar(session, hoy)  # habeas data de candidatos no contratados
    if depurados:
        log.info("Selección: %s candidatos depurados por vencer su plazo de conservación", depurados)
    if e.error:
        log.error("Corrida de alertas con error: %s", e.error)
    else:
        log.info("Corrida de alertas: %s notificaciones nuevas, %s correos", e.creadas, e.correos)


async def bucle(parar: asyncio.Event) -> None:
    settings = get_settings()
    zona = ZoneInfo(settings.zona_horaria)
    hora = time.fromisoformat(settings.alertas_hora)
    while not parar.is_set():
        siguiente = proxima_corrida(datetime.now(zona), hora)
        espera = (siguiente - datetime.now(zona)).total_seconds()
        log.info("Próxima corrida de alertas: %s", siguiente.isoformat(timespec="minutes"))
        try:
            await asyncio.wait_for(parar.wait(), timeout=espera)
        except TimeoutError:
            await una_corrida()


async def main(una_vez: bool) -> None:
    settings = get_settings()
    db.configurar(settings.database_url)
    try:
        if una_vez:
            await una_corrida("manual")
            return
        parar = asyncio.Event()
        for senal in (signal.SIGINT, signal.SIGTERM):
            try:
                asyncio.get_running_loop().add_signal_handler(senal, parar.set)
            except NotImplementedError:  # Windows: Ctrl+C llega como KeyboardInterrupt
                pass
        await bucle(parar)
    finally:
        await db.cerrar()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    argumentos = argparse.ArgumentParser(description="Worker de alertas de Talento Humano")
    argumentos.add_argument("--una-vez", action="store_true", help="Ejecuta una sola corrida y termina")
    try:
        asyncio.run(main(argumentos.parse_args().una_vez))
    except KeyboardInterrupt:
        pass
