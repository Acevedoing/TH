import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tiempos.models import CategoriaNovedad, EstadoCobro, EstadoCorte, EstadoSolicitud, Unidad
from app.reglas_legales.incapacidades import Origen, Pagador


class TipoNovedadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nombre: str
    categoria: CategoriaNovedad
    remunerada: bool
    unidad: Unidad
    parametro_dias_max: str | None
    requiere_soporte: bool
    norma: str


class SolicitudIn(BaseModel):
    colaborador_id: uuid.UUID
    tipo_novedad_id: uuid.UUID
    fecha_inicio: date
    fecha_fin: date
    horas: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)
    motivo: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _fechas(self) -> "SolicitudIn":
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha final es anterior a la inicial")
        return self


class TipoResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    nombre: str
    categoria: CategoriaNovedad
    unidad: Unidad


class SolicitudOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    tipo: TipoResumen
    fecha_inicio: date
    fecha_fin: date
    horas: Decimal | None
    cantidad: Decimal
    fecha_reintegro: date | None
    motivo: str | None
    estado: EstadoSolicitud
    decidida_at: datetime | None
    comentario_decision: str | None
    advertencias: list[str] = []


class DecisionIn(BaseModel):
    aprobar: bool
    comentario: str | None = Field(default=None, max_length=1000)


class SaldoVacacionesOut(BaseModel):
    colaborador_id: uuid.UUID
    fecha_ingreso: date
    corte: date
    dias_servicio: int
    dias_no_computables: int
    causados: Decimal
    disfrutados: Decimal
    pendientes: Decimal
    saldo: Decimal
    saldo_disponible: Decimal


class IncapacidadIn(BaseModel):
    colaborador_id: uuid.UUID
    origen: Origen
    tipo: Literal["enfermedad_general", "accidente_trabajo", "enfermedad_laboral"]
    prorroga_de_id: uuid.UUID | None = None
    fecha_inicio: date
    fecha_fin: date
    diagnostico_cie10: str | None = Field(default=None, pattern=r"^[A-Z]\d{2}(\.?\d{1,2})?$")
    entidad_id: uuid.UUID | None = None
    numero_radicado: str | None = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def _coherencia(self) -> "IncapacidadIn":
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha final es anterior a la inicial")
        laboral = self.tipo in ("accidente_trabajo", "enfermedad_laboral")
        if laboral != (self.origen == Origen.LABORAL):
            raise ValueError("El tipo no corresponde al origen (común o laboral)")
        return self


class IncapacidadGestionIn(BaseModel):
    estado_cobro: EstadoCobro | None = None
    numero_radicado: str | None = Field(default=None, max_length=40)
    valor_reconocido: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class TramoOut(BaseModel):
    pagador: Pagador
    dia_desde: int
    dia_hasta: int
    dias: int
    fecha_desde: date
    fecha_hasta: date
    porcentaje: Decimal
    valor_diario: Decimal | None
    valor_estimado: Decimal | None


class IncapacidadOut(BaseModel):
    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None
    origen: Origen
    tipo: str
    prorroga_de_id: uuid.UUID | None
    fecha_inicio: date
    fecha_fin: date
    dias: int
    dias_previos: int
    diagnostico_cie10: str | None  # solo con permiso datos_sensibles:leer
    entidad_id: uuid.UUID | None
    numero_radicado: str | None
    estado_cobro: EstadoCobro
    valor_reconocido: Decimal | None
    anulada: bool
    tramos: list[TramoOut]


class HorasIn(BaseModel):
    colaborador_id: uuid.UUID
    fecha: date
    hora_inicio: time
    hora_fin: time
    es_extra: bool
    motivo: str | None = Field(default=None, max_length=500)


class HorasOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    fecha: date
    hora_inicio: time
    hora_fin: time
    es_extra: bool
    motivo: str | None
    calculo: dict
    anulado: bool


class CorteIn(BaseModel):
    empresa_id: uuid.UUID
    periodo_desde: date
    periodo_hasta: date

    @model_validator(mode="after")
    def _fechas(self) -> "CorteIn":
        if self.periodo_hasta < self.periodo_desde:
            raise ValueError("El periodo termina antes de empezar")
        return self


class CorteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    periodo_desde: date
    periodo_hasta: date
    estado: EstadoCorte
    cerrado_at: datetime | None


class ItemPrenomina(BaseModel):
    colaborador_id: uuid.UUID
    documento: str
    nombre: str
    centro_costo: str | None
    concepto: str
    cantidad: Decimal
    unidad: str
    detalle: str


class FestivoCalendario(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    nombre: str


class Ausencia(BaseModel):
    """Una ausencia en el calendario del equipo. Las incapacidades y suspensiones no muestran el motivo:
    son datos de salud o disciplinarios, y para planear el trabajo basta saber que la persona no está."""

    colaborador_id: uuid.UUID
    colaborador_nombre: str
    clase: str  # vacaciones | licencia | permiso | no_disponible
    nombre: str
    desde: date
    hasta: date
    pendiente: bool  # solicitud aún sin aprobar
