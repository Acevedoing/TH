"""Notificaciones generadas por el worker de alertas (esquema `notificacion`)."""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.ids import uuid7
from app.shared.models import AuditMixin
from app.shared.types import FechaHoraUTC, JSONVariante, ahora_utc


class Severidad(StrEnum):
    INFO = "info"
    AVISO = "aviso"
    URGENTE = "urgente"


class Notificacion(AuditMixin, Base):
    """Una alerta para un usuario. `clave` evita duplicados: el worker puede correr varias veces al día."""

    __tablename__ = "notificacion"
    __table_args__ = (UniqueConstraint("usuario_id", "clave"), {"schema": "notificacion"})
    # Leer o enviar por correo no son cambios de negocio: no se auditan.
    __audit_ignorar__ = frozenset({"leida_at", "correo_enviado_at"})

    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seguridad.usuario.id"), index=True)
    empresa_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.empresa.id"))
    tipo: Mapped[str] = mapped_column(String(40))
    clave: Mapped[str] = mapped_column(String(200))
    severidad: Mapped[Severidad] = mapped_column(
        Enum(Severidad, native_enum=False, length=10, values_callable=lambda e: [m.value for m in e])
    )
    titulo: Mapped[str] = mapped_column(String(200))
    mensaje: Mapped[str] = mapped_column(Text)
    enlace: Mapped[str | None] = mapped_column(String(300))
    fecha_ref: Mapped[date | None] = mapped_column(Date)
    leida_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    correo_enviado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)


class EjecucionAlertas(Base):
    """Bitácora operativa de cada corrida del worker (no es un dato de negocio)."""

    __tablename__ = "ejecucion_alertas"
    __table_args__ = {"schema": "notificacion"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    iniciada_at: Mapped[datetime] = mapped_column(FechaHoraUTC, default=ahora_utc)
    terminada_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    origen: Mapped[str] = mapped_column(String(20))  # programada | manual
    creadas: Mapped[int] = mapped_column(Integer, default=0)
    correos: Mapped[int] = mapped_column(Integer, default=0)
    detalle: Mapped[dict] = mapped_column(JSONVariante, default=dict)  # alertas por tipo y omisiones
    error: Mapped[str | None] = mapped_column(Text)
