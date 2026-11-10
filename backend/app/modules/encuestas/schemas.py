import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.encuestas.models import EstadoAplicacion, TipoEncuesta


class PreguntaIn(BaseModel):
    id: str = Field(min_length=1, max_length=20, pattern=r"^[a-z0-9_]+$")
    texto: str = Field(min_length=3, max_length=500)
    tipo: Literal["likert5", "enps", "seleccion_unica", "seleccion_multiple", "abierta"]
    opciones: list[str] | None = None
    dimension: str | None = Field(default=None, max_length=60)
    obligatoria: bool = True


class EncuestaIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=3, max_length=200)
    tipo: TipoEncuesta
    anonima: bool
    descripcion: str | None = None
    preguntas: list[PreguntaIn] = Field(min_length=1)


class EncuestaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    nombre: str
    tipo: TipoEncuesta
    anonima: bool
    descripcion: str | None
    preguntas: list[dict]


class LanzarIn(BaseModel):
    desde: date
    hasta: date
    area_ids: list[uuid.UUID] = []
    sede_ids: list[uuid.UUID] = []
    colaborador_ids: list[uuid.UUID] = []
    umbral_minimo_reporte: int = Field(default=5, ge=3, le=50)

    @model_validator(mode="after")
    def _fechas(self) -> "LanzarIn":
        if self.hasta < self.desde:
            raise ValueError("La fecha de cierre es anterior a la de apertura")
        return self


class AplicacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    encuesta_id: uuid.UUID
    encuesta_nombre: str | None = None
    tipo: TipoEncuesta | None = None
    desde: date
    hasta: date
    estado: EstadoAplicacion
    anonima: bool
    umbral_minimo_reporte: int
    invitados: int = 0
    respondieron: int = 0


class EncuestaPendiente(BaseModel):
    aplicacion_id: uuid.UUID
    nombre: str
    descripcion: str | None
    anonima: bool
    hasta: date
    preguntas: list[dict]


class ResponderIn(BaseModel):
    respuestas: dict[str, int | str | list[str]]


class AgregadoOut(BaseModel):
    pregunta_id: str
    texto: str
    tipo: str
    dimension: str | None
    n: int
    promedio: Decimal | None = None
    favorable: Decimal | None = None
    enps: Decimal | None = None
    distribucion: dict | None = None
    textos: list[str] | None = None


class GrupoResultado(BaseModel):
    segmento: str
    n: int
    suprimido: bool
    preguntas: list[AgregadoOut] = []


class Resultados(BaseModel):
    aplicacion: AplicacionOut
    tasa_respuesta: Decimal | None
    publicadas: int
    en_espera: int  # respuestas anónimas aún no publicadas (lote incompleto)
    segmentado_por: str | None
    grupos: list[GrupoResultado]
    aviso: str | None = None


class RespuestaIdentificadaOut(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    fecha: date
    respuestas: dict
