import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.ciclo_vida.models import (
    AreaResponsable,
    EstadoPazSalvo,
    EstadoProceso,
    EstadoTarea,
    TipoActivo,
    TipoProceso,
)

# ---------- plantillas ----------


class PlantillaTareaIn(BaseModel):
    nombre: str = Field(min_length=3, max_length=200)
    area_responsable: AreaResponsable
    dias_desde_evento: int = Field(default=0, ge=0, le=365)
    obligatoria: bool = True


class PlantillaTareaOut(PlantillaTareaIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    orden: int


class PlantillaIn(BaseModel):
    empresa_id: uuid.UUID
    tipo: TipoProceso
    cargo_id: uuid.UUID | None = None
    nombre: str = Field(min_length=3, max_length=150)
    tareas: list[PlantillaTareaIn] = Field(min_length=1, max_length=60)


class PlantillaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    empresa_id: uuid.UUID
    tipo: TipoProceso
    cargo_id: uuid.UUID | None
    cargo_nombre: str | None = None
    nombre: str
    tareas: list[PlantillaTareaOut]


# ---------- procesos ----------


class TareaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    orden: int
    nombre: str
    area_responsable: AreaResponsable
    obligatoria: bool
    vence_el: date
    estado: EstadoTarea
    completada_por_nombre: str | None = None
    completada_at: datetime | None
    observacion: str | None


class TareaActualizar(BaseModel):
    estado: EstadoTarea
    observacion: str | None = Field(default=None, max_length=1000)


class PazSalvoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    proceso_id: uuid.UUID
    area: AreaResponsable
    estado: EstadoPazSalvo
    pendientes: list[str]
    valor_descuento: Decimal | None
    aprobador_nombre: str | None = None
    firmado_at: datetime | None
    colaborador_nombre: str | None = None


class PazSalvoIn(BaseModel):
    estado: Literal[EstadoPazSalvo.APROBADO, EstadoPazSalvo.CON_PENDIENTES]
    pendientes: list[str] = Field(default_factory=list, max_length=30)
    valor_descuento: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class ActivoIn(BaseModel):
    colaborador_id: uuid.UUID
    tipo: TipoActivo
    descripcion: str = Field(min_length=2, max_length=200)
    serial: str | None = Field(default=None, max_length=80)
    entregado_el: date


class ActivoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    tipo: TipoActivo
    descripcion: str
    serial: str | None
    entregado_el: date
    devuelto_el: date | None
    estado_devolucion: str | None


class DevolucionIn(BaseModel):
    devuelto_el: date
    estado_devolucion: Literal["bueno", "danado", "perdido"] = "bueno"


class AccesoIn(BaseModel):
    colaborador_id: uuid.UUID
    sistema: str = Field(min_length=2, max_length=100)
    usuario: str | None = Field(default=None, max_length=120)
    otorgado_el: date


class AccesoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID
    sistema: str
    usuario: str | None
    otorgado_el: date
    bloqueado_el: date | None


class BloqueoIn(BaseModel):
    bloqueado_el: date


class EncuestaVinculada(BaseModel):
    aplicacion_id: uuid.UUID
    nombre: str
    desde: date
    hasta: date
    respondida: bool


class ProcesoResumen(BaseModel):
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    cargo_nombre: str | None
    area_nombre: str | None
    contrato_id: uuid.UUID
    contrato_numero: str
    tipo: TipoProceso
    fecha_evento: date
    estado: EstadoProceso
    cerrado_el: date | None
    tareas_total: int
    tareas_hechas: int
    tareas_vencidas: int
    avance: int  # %


class ProcesoDetalle(ProcesoResumen):
    causal_retiro: str | None = None
    tareas: list[TareaOut]
    paz_salvos: list[PazSalvoOut]
    activos: list[ActivoOut]
    accesos: list[AccesoOut]
    encuestas: list[EncuestaVinculada]
    bloqueos: list[str]  # lo que impide cerrar el proceso


# ---------- rotación ----------


class PeriodoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    etiqueta: str
    planta_inicio: int
    planta_fin: int
    retiros: int
    voluntarios: int
    involuntarios: int
    ir: Decimal | None
    ir_voluntaria: Decimal | None


class Rotacion(BaseModel):
    anio: int
    meses: list[PeriodoOut]
    anual: PeriodoOut
    por_area: list[PeriodoOut]
    por_causal: dict[str, int]
    por_antiguedad: dict[str, int]
    retiro_temprano_pct: Decimal | None
    motivos_entrevista: dict[str, int]  # motivo principal declarado en la entrevista de retiro
    entrevistas_respondidas: int
    entrevistas_enviadas: int
