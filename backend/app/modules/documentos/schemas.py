import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.documentos.models import CategoriaDocumento, EstadoFirma


class TipoDocumentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nombre: str
    categoria: CategoriaDocumento
    es_sensible: bool
    controla_vencimiento: bool
    titular_puede_cargar: bool


class ArchivoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    colaborador_id: uuid.UUID | None
    tipo: TipoDocumentoOut
    entidad: str | None
    entidad_id: uuid.UUID | None
    nombre_original: str
    mime: str
    tamano: int
    sha256: str
    es_sensible: bool
    vence_el: date | None
    descripcion: str | None
    created_at: datetime


class PorVencerOut(BaseModel):
    archivo: ArchivoOut
    colaborador_nombre: str | None
    dias_para_vencer: int


class SolicitarFirmaIn(BaseModel):
    colaborador_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    mensaje: str | None = Field(default=None, max_length=1000)
    vence_el: date | None = None


class SolicitudFirmaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    archivo_id: uuid.UUID
    archivo_nombre: str | None = None
    tipo_documento: str | None = None
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    mensaje: str | None
    estado: EstadoFirma
    vence_el: date | None
    visto_at: datetime | None
    firmado_at: datetime | None
    motivo_rechazo: str | None
    created_at: datetime


class ResultadoSolicitud(BaseModel):
    creadas: list[SolicitudFirmaOut]
    omitidos: list[dict]


class FirmarIn(BaseModel):
    nombre_declarado: str = Field(min_length=3, max_length=200)
    firma_imagen: str = Field(pattern=r"^data:image/png;base64,[A-Za-z0-9+/=]+$", max_length=300_000)
    acepto: bool


class RechazarIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=1000)


class Constancia(BaseModel):
    solicitud_id: uuid.UUID
    estado: EstadoFirma
    documento: dict
    firmante: dict
    solicitada_at: datetime
    visto_at: datetime | None
    firmado_at: datetime | None
    nombre_declarado: str | None
    ip: str | None
    user_agent: str | None
    hash_al_solicitar: str
    hash_actual: str
    integro: bool
    firma_imagen: str | None
    marco_legal: str
