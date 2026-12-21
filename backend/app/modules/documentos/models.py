import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "documento"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class CategoriaDocumento(StrEnum):
    HOJA_VIDA = "hoja_vida"
    IDENTIFICACION = "identificacion"
    ACADEMICO = "academico"
    EXPERIENCIA = "experiencia"
    ANTECEDENTE = "antecedente"
    CONTRATO = "contrato"
    POLITICA = "politica"
    LICENCIA = "licencia"
    FORMACION = "formacion"
    SST = "sst"
    INCAPACIDAD = "incapacidad"
    OTRO = "otro"


class EstadoFirma(StrEnum):
    PENDIENTE = "pendiente"
    FIRMADA = "firmada"
    RECHAZADA = "rechazada"
    ANULADA = "anulada"


class ClasePlantilla(StrEnum):
    CONTRATO = "contrato"
    OTROSI = "otrosi"


class TipoDocumento(AuditMixin, Base):
    __tablename__ = "tipo_documento"
    __table_args__ = (UniqueConstraint("codigo"), _ESQUEMA)

    codigo: Mapped[str] = mapped_column(String(10))
    nombre: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[CategoriaDocumento] = mapped_column(_enum(CategoriaDocumento))
    es_sensible: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # salud u otros datos del art. 5 Ley 1581
    controla_vencimiento: Mapped[bool] = mapped_column(Boolean, default=False)
    titular_puede_cargar: Mapped[bool] = mapped_column(Boolean, default=False)


class Archivo(AuditMixin, SoftDeleteMixin, Base):
    """Metadatos de un archivo cifrado en el almacenamiento. El contenido nunca va en la BD."""

    __tablename__ = "archivo"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"))
    colaborador_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("personal.colaborador.id"), index=True
    )
    tipo_documento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documento.tipo_documento.id"))
    entidad: Mapped[str | None] = mapped_column(String(30))  # contrato | incapacidad | politica…
    entidad_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    nombre_original: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(80))
    tamano: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    clave_almacenamiento: Mapped[str] = mapped_column(String(255))
    es_sensible: Mapped[bool] = mapped_column(Boolean)
    vence_el: Mapped[date | None] = mapped_column(Date)
    descripcion: Mapped[str | None] = mapped_column(Text)

    tipo: Mapped[TipoDocumento] = relationship(lazy="selectin")


class SolicitudFirma(AuditMixin, Base):
    """Firma electrónica simple (Ley 527/1999, Decreto 2364/2012) con evidencias de identidad,
    lectura previa e integridad del documento."""

    __tablename__ = "solicitud_firma"
    __table_args__ = _ESQUEMA
    __audit_mask__ = frozenset({"firma_imagen"})

    archivo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documento.archivo.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    hash_documento: Mapped[str] = mapped_column(String(64))  # SHA-256 al momento de solicitar
    mensaje: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[EstadoFirma] = mapped_column(_enum(EstadoFirma), default=EstadoFirma.PENDIENTE)
    solicitada_por: Mapped[uuid.UUID] = mapped_column(Uuid)
    vence_el: Mapped[date | None] = mapped_column(Date)
    visto_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    firmado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    firmado_por_usuario: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    nombre_declarado: Mapped[str | None] = mapped_column(String(200))
    firma_imagen: Mapped[str | None] = mapped_column(TextoCifrado)  # trazo manuscrito (dato biométrico)
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    motivo_rechazo: Mapped[str | None] = mapped_column(Text)

    archivo: Mapped[Archivo] = relationship(lazy="selectin")


class PlantillaDocumento(AuditMixin, SoftDeleteMixin, Base):
    """Plantilla de Word con campos {{campo}}. Cada carga es una versión nueva: la anterior queda retirada
    (borrado lógico) y los documentos ya generados la siguen citando."""

    __tablename__ = "plantilla_documento"
    __table_args__ = (UniqueConstraint("empresa_id", "clase", "nombre", "numero_version"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    clase: Mapped[ClasePlantilla] = mapped_column(_enum(ClasePlantilla))
    tipo_contrato: Mapped[str | None] = mapped_column(String(20))  # vacío = sirve para cualquiera
    numero_version: Mapped[int] = mapped_column(Integer)
    nombre_original: Mapped[str] = mapped_column(String(255))
    clave_almacenamiento: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    campos: Mapped[list] = mapped_column(JSONVariante)
    valores_defecto: Mapped[dict] = mapped_column(JSONVariante)


class DocumentoGenerado(AuditMixin, Base):
    """Contrato u otrosí llenado desde una plantilla. Sin `archivo_id` es un borrador y se puede descartar."""

    __tablename__ = "documento_generado"
    __table_args__ = _ESQUEMA

    plantilla_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documento.plantilla_documento.id"))
    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"), index=True)
    otrosi_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contratos.otrosi.id"))
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"))
    nombre: Mapped[str] = mapped_column(String(200))
    clave_almacenamiento: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    valores: Mapped[str] = mapped_column(TextoCifrado)  # datos con que se llenó (JSON)
    generado_el: Mapped[date] = mapped_column(Date)
    archivo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documento.archivo.id"))
