import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.sst.models import (
    ConceptoAptitud,
    EstadoActividad,
    EstadoOrden,
    MomentoExamen,
    MotivoEntrega,
    OrigenRestriccion,
    TipoElemento,
)
from app.reglas_legales.sst import NivelRiesgo

# ---------- exámenes ----------


class OrdenIn(BaseModel):
    colaborador_id: uuid.UUID
    momento: MomentoExamen
    examenes: list[str] = Field(min_length=1, max_length=20)
    ips: str | None = Field(default=None, max_length=150)
    fecha_orden: date
    fecha_programada: date | None = None
    observacion: str | None = Field(default=None, max_length=1000)


class ResultadoOut(BaseModel):
    """Sin recomendaciones: son datos de salud y se consultan aparte, con finalidad registrada."""

    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    fecha_realizacion: date
    concepto: ConceptoAptitud
    tiene_recomendaciones: bool = False
    proximo_examen: date | None


class OrdenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str = ""
    cargo_nombre: str | None = None
    momento: MomentoExamen
    examenes: list[str]
    ips: str | None
    fecha_orden: date
    fecha_programada: date | None
    fecha_limite: date | None
    estado: EstadoOrden
    observacion: str | None
    resultado: ResultadoOut | None = None
    vencida: bool = False


class RestriccionNueva(BaseModel):
    descripcion: str = Field(min_length=3, max_length=2000)
    hasta: date | None = None


class ResultadoIn(BaseModel):
    fecha_realizacion: date
    concepto: ConceptoAptitud
    recomendaciones: str | None = Field(default=None, max_length=4000)
    proximo_examen: date | None = None
    restriccion: RestriccionNueva | None = None


class AnularIn(BaseModel):
    observacion: str = Field(min_length=3, max_length=1000)


class Sensible(BaseModel):
    """Lectura de un dato de salud: exige permiso y deja constancia de la finalidad."""

    finalidad: str = Field(min_length=5, max_length=200)


class RecomendacionesOut(BaseModel):
    orden_id: uuid.UUID
    recomendaciones: str | None


class RestriccionIn(BaseModel):
    colaborador_id: uuid.UUID
    origen: OrigenRestriccion
    descripcion: str = Field(min_length=3, max_length=2000)
    desde: date
    hasta: date | None = None
    reubicacion_cargo_id: uuid.UUID | None = None


class RestriccionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str = ""
    origen: OrigenRestriccion
    desde: date
    hasta: date | None
    reubicacion_cargo_nombre: str | None = None
    vigente: bool = True


class RestriccionDetalle(BaseModel):
    id: uuid.UUID
    descripcion: str
    seguimiento: str | None


class SeguimientoIn(BaseModel):
    seguimiento: str = Field(min_length=3, max_length=4000)
    hasta: date | None = None


class PeriodicoProximo(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    proximo_examen: date
    dias: int


class AlertasSst(BaseModel):
    ordenes_vencidas: list[OrdenOut]
    periodicos_proximos: list[PeriodicoProximo]
    restricciones_vigentes: int
    proxima_bateria: date | None


# ---------- dotación y EPP ----------


class ElementoIn(BaseModel):
    empresa_id: uuid.UUID
    tipo: TipoElemento
    nombre: str = Field(min_length=2, max_length=150)
    requiere_talla: bool = False
    vida_util_dias: int | None = Field(default=None, gt=0, le=3650)
    norma_tecnica: str | None = Field(default=None, max_length=120)


class ElementoOut(ElementoIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class MatrizIn(BaseModel):
    cargo_id: uuid.UUID
    elemento_id: uuid.UUID
    cantidad: int = Field(default=1, ge=1, le=20)


class MatrizOut(BaseModel):
    id: uuid.UUID
    cargo_id: uuid.UUID
    cargo_nombre: str
    elemento_id: uuid.UUID
    elemento_nombre: str
    tipo: TipoElemento
    cantidad: int


class EntregaIn(BaseModel):
    colaborador_id: uuid.UUID
    elemento_id: uuid.UUID
    cantidad: int = Field(ge=1, le=50)
    talla: str | None = Field(default=None, max_length=20)
    fecha: date
    motivo: MotivoEntrega
    dotacion_anio: int | None = None
    dotacion_numero: int | None = Field(default=None, ge=1, le=6)
    recibido_conforme: bool = True
    observacion: str | None = Field(default=None, max_length=1000)


class EntregaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str = ""
    elemento_id: uuid.UUID
    elemento_nombre: str = ""
    cantidad: int
    talla: str | None
    fecha: date
    motivo: MotivoEntrega
    dotacion_anio: int | None
    dotacion_numero: int | None
    proxima_reposicion: date | None
    recibido_conforme: bool
    observacion: str | None


class ElementoRequerido(BaseModel):
    elemento_id: uuid.UUID
    nombre: str
    cantidad: int
    requiere_talla: bool


class FilaDotacion(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    cargo_nombre: str | None
    ingreso: date | None
    elegible: bool
    motivo: str
    elementos: list[ElementoRequerido]
    entregado: bool
    fecha_entrega: date | None


class PeriodoDotacion(BaseModel):
    anio: int
    numero: int
    fecha_limite: date
    fechas: list[date]
    tope_salarial: Decimal
    norma: str
    filas: list[FilaDotacion]
    elegibles: int
    entregados: int


# ---------- psicosocial ----------


class PsicosocialIn(BaseModel):
    empresa_id: uuid.UUID
    anio: int = Field(ge=2000, le=2100)
    proveedor: str = Field(min_length=2, max_length=150)
    psicologo: str = Field(min_length=3, max_length=150)
    licencia_sst: str = Field(min_length=3, max_length=60)
    fecha_aplicacion: date
    poblacion_objetivo: int = Field(ge=1)
    evaluados: int = Field(ge=0)
    nivel_riesgo_general: NivelRiesgo
    observaciones: str | None = Field(default=None, max_length=2000)


class PsicoResultadoIn(BaseModel):
    dominio: str = Field(min_length=2, max_length=120)
    area_id: uuid.UUID | None = None
    nivel_riesgo: NivelRiesgo
    n: int = Field(ge=1)


class PsicoResultadoOut(PsicoResultadoIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    area_nombre: str | None = None


class ActividadIn(BaseModel):
    descripcion: str = Field(min_length=3, max_length=2000)
    dominio: str | None = Field(default=None, max_length=120)
    responsable: str = Field(min_length=2, max_length=150)
    fecha: date


class ActividadActualizar(BaseModel):
    estado: EstadoActividad
    evidencia: str | None = Field(default=None, max_length=2000)


class ActividadOut(ActividadIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    estado: EstadoActividad
    evidencia: str | None


class PsicosocialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID
    anio: int
    proveedor: str
    psicologo: str
    licencia_sst: str
    fecha_aplicacion: date
    poblacion_objetivo: int
    evaluados: int
    cobertura_pct: Decimal | None
    nivel_riesgo_general: NivelRiesgo
    proxima_aplicacion: date
    observaciones: str | None
    resultados: list[PsicoResultadoOut] = []
    actividades: list[ActividadOut] = []
