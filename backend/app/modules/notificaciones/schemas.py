import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.modules.notificaciones.models import Severidad


class NotificacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID | None
    tipo: str
    severidad: Severidad
    titulo: str
    mensaje: str
    enlace: str | None
    fecha_ref: date | None
    created_at: datetime
    leida_at: datetime | None


class Bandeja(BaseModel):
    no_leidas: int
    items: list[NotificacionOut]


class ResumenGeneracion(BaseModel):
    alertas: int
    creadas: int
    por_tipo: dict[str, int]
    errores: dict[str, str]


class EjecucionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    iniciada_at: datetime
    terminada_at: datetime | None
    origen: str
    creadas: int
    correos: int
    detalle: dict
    error: str | None
