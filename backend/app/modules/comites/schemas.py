import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.comites.models import Calidad, EstadoCaso, EstadoEleccion, Representacion, TipoComite


class ComiteIn(BaseModel):
    empresa_id: uuid.UUID
    tipo: TipoComite
    nombre: str | None = Field(default=None, max_length=150)
    periodo_desde: date


class Conformacion(BaseModel):
    trabajadores: int
    por_parte: int | None  # None: el tipo de comité no tiene conformación legal
    norma: str | None
    actual: dict[str, dict[str, int]]  # representacion -> calidad -> número
    faltantes: list[str]
    completo: bool


class MiembroOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str = ""
    representacion: Representacion
    calidad: Calidad
    cargo_comite: str | None
    desde: date
    hasta: date | None


class ComiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID
    tipo: TipoComite
    nombre: str
    periodo_desde: date
    periodo_hasta: date
    vigente: bool = True
    ultima_reunion: date | None = None
    reunion_cada_dias: int | None = None
    reunion_atrasada: bool = False
    conformacion: Conformacion | None = None
    miembros: list[MiembroOut] = []


class MiembroIn(BaseModel):
    colaborador_id: uuid.UUID
    representacion: Representacion
    calidad: Calidad
    cargo_comite: str | None = Field(default=None, max_length=30)
    desde: date


class RetiroIn(BaseModel):
    hasta: date


# ---------- elecciones ----------


class EleccionIn(BaseModel):
    fecha_convocatoria: date
    votacion_desde: date
    votacion_hasta: date

    @model_validator(mode="after")
    def _fechas(self) -> "EleccionIn":
        if not self.fecha_convocatoria <= self.votacion_desde <= self.votacion_hasta:
            raise ValueError("Fechas inconsistentes: convocatoria ≤ inicio de votación ≤ cierre")
        return self


class CandidatoOut(BaseModel):
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    votos: int | None  # solo después del escrutinio


class EleccionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    comite_id: uuid.UUID
    fecha_convocatoria: date
    votacion_desde: date
    votacion_hasta: date
    estado: EstadoEleccion
    votantes: int = 0
    candidatos: list[CandidatoOut] = []
    resultado: dict | None


class CandidatoIn(BaseModel):
    colaborador_id: uuid.UUID


class VotoIn(BaseModel):
    candidato_id: uuid.UUID | None = None  # None = voto en blanco


class MiEleccion(BaseModel):
    eleccion_id: uuid.UUID
    comite_nombre: str
    votacion_hasta: date
    ya_voto: bool
    candidatos: list[CandidatoOut]


# ---------- reuniones ----------


class CompromisoIn(BaseModel):
    descripcion: str = Field(min_length=3, max_length=500)
    responsable_id: uuid.UUID | None = None
    fecha_compromiso: date


class ReunionIn(BaseModel):
    fecha: date
    extraordinaria: bool = False
    asistentes: list[uuid.UUID] = Field(default_factory=list)  # ids de miembros
    acta: str = Field(min_length=10, max_length=20000)
    compromisos: list[CompromisoIn] = Field(default_factory=list, max_length=30)


class CompromisoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    reunion_id: uuid.UUID
    descripcion: str
    responsable_id: uuid.UUID | None
    responsable_nombre: str | None = None
    fecha_compromiso: date
    cumplido_el: date | None
    evidencia: str | None


class ReunionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    comite_id: uuid.UUID
    fecha: date
    extraordinaria: bool
    asistentes: list
    quorum: bool
    acta: str
    compromisos: list[CompromisoOut] = []


class CumplirIn(BaseModel):
    cumplido_el: date
    evidencia: str = Field(min_length=3, max_length=2000)


# ---------- convivencia ----------


class CasoIn(BaseModel):
    comite_id: uuid.UUID
    fecha_recepcion: date
    descripcion: str = Field(min_length=10, max_length=20000)
    partes: str = Field(min_length=3, max_length=2000)


class ActuacionIn(BaseModel):
    estado: EstadoCaso
    actuacion: str = Field(min_length=5, max_length=10000)
    fecha: date


class CasoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    comite_id: uuid.UUID
    radicado: str
    fecha_recepcion: date
    estado: EstadoCaso
    descripcion: str
    partes: str
    actuaciones: str | None
    fecha_cierre: date | None
