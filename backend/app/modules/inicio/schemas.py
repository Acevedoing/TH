import uuid
from datetime import date

from pydantic import BaseModel


class Pendiente(BaseModel):
    tipo: str  # aprobar_novedad | paz_salvo | firma | encuesta | evaluacion | consolidar | votacion | proceso | periodo_prueba
    grupo: str  # Para mí | Aprobaciones | Gestión
    id: uuid.UUID
    titulo: str
    detalle: str | None = None
    fecha: date | None = None
    urgente: bool = False
    enlace: str
    acciones: list[str] = []  # acciones en línea disponibles (p. ej. aprobar, rechazar)


class Paso(BaseModel):
    clave: str
    titulo: str
    descripcion: str
    hecho: bool
    enlace: str


class EstadoConfiguracion(BaseModel):
    pasos: list[Paso]
    completos: int
    total: int
