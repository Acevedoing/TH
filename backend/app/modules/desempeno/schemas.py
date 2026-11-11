import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.desempeno.models import (
    Decision,
    EstadoCiclo,
    EstadoEvaluacion,
    Metodologia,
    Relacion,
    TipoCiclo,
)

# ---------- catálogo ----------


class CompetenciaIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str | None = Field(default=None, max_length=1000)


class CompetenciaOut(CompetenciaIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class CompetenciaCargoIn(BaseModel):
    cargo_id: uuid.UUID
    competencia_id: uuid.UUID
    nivel_esperado: int = Field(ge=1, le=10)


class CompetenciaCargoOut(BaseModel):
    id: uuid.UUID
    cargo_id: uuid.UUID
    cargo_nombre: str
    competencia_id: uuid.UUID
    competencia_nombre: str
    nivel_esperado: int


# ---------- ciclos ----------


class CicloIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=3, max_length=150)
    tipo: TipoCiclo
    metodologia: Metodologia
    desde: date
    hasta: date
    escala_max: int = Field(default=5, ge=3, le=10)
    peso_objetivos: Decimal = Field(default=Decimal(40), ge=0, le=100)
    peso_competencias: Decimal = Field(default=Decimal(60), ge=0, le=100)


class CicloOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID
    nombre: str
    tipo: TipoCiclo
    metodologia: Metodologia
    desde: date
    hasta: date
    escala_max: int
    pesos: dict
    estado: EstadoCiclo
    evaluaciones: int = 0
    completadas: int = 0


class LanzarIn(BaseModel):
    area_ids: list[uuid.UUID] = []


class Omitido(BaseModel):
    colaborador_nombre: str
    motivo: str


class LanzarOut(BaseModel):
    evaluaciones: int
    omitidos: list[Omitido]


# ---------- evaluaciones ----------


class EvaluadorOut(BaseModel):
    id: uuid.UUID
    relacion: Relacion
    evaluador_nombre: str | None  # oculto para pares y colaboradores
    completada: bool


class ObjetivoIn(BaseModel):
    descripcion: str = Field(min_length=3, max_length=300)
    indicador: str = Field(min_length=2, max_length=200)
    meta: str = Field(min_length=1, max_length=120)
    peso: Decimal = Field(gt=0, le=100)


class ObjetivosIn(BaseModel):
    objetivos: list[ObjetivoIn] = Field(max_length=15)


class ObjetivoOut(ObjetivoIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    orden: int
    resultado: str | None
    cumplimiento_pct: Decimal | None


class ResultadoObjetivoIn(BaseModel):
    resultado: str = Field(min_length=1, max_length=200)
    cumplimiento_pct: Decimal = Field(ge=0, le=200)


class CompetenciaResultado(BaseModel):
    competencia_id: uuid.UUID
    nombre: str
    nivel_esperado: int | None
    nivel: Decimal
    por_relacion: dict[str, Decimal]
    brecha: bool


class BrechaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    competencia_id: uuid.UUID
    competencia_nombre: str = ""
    nivel_esperado: int
    nivel_obtenido: Decimal
    curso_sugerido_id: uuid.UUID | None
    curso_nombre: str | None = None
    plan_accion: str | None
    convocatoria_id: uuid.UUID | None


class EvaluacionResumen(BaseModel):
    id: uuid.UUID
    ciclo_id: uuid.UUID
    ciclo_nombre: str
    tipo: TipoCiclo
    evaluado_id: uuid.UUID
    evaluado_nombre: str
    cargo_nombre: str | None
    jefe_nombre: str | None
    estado: EstadoEvaluacion
    evaluadores_total: int
    evaluadores_completos: int
    puntaje_final: Decimal | None
    decision: Decision | None


class EvaluacionDetalle(EvaluacionResumen):
    escala_max: int
    metodologia: Metodologia
    pesos: dict
    puntaje_competencias: Decimal | None
    puntaje_objetivos: Decimal | None
    puntaje_calculado: Decimal | None
    comentario_calibracion: str | None
    retroalimentacion: str | None
    evaluadores: list[EvaluadorOut]
    competencias: list[CompetenciaResultado]
    objetivos: list[ObjetivoOut]
    brechas: list[BrechaOut]
    puede_gestionar: bool = False


class ConsolidarIn(BaseModel):
    retroalimentacion: str | None = Field(default=None, max_length=4000)
    decision: Decision | None = None
    forzar: bool = False  # cerrar aunque falten evaluadores (solo gestión)


class CalibrarIn(BaseModel):
    puntaje_final: Decimal = Field(ge=0, le=100)
    comentario: str = Field(min_length=5, max_length=2000)


class BrechaIn(BaseModel):
    curso_sugerido_id: uuid.UUID | None = None
    plan_accion: str | None = Field(default=None, max_length=2000)


class ConvocarIn(BaseModel):
    sesion_id: uuid.UUID


# ---------- evaluador ----------


class CompetenciaAEvaluar(BaseModel):
    id: uuid.UUID
    nombre: str
    descripcion: str | None
    nivel_esperado: int


class MiEvaluacion(BaseModel):
    fila_id: uuid.UUID
    evaluacion_id: uuid.UUID
    ciclo_nombre: str
    hasta: date
    evaluado_nombre: str
    relacion: Relacion
    completada: bool
    escala_max: int
    competencias: list[CompetenciaAEvaluar]


class NotaIn(BaseModel):
    competencia_id: uuid.UUID
    puntaje: int = Field(ge=1, le=10)
    comentario: str | None = Field(default=None, max_length=1000)


class CalificarIn(BaseModel):
    calificaciones: list[NotaIn] = Field(min_length=1, max_length=40)


# ---------- periodo de prueba ----------


class PeriodoPrueba(BaseModel):
    contrato_id: uuid.UUID
    contrato_numero: str
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    cargo_nombre: str | None
    jefe_nombre: str | None
    inicio: date
    fin: date
    dias_restantes: int
    evaluacion_id: uuid.UUID | None
    estado: EstadoEvaluacion | None
    decision: Decision | None
