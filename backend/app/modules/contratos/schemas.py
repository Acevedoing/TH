import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.contratos.models import EstadoContrato, Modalidad
from app.reglas_legales.contratos import CausalTerminacion, ClasificacionRetiro, TipoContrato, TipoSalario


class ContratoCrear(BaseModel):
    colaborador_id: uuid.UUID
    tipo: TipoContrato = TipoContrato.INDEFINIDO  # regla general (Ley 2466/2025)
    cargo_id: uuid.UUID
    area_id: uuid.UUID | None = None
    sede_id: uuid.UUID | None = None
    centro_costo_id: uuid.UUID | None = None
    jefe_inmediato_id: uuid.UUID | None = None
    fecha_inicio: date
    fecha_fin_pactada: date | None = None
    descripcion_obra: str | None = None
    salario: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    tipo_salario: TipoSalario = TipoSalario.ORDINARIO
    horas_semanales: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    modalidad: Modalidad = Modalidad.PRESENCIAL
    periodo_prueba_dias: int = Field(default=0, ge=0)
    sabado_laboral: bool = False


class ProrrogaIn(BaseModel):
    fecha_fin: date


class PreavisoIn(BaseModel):
    fecha_notificacion: date


class OtrosiIn(BaseModel):
    vigente_desde: date
    descripcion: str = Field(min_length=5)
    salario: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    cargo_id: uuid.UUID | None = None
    area_id: uuid.UUID | None = None
    sede_id: uuid.UUID | None = None
    centro_costo_id: uuid.UUID | None = None
    jefe_inmediato_id: uuid.UUID | None = None
    horas_semanales: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)
    modalidad: Modalidad | None = None


class TerminacionIn(BaseModel):
    fecha: date
    causal: CausalTerminacion
    observaciones: str | None = None


class ProrrogaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    numero: int
    fecha_inicio: date
    fecha_fin: date
    origen: str


class TerminacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    causal: CausalTerminacion
    clasificacion: ClasificacionRetiro
    observaciones: str | None


class ContratoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    numero: str
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    tipo: TipoContrato
    cargo_id: uuid.UUID
    area_id: uuid.UUID | None
    sede_id: uuid.UUID | None
    centro_costo_id: uuid.UUID | None
    jefe_inmediato_id: uuid.UUID | None
    fecha_inicio: date
    fecha_fin_pactada: date | None
    fecha_fin_vigente: date | None
    descripcion_obra: str | None
    salario: Decimal
    tipo_salario: TipoSalario
    horas_semanales: Decimal
    modalidad: Modalidad
    periodo_prueba_dias: int
    sabado_laboral: bool
    preaviso_notificado_el: date | None
    estado: EstadoContrato
    prorrogas: list[ProrrogaOut]
    terminacion: TerminacionOut | None
    version: int
    advertencias: list[str] = []


class OtrosiOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contrato_id: uuid.UUID
    vigente_desde: date
    valor_anterior: dict
    valor_nuevo: dict
    descripcion: str


class AlertaVencimiento(BaseModel):
    contrato_id: uuid.UUID
    numero: str
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    fecha_fin_vigente: date
    dias_para_vencer: int
    fecha_limite_preaviso: date
    preaviso_notificado_el: date | None
    preaviso_oportuno: bool
    prorrogas_realizadas: int
    sin_preaviso_pasaria_a_indefinido: bool
    accion_sugerida: str


class CuotaSena(BaseModel):
    empresa_id: uuid.UUID
    fecha: date
    trabajadores_base: int
    aprendices_requeridos: int
    aprendices_vinculados: int
    faltantes: int
    criterio: str
