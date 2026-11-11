"""Ciclo de vida: onboarding, offboarding, paz y salvo, activos y accesos (esquema `ciclo_vida`)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante

_ESQUEMA = {"schema": "ciclo_vida"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class TipoProceso(StrEnum):
    ONBOARDING = "onboarding"
    OFFBOARDING = "offboarding"


class AreaResponsable(StrEnum):
    TH = "TH"
    JEFE = "JEFE"
    TI = "TI"
    HSEQ = "HSEQ"
    ALMACEN = "ALMACEN"
    CONTABILIDAD = "CONTABILIDAD"


class EstadoProceso(StrEnum):
    ABIERTO = "abierto"
    CERRADO = "cerrado"
    CANCELADO = "cancelado"


class EstadoTarea(StrEnum):
    PENDIENTE = "pendiente"
    COMPLETADA = "completada"
    NO_APLICA = "no_aplica"


class EstadoPazSalvo(StrEnum):
    PENDIENTE = "pendiente"
    APROBADO = "aprobado"
    CON_PENDIENTES = "con_pendientes"


class TipoActivo(StrEnum):
    TI = "TI"
    HERRAMIENTA = "herramienta"
    VEHICULO = "vehiculo"
    LLAVE = "llave"
    TARJETA = "tarjeta"
    DOTACION = "dotacion"
    OTRO = "otro"


class PlantillaChecklist(AuditMixin, SoftDeleteMixin, Base):
    """Lista de tareas para un ingreso o un retiro. Con `cargo_id` aplica solo a ese cargo."""

    __tablename__ = "plantilla_checklist"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    tipo: Mapped[TipoProceso] = mapped_column(_enum(TipoProceso))
    cargo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.cargo.id"))
    nombre: Mapped[str] = mapped_column(String(150))

    tareas: Mapped[list["PlantillaTarea"]] = relationship(lazy="selectin", order_by="PlantillaTarea.orden")


class PlantillaTarea(AuditMixin, Base):
    __tablename__ = "plantilla_tarea"
    __table_args__ = _ESQUEMA

    plantilla_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ciclo_vida.plantilla_checklist.id"), index=True
    )
    orden: Mapped[int] = mapped_column(Integer)
    nombre: Mapped[str] = mapped_column(String(200))
    area_responsable: Mapped[AreaResponsable] = mapped_column(_enum(AreaResponsable))
    dias_desde_evento: Mapped[int] = mapped_column(Integer, default=0)
    obligatoria: Mapped[bool] = mapped_column(Boolean, default=True)


class Proceso(AuditMixin, Base):
    __tablename__ = "proceso"
    __table_args__ = (UniqueConstraint("contrato_id", "tipo"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"))
    tipo: Mapped[TipoProceso] = mapped_column(_enum(TipoProceso))
    fecha_evento: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoProceso] = mapped_column(_enum(EstadoProceso), default=EstadoProceso.ABIERTO)
    cerrado_el: Mapped[date | None] = mapped_column(Date)
    observaciones: Mapped[str | None] = mapped_column(Text)

    tareas: Mapped[list["ProcesoTarea"]] = relationship(lazy="selectin", order_by="ProcesoTarea.orden")
    paz_salvos: Mapped[list["PazSalvo"]] = relationship(lazy="selectin", order_by="PazSalvo.area")


class ProcesoTarea(AuditMixin, Base):
    __tablename__ = "proceso_tarea"
    __table_args__ = _ESQUEMA

    proceso_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ciclo_vida.proceso.id"), index=True)
    orden: Mapped[int] = mapped_column(Integer)
    nombre: Mapped[str] = mapped_column(String(200))
    area_responsable: Mapped[AreaResponsable] = mapped_column(_enum(AreaResponsable))
    obligatoria: Mapped[bool] = mapped_column(Boolean, default=True)
    vence_el: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoTarea] = mapped_column(_enum(EstadoTarea), default=EstadoTarea.PENDIENTE)
    completada_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("seguridad.usuario.id"))
    completada_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    observacion: Mapped[str | None] = mapped_column(Text)


class PazSalvo(AuditMixin, Base):
    __tablename__ = "paz_salvo"
    __table_args__ = (UniqueConstraint("proceso_id", "area"), _ESQUEMA)

    proceso_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ciclo_vida.proceso.id"), index=True)
    area: Mapped[AreaResponsable] = mapped_column(_enum(AreaResponsable))
    estado: Mapped[EstadoPazSalvo] = mapped_column(_enum(EstadoPazSalvo), default=EstadoPazSalvo.PENDIENTE)
    pendientes: Mapped[list] = mapped_column(JSONVariante, default=list)
    valor_descuento: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    aprobador_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("seguridad.usuario.id"))
    firmado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)


class ActivoAsignado(AuditMixin, Base):
    __tablename__ = "activo_asignado"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    tipo: Mapped[TipoActivo] = mapped_column(_enum(TipoActivo))
    descripcion: Mapped[str] = mapped_column(String(200))
    serial: Mapped[str | None] = mapped_column(String(80))
    entregado_el: Mapped[date] = mapped_column(Date)
    devuelto_el: Mapped[date | None] = mapped_column(Date)
    estado_devolucion: Mapped[str | None] = mapped_column(String(20))  # bueno | danado | perdido


class AccesoSistema(AuditMixin, Base):
    __tablename__ = "acceso_sistema"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    sistema: Mapped[str] = mapped_column(String(100))
    usuario: Mapped[str | None] = mapped_column(String(120))
    otorgado_el: Mapped[date] = mapped_column(Date)
    bloqueado_el: Mapped[date | None] = mapped_column(Date)
