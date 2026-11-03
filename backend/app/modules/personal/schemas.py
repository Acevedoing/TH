import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.modules.personal.models import EstadoColaborador, TipoDocumento, TipoEntidadSS


class EntidadSSIn(BaseModel):
    tipo: TipoEntidadSS
    nit: str = Field(pattern=r"^\d{6,15}$")
    nombre: str = Field(min_length=2, max_length=200)
    codigo: str | None = Field(default=None, max_length=20)


class EntidadSSOut(EntidadSSIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activa: bool


class ColaboradorBase(BaseModel):
    nombres: str = Field(min_length=2, max_length=120)
    apellidos: str = Field(min_length=2, max_length=120)
    fecha_nacimiento: date
    sexo: str = Field(pattern=r"^[FMI]$")
    identidad_genero: str | None = Field(default=None, max_length=40)
    estado_civil: str | None = Field(default=None, max_length=20)
    email_corporativo: EmailStr | None = None
    email_personal: EmailStr | None = None
    celular: str | None = Field(default=None, pattern=r"^\+?\d{7,15}$")
    direccion: str | None = Field(default=None, max_length=200)
    municipio_dane: str | None = Field(default=None, pattern=r"^\d{5}$")

    @field_validator("fecha_nacimiento")
    @classmethod
    def _no_futura(cls, v: date) -> date:
        if v >= date.today():
            raise ValueError("La fecha de nacimiento debe ser anterior a hoy")
        return v


class ColaboradorCrear(ColaboradorBase):
    empresa_id: uuid.UUID
    tipo_documento: TipoDocumento
    numero_documento: str = Field(pattern=r"^[A-Za-z0-9]{3,20}$")


class ColaboradorActualizar(BaseModel):
    nombres: str | None = Field(default=None, min_length=2, max_length=120)
    apellidos: str | None = Field(default=None, min_length=2, max_length=120)
    identidad_genero: str | None = Field(default=None, max_length=40)
    estado_civil: str | None = Field(default=None, max_length=20)
    email_corporativo: EmailStr | None = None
    email_personal: EmailStr | None = None
    celular: str | None = Field(default=None, pattern=r"^\+?\d{7,15}$")
    direccion: str | None = Field(default=None, max_length=200)
    municipio_dane: str | None = Field(default=None, pattern=r"^\d{5}$")


class ColaboradorOut(ColaboradorBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    tipo_documento: TipoDocumento
    numero_documento: str
    estado: EstadoColaborador
    fecha_ingreso_empresa: date | None
    fecha_retiro_empresa: date | None
    version: int


class SensiblesIn(BaseModel):
    grupo_sanguineo: str | None = Field(default=None, pattern=r"^(A|B|AB|O)[+-]$")
    tiene_discapacidad: bool | None = None
    tipo_discapacidad: str | None = Field(default=None, max_length=100)
    etnia: str | None = Field(default=None, max_length=60)
    victima_conflicto: bool | None = None

    @model_validator(mode="after")
    def _coherencia(self) -> "SensiblesIn":
        if self.tipo_discapacidad and not self.tiene_discapacidad:
            raise ValueError("tipo_discapacidad solo aplica si tiene_discapacidad es verdadero")
        return self


class SensiblesOut(SensiblesIn):
    colaborador_id: uuid.UUID


class PoliticaIn(BaseModel):
    numero_version: str = Field(min_length=1, max_length=20)
    texto: str = Field(min_length=50)
    vigente_desde: date


class PoliticaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    numero_version: str
    hash: str
    vigente_desde: date


class AutorizacionIn(BaseModel):
    politica_id: uuid.UUID
    finalidades: list[str] = Field(min_length=1)
    incluye_sensibles: bool
    canal: str = Field(default="web", pattern=r"^(web|fisico)$")


class AutorizacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    colaborador_id: uuid.UUID
    politica_id: uuid.UUID
    finalidades: list[str]
    incluye_sensibles: bool
    canal: str
    otorgada_at: datetime
    revocada_at: datetime | None


class AfiliacionIn(BaseModel):
    entidad_id: uuid.UUID
    fecha_afiliacion: date
    nivel_riesgo_arl: int | None = Field(default=None, ge=1, le=5)


class AfiliacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo: TipoEntidadSS
    entidad_id: uuid.UUID
    fecha_afiliacion: date
    fecha_retiro: date | None
    nivel_riesgo_arl: int | None
