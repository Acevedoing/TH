import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.modules.contratos.models import Modalidad
from app.modules.personal.models import TipoDocumento
from app.modules.seleccion.models import EstadoPostulacion, EstadoVacante
from app.reglas_legales.contratos import TipoContrato


class VacanteIn(BaseModel):
    empresa_id: uuid.UUID
    cargo_id: uuid.UUID
    area_id: uuid.UUID | None = None
    sede_id: uuid.UUID | None = None
    responsable_id: uuid.UUID | None = None
    titulo: str = Field(min_length=5, max_length=150)
    descripcion: str = Field(min_length=20, max_length=10000)
    requisitos: str | None = Field(default=None, max_length=5000)
    tipo_contrato: TipoContrato = TipoContrato.INDEFINIDO
    modalidad: Modalidad = Modalidad.PRESENCIAL
    salario_min: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    salario_max: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    mostrar_salario: bool = False
    cupos: int = Field(default=1, ge=1, le=100)
    cierra_el: date | None = None

    @model_validator(mode="after")
    def _rango(self) -> "VacanteIn":
        if self.salario_min and self.salario_max and self.salario_max < self.salario_min:
            raise ValueError("El salario máximo no puede ser menor que el mínimo")
        return self


class VacanteCambios(BaseModel):
    titulo: str | None = Field(default=None, min_length=5, max_length=150)
    descripcion: str | None = Field(default=None, min_length=20, max_length=10000)
    requisitos: str | None = Field(default=None, max_length=5000)
    responsable_id: uuid.UUID | None = None
    salario_min: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    salario_max: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    mostrar_salario: bool | None = None
    cupos: int | None = Field(default=None, ge=1, le=100)
    cierra_el: date | None = None


class VacanteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    codigo: str
    cargo_id: uuid.UUID
    cargo: str = ""
    area_id: uuid.UUID | None
    sede_id: uuid.UUID | None
    responsable_id: uuid.UUID | None
    responsable: str | None = None
    titulo: str
    descripcion: str
    requisitos: str | None
    tipo_contrato: str
    modalidad: str
    salario_min: Decimal | None
    salario_max: Decimal | None
    mostrar_salario: bool
    cupos: int
    estado: EstadoVacante
    publicada_el: date | None
    cierra_el: date | None
    embudo: dict[str, int] = {}  # postulaciones por estado
    dias_abierta: int | None = None


class EmpleoPublico(BaseModel):
    """Lo que ve cualquier persona en el portal: sin datos internos."""

    codigo: str
    empresa: str
    titulo: str
    cargo: str
    area: str | None
    ciudad: str | None
    descripcion: str
    requisitos: str | None
    tipo_contrato: str
    modalidad: str
    salario: str | None
    publicada_el: date | None
    cierra_el: date | None


class PoliticaPublica(BaseModel):
    numero_version: str
    texto: str


class PostularIn(BaseModel):
    tipo_documento: TipoDocumento
    numero_documento: str = Field(pattern=r"^[A-Za-z0-9]{3,20}$")
    nombres: str = Field(min_length=2, max_length=120)
    apellidos: str = Field(min_length=2, max_length=120)
    email: EmailStr
    celular: str = Field(pattern=r"^\+?\d{7,15}$")
    ciudad: str | None = Field(default=None, max_length=80)
    presentacion: str | None = Field(default=None, max_length=3000)
    acepta_politica: bool
    acepta_futuras: bool = False


class Postulado(BaseModel):
    mensaje: str


class PostulacionOut(BaseModel):
    id: uuid.UUID
    vacante_id: uuid.UUID
    candidato_id: uuid.UUID
    nombre: str
    documento: str | None
    email: str | None
    celular: str | None
    ciudad: str | None
    fecha: date
    estado: EstadoPostulacion
    estado_desde: date
    puntaje: int | None
    motivo_descarte: str | None
    tiene_hoja_vida: bool
    presentacion: str | None
    acepta_futuras: bool
    otras_postulaciones: int
    colaborador_id: uuid.UUID | None


class NotaIn(BaseModel):
    tipo: str = Field(default="nota", pattern=r"^(nota|entrevista)$")
    texto: str = Field(min_length=3, max_length=5000)
    calificacion: int | None = Field(default=None, ge=1, le=5)


class NotaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    autor_nombre: str
    tipo: str
    texto: str
    calificacion: int | None
    created_at: datetime


class DetallePostulacion(PostulacionOut):
    notas: list[NotaOut]


class CambioEstadoIn(BaseModel):
    estado: EstadoPostulacion
    motivo: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _motivo(self) -> "CambioEstadoIn":
        if self.estado == EstadoPostulacion.DESCARTADA and not (
            self.motivo and len(self.motivo.strip()) >= 5
        ):
            raise ValueError("Indique el motivo del descarte")
        if self.estado == EstadoPostulacion.CONTRATADA:
            raise ValueError("Use «convertir en colaborador» para contratar")
        return self


class ConvertirIn(BaseModel):
    """Lo que falta para crear el colaborador y su contrato a partir del candidato."""

    fecha_nacimiento: date
    sexo: str = Field(pattern=r"^[FMI]$")
    email_corporativo: EmailStr | None = None
    fecha_inicio: date
    fecha_fin_pactada: date | None = None
    salario: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    horas_semanales: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    periodo_prueba_dias: int = Field(default=0, ge=0)
    sabado_laboral: bool = False
    descripcion_obra: str | None = None


class Convertido(BaseModel):
    colaborador_id: uuid.UUID
    contrato_id: uuid.UUID
    advertencias: list[str]
