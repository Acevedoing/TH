import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class Persona(BaseModel):
    """Datos corporativos del directorio: nunca datos personales de contacto ni sensibles."""

    id: uuid.UUID
    nombre: str
    cargo: str | None = None
    area: str | None = None
    area_id: uuid.UUID | None = None
    sede: str | None = None
    email_corporativo: str | None = None
    jefe_id: uuid.UUID | None = None
    ingreso: date | None = None


class Resultado(BaseModel):
    tipo: str  # colaborador | persona
    id: uuid.UUID
    titulo: str
    detalle: str | None = None
    enlace: str


class PasoExpediente(BaseModel):
    codigo: str  # contacto | emergencia | formacion | contrato | documentos | eps | arl | autorizacion
    completo: bool


class Resumen(BaseModel):
    id: uuid.UUID
    nombre: str
    estado: str
    ingreso: date | None
    retiro: date | None
    antiguedad_meses: int | None
    cargo: str | None = None
    area: str | None = None
    sede: str | None = None
    jefe_id: uuid.UUID | None = None
    jefe: str | None = None
    tipo_contrato: str | None = None
    modalidad: str | None = None
    fin_contrato: date | None = None
    salario: Decimal | None = None  # solo con contratos:leer en su alcance o el titular
    firmas_pendientes: int = 0
    certificados_formacion: int = 0
    expediente: list[PasoExpediente] = []  # solo el titular o quien gestiona, y no para retirados


class Evento(BaseModel):
    fecha: date
    categoria: str  # contrato | tiempo | formacion | desempeno | documento
    titulo: str
    detalle: str | None = None
    enlace: str | None = None
