import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "personal"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class TipoDocumento(StrEnum):
    CC = "CC"
    CE = "CE"
    TI = "TI"
    PA = "PA"
    PPT = "PPT"  # Permiso por Protección Temporal
    PEP = "PEP"


class EstadoColaborador(StrEnum):
    ASPIRANTE = "aspirante"
    ACTIVO = "activo"
    RETIRADO = "retirado"


class TipoEntidadSS(StrEnum):
    EPS = "EPS"
    AFP = "AFP"
    ARL = "ARL"
    CCF = "CCF"
    CESANTIAS = "CESANTIAS"


class EntidadSS(AuditMixin, Base):
    """Entidades del Sistema de Seguridad Social y cajas de compensación."""

    __tablename__ = "entidad_ss"
    __table_args__ = (UniqueConstraint("tipo", "nit"), _ESQUEMA)

    tipo: Mapped[TipoEntidadSS] = mapped_column(_enum(TipoEntidadSS))
    nit: Mapped[str] = mapped_column(String(15))
    nombre: Mapped[str] = mapped_column(String(200))
    codigo: Mapped[str | None] = mapped_column(String(20))  # código de la entidad en PILA
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class Colaborador(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "colaborador"
    __table_args__ = (
        Index(
            "uq_colaborador_documento_vigente",
            "empresa_id",
            "numero_documento_hash",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
        _ESQUEMA,
    )

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    tipo_documento: Mapped[TipoDocumento] = mapped_column(_enum(TipoDocumento))
    numero_documento: Mapped[str] = mapped_column(TextoCifrado)
    numero_documento_hash: Mapped[str] = mapped_column(String(64))
    nombres: Mapped[str] = mapped_column(String(120))
    apellidos: Mapped[str] = mapped_column(String(120))
    fecha_nacimiento: Mapped[date] = mapped_column(Date)
    sexo: Mapped[str] = mapped_column(String(1))  # F | M | I (indeterminado), según documento
    identidad_genero: Mapped[str | None] = mapped_column(String(40))
    estado_civil: Mapped[str | None] = mapped_column(String(20))
    email_corporativo: Mapped[str | None] = mapped_column(String(254))
    email_personal: Mapped[str | None] = mapped_column(TextoCifrado)
    celular: Mapped[str | None] = mapped_column(TextoCifrado)
    direccion: Mapped[str | None] = mapped_column(TextoCifrado)
    municipio_dane: Mapped[str | None] = mapped_column(String(5))
    estado: Mapped[EstadoColaborador] = mapped_column(
        _enum(EstadoColaborador), default=EstadoColaborador.ASPIRANTE
    )
    fecha_ingreso_empresa: Mapped[date | None] = mapped_column(Date)
    fecha_retiro_empresa: Mapped[date | None] = mapped_column(Date)


class ColaboradorSensible(AuditMixin, Base):
    """Datos sensibles (Ley 1581/2012 art. 5). Solo con autorización vigente que los incluya."""

    __tablename__ = "colaborador_sensible"
    __table_args__ = (UniqueConstraint("colaborador_id"), _ESQUEMA)

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"))
    grupo_sanguineo: Mapped[str | None] = mapped_column(TextoCifrado)
    tiene_discapacidad: Mapped[str | None] = mapped_column(TextoCifrado)  # "true" / "false"
    tipo_discapacidad: Mapped[str | None] = mapped_column(TextoCifrado)
    etnia: Mapped[str | None] = mapped_column(TextoCifrado)
    victima_conflicto: Mapped[str | None] = mapped_column(TextoCifrado)  # "true" / "false"


class PoliticaDatosVersion(AuditMixin, Base):
    __tablename__ = "politica_datos_version"
    __table_args__ = (UniqueConstraint("numero_version"), _ESQUEMA)

    numero_version: Mapped[str] = mapped_column(String(20))  # "version" es la columna de auditoría
    texto: Mapped[str] = mapped_column(Text)
    hash: Mapped[str] = mapped_column(String(64))  # SHA-256 del texto: prueba de qué se aceptó
    vigente_desde: Mapped[date] = mapped_column(Date)


class AutorizacionDatos(AuditMixin, Base):
    """Prueba de la autorización previa, expresa e informada (Ley 1581/2012, Decreto 1377/2013)."""

    __tablename__ = "autorizacion_datos"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    politica_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.politica_datos_version.id"))
    finalidades: Mapped[list] = mapped_column(JSONVariante)
    incluye_sensibles: Mapped[bool] = mapped_column(Boolean)
    canal: Mapped[str] = mapped_column(String(10))  # web | fisico
    otorgada_at: Mapped[datetime] = mapped_column(FechaHoraUTC)
    revocada_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    ip: Mapped[str | None] = mapped_column(String(45))


class Afiliacion(AuditMixin, Base):
    __tablename__ = "afiliacion"
    __table_args__ = (
        CheckConstraint(
            "(tipo = 'ARL' AND nivel_riesgo_arl BETWEEN 1 AND 5) OR (tipo <> 'ARL' AND nivel_riesgo_arl IS NULL)",
            name="riesgo_solo_arl",
        ),
        _ESQUEMA,
    )

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    tipo: Mapped[TipoEntidadSS] = mapped_column(_enum(TipoEntidadSS))
    entidad_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.entidad_ss.id"))
    fecha_afiliacion: Mapped[date] = mapped_column(Date)
    fecha_retiro: Mapped[date | None] = mapped_column(Date)
    nivel_riesgo_arl: Mapped[int | None] = mapped_column(SmallInteger)
