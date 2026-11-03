import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.rbac import Alcance
from app.shared.models import AuditMixin, SoftDeleteMixin, UUIDPkMixin
from app.shared.types import FechaHoraUTC, ahora_utc


def tipo_alcance() -> Enum:
    return Enum(Alcance, native_enum=False, length=10, values_callable=lambda e: [m.value for m in e])


rol_permiso = Table(
    "rol_permiso",
    Base.metadata,
    Column("rol_id", Uuid, ForeignKey("seguridad.rol.id", ondelete="CASCADE"), primary_key=True),
    Column("permiso_id", Uuid, ForeignKey("seguridad.permiso.id", ondelete="CASCADE"), primary_key=True),
    schema="seguridad",
)


class Permiso(UUIDPkMixin, Base):
    __tablename__ = "permiso"
    __table_args__ = {"schema": "seguridad"}

    codigo: Mapped[str] = mapped_column(String(80), unique=True)
    modulo: Mapped[str] = mapped_column(String(40))
    descripcion: Mapped[str] = mapped_column(String(255))


class Rol(AuditMixin, Base):
    __tablename__ = "rol"
    __table_args__ = {"schema": "seguridad"}

    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    nombre: Mapped[str] = mapped_column(String(100))
    alcance_por_defecto: Mapped[Alcance] = mapped_column(tipo_alcance())
    es_sistema: Mapped[bool] = mapped_column(Boolean, default=False)
    permisos: Mapped[list[Permiso]] = relationship(secondary=rol_permiso, lazy="selectin")


class Usuario(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "usuario"
    __table_args__ = (
        Index(
            "uq_usuario_email_vigente",
            "email",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
        {"schema": "seguridad"},
    )
    __audit_mask__ = frozenset({"password_hash"})
    __audit_ignorar__ = frozenset({"ultimo_acceso", "intentos_fallidos"})

    email: Mapped[str] = mapped_column(String(254))
    nombre: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(255))
    colaborador_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("personal.colaborador.id"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    debe_cambiar_password: Mapped[bool] = mapped_column(Boolean, default=False)
    intentos_fallidos: Mapped[int] = mapped_column(Integer, default=0)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    ultimo_acceso: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    token_version: Mapped[int] = mapped_column(Integer, default=1)

    asignaciones: Mapped[list["UsuarioRol"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", lazy="selectin"
    )


class UsuarioRol(AuditMixin, Base):
    __tablename__ = "usuario_rol"
    __table_args__ = (UniqueConstraint("usuario_id", "rol_id"), {"schema": "seguridad"})

    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seguridad.usuario.id", ondelete="CASCADE"))
    rol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seguridad.rol.id"))
    alcance: Mapped[Alcance] = mapped_column(tipo_alcance())
    alcance_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # sede o área

    usuario: Mapped[Usuario] = relationship(back_populates="asignaciones")
    rol: Mapped[Rol] = relationship(lazy="selectin")


class RefreshToken(UUIDPkMixin, Base):
    __tablename__ = "refresh_token"
    __table_args__ = {"schema": "seguridad"}

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("seguridad.usuario.id", ondelete="CASCADE"), index=True
    )
    familia: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_at: Mapped[datetime] = mapped_column(FechaHoraUTC)
    revocado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    created_at: Mapped[datetime] = mapped_column(FechaHoraUTC, default=ahora_utc)
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
