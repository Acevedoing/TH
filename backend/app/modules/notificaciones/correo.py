"""Envío del resumen de alertas por SMTP (biblioteca estándar, en un hilo para no bloquear)."""

import asyncio
import smtplib
from email.message import EmailMessage

from app.core.config import Settings, get_settings
from app.modules.notificaciones.service import Enviar


def remitente_smtp(settings: Settings | None = None) -> Enviar | None:
    """Función de envío según la configuración, o None si no hay SMTP configurado."""
    cfg = settings or get_settings()
    if not cfg.smtp_host:
        return None

    def _enviar(destinatario: str, asunto: str, cuerpo: str) -> None:
        mensaje = EmailMessage()
        mensaje["From"] = cfg.smtp_remitente
        mensaje["To"] = destinatario
        mensaje["Subject"] = asunto
        mensaje.set_content(cuerpo)
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_puerto, timeout=30) as smtp:
            if cfg.smtp_tls:
                smtp.starttls()
            if cfg.smtp_usuario and cfg.smtp_password:
                smtp.login(cfg.smtp_usuario, cfg.smtp_password.get_secret_value())
            smtp.send_message(mensaje)

    async def enviar(destinatario: str, asunto: str, cuerpo: str) -> None:
        await asyncio.to_thread(_enviar, destinatario, asunto, cuerpo)

    return enviar
