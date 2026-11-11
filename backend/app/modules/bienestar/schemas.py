import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.bienestar.models import EstadoActividad, TipoActividad, TipoBeneficio


class PlanIn(BaseModel):
    empresa_id: uuid.UUID
    anio: int = Field(ge=2000, le=2100)
    presupuesto_total: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    objetivo: str | None = Field(default=None, max_length=2000)


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID
    anio: int
    presupuesto_total: Decimal
    objetivo: str | None
    presupuesto_programado: Decimal = Decimal(0)
    costo_ejecutado: Decimal = Decimal(0)
    actividades: int = 0
    realizadas: int = 0
    participaciones: int = 0  # asistencias a actividades realizadas
    cobertura_pct: Decimal | None = None  # colaboradores activos que participaron al menos una vez


class ActividadIn(BaseModel):
    plan_id: uuid.UUID
    nombre: str = Field(min_length=3, max_length=200)
    tipo: TipoActividad
    aliado: str | None = Field(default=None, max_length=150)
    fecha_programada: date
    presupuesto: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    incluye_familia: bool = False
    descripcion: str | None = Field(default=None, max_length=2000)


class ActividadActualizar(BaseModel):
    estado: EstadoActividad
    costo_real: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class ActividadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    plan_id: uuid.UUID
    nombre: str
    tipo: TipoActividad
    aliado: str | None
    fecha_programada: date
    presupuesto: Decimal
    costo_real: Decimal | None
    incluye_familia: bool
    estado: EstadoActividad
    descripcion: str | None
    aplicacion_encuesta_id: uuid.UUID | None
    asistentes: int = 0
    acompanantes: int = 0


class AsistenciaIn(BaseModel):
    colaborador_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    acompanantes: int = Field(default=0, ge=0, le=20)


class AsistenteOut(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    acompanantes: int


class SatisfaccionIn(BaseModel):
    dias: int = Field(default=7, ge=1, le=30)


class BeneficioIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=150)
    tipo: TipoBeneficio
    constituye_salario: bool = False
    valor: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    descripcion: str | None = Field(default=None, max_length=2000)


class BeneficioOut(BeneficioIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class OtorgarIn(BaseModel):
    beneficio_id: uuid.UUID
    colaborador_id: uuid.UUID
    fecha: date
    valor: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    motivo: str = Field(min_length=3, max_length=300)
    genera_novedad_prenomina: bool = False


class OtorgadoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    beneficio_id: uuid.UUID
    beneficio_nombre: str = ""
    tipo: TipoBeneficio | None = None
    constituye_salario: bool = False
    colaborador_id: uuid.UUID
    colaborador_nombre: str = ""
    fecha: date
    valor: Decimal | None
    motivo: str
    genera_novedad_prenomina: bool
    anulado: bool
