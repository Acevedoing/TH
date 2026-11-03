import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.reglas_legales.identificacion import digito_verificacion_nit


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version: int


class EmpresaIn(BaseModel):
    nit: str = Field(pattern=r"^\d{6,15}$")
    dv: str = Field(pattern=r"^\d$")
    razon_social: str = Field(min_length=2, max_length=200)
    ciiu: str | None = Field(default=None, pattern=r"^\d{4,6}$")

    @model_validator(mode="after")
    def _validar_dv(self) -> "EmpresaIn":
        if int(self.dv) != digito_verificacion_nit(self.nit):
            raise ValueError("El dígito de verificación no corresponde al NIT")
        return self


class EmpresaActualizar(BaseModel):
    razon_social: str | None = Field(default=None, min_length=2, max_length=200)
    ciiu: str | None = Field(default=None, pattern=r"^\d{4,6}$")


class EmpresaOut(_Out):
    nit: str
    dv: str
    razon_social: str
    ciiu: str | None


class SedeIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=120)
    municipio_dane: str = Field(pattern=r"^\d{5}$")
    direccion: str | None = Field(default=None, max_length=200)


class SedeActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    municipio_dane: str | None = Field(default=None, pattern=r"^\d{5}$")
    direccion: str | None = Field(default=None, max_length=200)


class SedeOut(_Out, SedeIn):
    pass


class AreaIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=120)
    padre_id: uuid.UUID | None = None
    lider_colaborador_id: uuid.UUID | None = None


class AreaActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    padre_id: uuid.UUID | None = None
    lider_colaborador_id: uuid.UUID | None = None


class AreaOut(_Out, AreaIn):
    pass


class CentroCostoIn(BaseModel):
    empresa_id: uuid.UUID
    codigo: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=2, max_length=120)


class CentroCostoActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)


class CentroCostoOut(_Out, CentroCostoIn):
    pass


class CargoIn(BaseModel):
    empresa_id: uuid.UUID
    nombre: str = Field(min_length=2, max_length=150)
    area_id: uuid.UUID | None = None
    nivel: str | None = Field(default=None, max_length=40)
    nivel_riesgo_arl: int = Field(ge=1, le=5)
    requiere_dotacion: bool = False
    es_critico: bool = False
    perfil: dict | None = None


class CargoActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    area_id: uuid.UUID | None = None
    nivel: str | None = Field(default=None, max_length=40)
    nivel_riesgo_arl: int | None = Field(default=None, ge=1, le=5)
    requiere_dotacion: bool | None = None
    es_critico: bool | None = None
    perfil: dict | None = None


class CargoOut(_Out, CargoIn):
    pass
