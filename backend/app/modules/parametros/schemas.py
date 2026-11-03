import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ParametroOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    valor: Decimal | None
    valor_texto: str | None
    unidad: str
    vigente_desde: date
    vigente_hasta: date | None
    norma_fuente: str
    observacion: str | None


class ParametroCrear(BaseModel):
    codigo: str = Field(pattern=r"^[A-Z0-9_]+$", max_length=60)
    valor: Decimal | None = None
    valor_texto: str | None = Field(default=None, max_length=120)
    unidad: str = Field(max_length=20)
    vigente_desde: date
    vigente_hasta: date | None = None
    norma_fuente: str = Field(min_length=3, max_length=200)
    observacion: str | None = None

    @model_validator(mode="after")
    def _un_solo_valor(self) -> "ParametroCrear":
        if (self.valor is None) == (self.valor_texto is None):
            raise ValueError("Indique exactamente uno de 'valor' o 'valor_texto'")
        return self


class FestivoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    nombre: str
    tipo: str


class SmlmvIn(BaseModel):
    anio: int = Field(ge=2000, le=2100)
    valor: Decimal = Field(gt=0)
    auxilio_transporte: Decimal = Field(ge=0)
    decreto: str = Field(min_length=3, max_length=120)


class SmlmvOut(SmlmvIn):
    model_config = ConfigDict(from_attributes=True)
