import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.personal.expediente_models import (
    NivelAcademico,
    Parentesco,
    ResultadoAntecedente,
    TipoAntecedente,
)


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    colaborador_id: uuid.UUID


class ContactoIn(BaseModel):
    nombre: str = Field(min_length=3, max_length=150)
    parentesco: Parentesco
    telefono: str = Field(min_length=7, max_length=20, pattern=r"^[0-9+ ()-]+$")
    principal: bool = False


class ContactoOut(_Salida, ContactoIn):
    pass


class FamiliarIn(BaseModel):
    nombres: str = Field(min_length=3, max_length=150)
    parentesco: Parentesco
    fecha_nacimiento: date | None = None
    tipo_documento: str | None = Field(default=None, max_length=5)
    numero_documento: str | None = Field(default=None, max_length=20)
    beneficiario_eps: bool = False
    beneficiario_ccf: bool = False
    discapacidad: bool = False


class FamiliarOut(_Salida, FamiliarIn):
    edad: int | None = None
    advertencias: list[str] = []


class FormacionAcademicaIn(BaseModel):
    nivel: NivelAcademico
    titulo: str = Field(min_length=3, max_length=200)
    institucion: str = Field(min_length=3, max_length=200)
    fecha_grado: date | None = None
    en_curso: bool = False
    tarjeta_profesional: str | None = Field(default=None, max_length=50)
    archivo_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _grado(self) -> "FormacionAcademicaIn":
        if self.en_curso and self.fecha_grado:
            raise ValueError("Un estudio en curso no tiene fecha de grado")
        return self


class FormacionAcademicaOut(_Salida, FormacionAcademicaIn):
    pass


class ExperienciaIn(BaseModel):
    empresa: str = Field(min_length=2, max_length=200)
    cargo: str = Field(min_length=2, max_length=150)
    desde: date
    hasta: date | None = None
    funciones: str | None = Field(default=None, max_length=2000)
    archivo_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _fechas(self) -> "ExperienciaIn":
        if self.hasta and self.hasta < self.desde:
            raise ValueError("La fecha de retiro es anterior a la de ingreso")
        return self


class ExperienciaOut(_Salida, ExperienciaIn):
    meses: int | None = None


class AntecedenteIn(BaseModel):
    tipo: TipoAntecedente
    fecha_consulta: date
    resultado: ResultadoAntecedente
    observacion: str | None = Field(default=None, max_length=2000)
    archivo_id: uuid.UUID | None = None


class AntecedenteOut(_Salida, AntecedenteIn):
    pass
