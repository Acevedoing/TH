"""Bienestar (esquema `bienestar`): plan anual, actividades con asistencia, beneficios otorgados."""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin

_ESQUEMA = {"schema": "bienestar"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class TipoActividad(StrEnum):
    RECREATIVA = "recreativa"
    CULTURAL = "cultural"
    SALUD = "salud"
    INTEGRACION_FAMILIAR = "integracion_familiar"
    DEPORTIVA = "deportiva"
    RECONOCIMIENTO = "reconocimiento"


class EstadoActividad(StrEnum):
    PROGRAMADA = "programada"
    REALIZADA = "realizada"
    CANCELADA = "cancelada"


class TipoBeneficio(StrEnum):
    SALARIO_EMOCIONAL = "salario_emocional"
    RECONOCIMIENTO = "reconocimiento"
    DIA_LIBRE = "dia_libre"
    AUXILIO_EXTRALEGAL = "auxilio_extralegal"
    AUXILIO_CONECTIVIDAD = "auxilio_conectividad"


class PlanBienestar(AuditMixin, Base):
    __tablename__ = "plan_bienestar"
    __table_args__ = (UniqueConstraint("empresa_id", "anio"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    anio: Mapped[int] = mapped_column(Integer)
    presupuesto_total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    objetivo: Mapped[str | None] = mapped_column(Text)


class ActividadBienestar(AuditMixin, Base):
    __tablename__ = "actividad_bienestar"
    __table_args__ = _ESQUEMA

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bienestar.plan_bienestar.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[TipoActividad] = mapped_column(_enum(TipoActividad))
    aliado: Mapped[str | None] = mapped_column(String(150))  # caja de compensación u otro
    fecha_programada: Mapped[date] = mapped_column(Date)
    presupuesto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    costo_real: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    incluye_familia: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[EstadoActividad] = mapped_column(
        _enum(EstadoActividad), default=EstadoActividad.PROGRAMADA
    )
    descripcion: Mapped[str | None] = mapped_column(Text)
    # Encuesta de satisfacción (anónima) lanzada a los asistentes.
    aplicacion_encuesta_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("encuesta.aplicacion.id"))


class AsistenciaBienestar(AuditMixin, Base):
    __tablename__ = "asistencia_bienestar"
    __table_args__ = (UniqueConstraint("actividad_id", "colaborador_id"), _ESQUEMA)

    actividad_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bienestar.actividad_bienestar.id"), index=True
    )
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    acompanantes: Mapped[int] = mapped_column(Integer, default=0)


class Beneficio(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "beneficio"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[TipoBeneficio] = mapped_column(_enum(TipoBeneficio))
    # Explícito: si constituye salario cambia la base de liquidación (CST art. 128).
    constituye_salario: Mapped[bool] = mapped_column(Boolean, default=False)
    valor: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # valor sugerido
    descripcion: Mapped[str | None] = mapped_column(Text)


class BeneficioOtorgado(AuditMixin, Base):
    __tablename__ = "beneficio_otorgado"
    __table_args__ = _ESQUEMA

    beneficio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bienestar.beneficio.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    valor: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    motivo: Mapped[str] = mapped_column(String(300))
    genera_novedad_prenomina: Mapped[bool] = mapped_column(Boolean, default=False)
    anulado: Mapped[bool] = mapped_column(Boolean, default=False)
