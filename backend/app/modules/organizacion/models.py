import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, SmallInteger, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import JSONVariante

_ESQUEMA = {"schema": "organizacion"}


class Empresa(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "empresa"
    __table_args__ = (UniqueConstraint("nit"), _ESQUEMA)

    nit: Mapped[str] = mapped_column(String(15))
    dv: Mapped[str] = mapped_column(String(1))
    razon_social: Mapped[str] = mapped_column(String(200))
    ciiu: Mapped[str | None] = mapped_column(String(6))


class Sede(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "sede"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    municipio_dane: Mapped[str] = mapped_column(String(5))  # código DIVIPOLA
    direccion: Mapped[str | None] = mapped_column(String(200))


class Area(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "area"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    padre_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"))
    lider_colaborador_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # sin FK: evita ciclo con personal


class CentroCosto(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "centro_costo"
    __table_args__ = (UniqueConstraint("empresa_id", "codigo"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))  # el que usa contabilidad
    nombre: Mapped[str] = mapped_column(String(120))


class Cargo(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "cargo"
    __table_args__ = (
        CheckConstraint("nivel_riesgo_arl BETWEEN 1 AND 5", name="riesgo_arl_valido"),
        _ESQUEMA,
    )

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(150))
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"))
    nivel: Mapped[str | None] = mapped_column(String(40))
    nivel_riesgo_arl: Mapped[int] = mapped_column(SmallInteger)  # I a V (Decreto 1072, Decreto 768/2022)
    requiere_dotacion: Mapped[bool] = mapped_column(Boolean, default=False)
    es_critico: Mapped[bool] = mapped_column(Boolean, default=False)
    perfil: Mapped[dict | None] = mapped_column(JSONVariante)  # competencias, formación, experiencia
