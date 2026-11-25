import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ValorIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=80)
    descripcion: str | None = Field(default=None, max_length=500)
    orden: int = 0


class ValorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    descripcion: str | None
    orden: int


class ReconocimientoIn(BaseModel):
    para_id: uuid.UUID
    valor_id: uuid.UUID | None = None
    mensaje: str = Field(min_length=10, max_length=1000)


class ReconocimientoOut(BaseModel):
    id: uuid.UUID
    de_id: uuid.UUID
    de_nombre: str
    para_id: uuid.UUID
    para_nombre: str
    valor: str | None
    mensaje: str
    fecha: date
    aplausos: int
    aplaudido: bool
    oculto: bool


class OcultarIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=500)


class Aplausos(BaseModel):
    aplausos: int
    aplaudido: bool


class ResumenReconocimientos(BaseModel):
    total: int
    personas_reconocidas: int
    personas_que_reconocen: int
    por_valor: dict[str, int]


class ComunicadoIn(BaseModel):
    empresa_id: uuid.UUID
    titulo: str = Field(min_length=5, max_length=200)
    cuerpo: str = Field(min_length=10, max_length=20000)
    categoria: str = Field(default="general", pattern=r"^(general|politica|sst|bienestar|urgente)$")
    area_id: uuid.UUID | None = None
    sede_id: uuid.UUID | None = None
    requiere_confirmacion: bool = False
    publicado_el: date | None = None  # por defecto, hoy
    vence_el: date | None = None
    fijado: bool = False

    @model_validator(mode="after")
    def _fechas(self) -> "ComunicadoIn":
        if self.vence_el and self.publicado_el and self.vence_el < self.publicado_el:
            raise ValueError("La fecha de vencimiento debe ser posterior a la de publicación")
        return self


class ComunicadoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    titulo: str
    cuerpo: str
    categoria: str
    area_id: uuid.UUID | None
    sede_id: uuid.UUID | None
    requiere_confirmacion: bool
    publicado_el: date
    vence_el: date | None
    fijado: bool
    # Para el lector
    leido_at: datetime | None = None
    confirmado_at: datetime | None = None
    # Para gestión
    audiencia: int | None = None
    leidos: int | None = None
    confirmados: int | None = None


class PendienteLectura(BaseModel):
    colaborador_id: uuid.UUID
    nombre: str
    leido: bool


class Celebracion(BaseModel):
    colaborador_id: uuid.UUID
    nombre: str
    cargo: str | None
    fecha: date
    anios: int
