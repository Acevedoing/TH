"""Cultura (esquema `cultura`): valores de la empresa, reconocimientos entre compañeros y comunicados
internos con confirmación de lectura."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC

_ESQUEMA = {"schema": "cultura"}


class ValorEmpresa(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "valor_empresa"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(80))
    descripcion: Mapped[str | None] = mapped_column(Text)
    orden: Mapped[int] = mapped_column(Integer, default=0)


class Reconocimiento(AuditMixin, Base):
    """Reconocimiento público entre compañeros, ligado a un valor de la empresa."""

    __tablename__ = "reconocimiento"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    de_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    para_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    valor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cultura.valor_empresa.id"))
    mensaje: Mapped[str] = mapped_column(Text)
    fecha: Mapped[date] = mapped_column(Date, index=True)
    oculto: Mapped[bool] = mapped_column(Boolean, default=False)  # moderación
    motivo_oculto: Mapped[str | None] = mapped_column(Text)


class Aplauso(AuditMixin, Base):
    __tablename__ = "aplauso"
    __table_args__ = (UniqueConstraint("reconocimiento_id", "colaborador_id"), _ESQUEMA)

    reconocimiento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cultura.reconocimiento.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"))


class Comunicado(AuditMixin, SoftDeleteMixin, Base):
    """Anuncio interno segmentado por área o sede; puede exigir confirmación de lectura."""

    __tablename__ = "comunicado"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    cuerpo: Mapped[str] = mapped_column(Text)
    categoria: Mapped[str] = mapped_column(String(20))  # general | politica | sst | bienestar | urgente
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"))
    sede_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.sede.id"))
    requiere_confirmacion: Mapped[bool] = mapped_column(Boolean, default=False)
    publicado_el: Mapped[date] = mapped_column(Date)
    vence_el: Mapped[date | None] = mapped_column(Date)
    fijado: Mapped[bool] = mapped_column(Boolean, default=False)
    autor_usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid)


class LecturaComunicado(AuditMixin, Base):
    __tablename__ = "lectura_comunicado"
    __table_args__ = (UniqueConstraint("comunicado_id", "colaborador_id"), _ESQUEMA)

    comunicado_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cultura.comunicado.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    leido_at: Mapped[datetime] = mapped_column(FechaHoraUTC)
    confirmado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
