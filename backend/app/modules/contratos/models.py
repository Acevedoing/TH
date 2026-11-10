import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.reglas_legales.contratos import CausalTerminacion, ClasificacionRetiro, TipoContrato, TipoSalario
from app.shared.models import AuditMixin
from app.shared.types import JSONVariante

_ESQUEMA = {"schema": "contratos"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=30, values_callable=lambda e: [m.value for m in e])


class EstadoContrato(StrEnum):
    VIGENTE = "vigente"
    TERMINADO = "terminado"
    ANULADO = "anulado"


class Modalidad(StrEnum):
    PRESENCIAL = "presencial"
    REMOTO = "remoto"
    TELETRABAJO = "teletrabajo"
    TRABAJO_EN_CASA = "trabajo_en_casa"
    HIBRIDO = "hibrido"


class Contrato(AuditMixin, Base):
    """Los contratos no se borran: se terminan o se anulan (si se registraron por error)."""

    __tablename__ = "contrato"
    __table_args__ = (UniqueConstraint("empresa_id", "numero"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"))
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    numero: Mapped[str] = mapped_column(String(30))
    tipo: Mapped[TipoContrato] = mapped_column(_enum(TipoContrato))
    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"))
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"), index=True)
    sede_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.sede.id"), index=True)
    centro_costo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.centro_costo.id"))
    jefe_inmediato_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("personal.colaborador.id"), index=True
    )
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin_pactada: Mapped[date | None] = mapped_column(Date)
    fecha_fin_vigente: Mapped[date | None] = mapped_column(Date)  # con prórrogas
    descripcion_obra: Mapped[str | None] = mapped_column(Text)
    salario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    tipo_salario: Mapped[TipoSalario] = mapped_column(_enum(TipoSalario))
    horas_semanales: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    modalidad: Mapped[Modalidad] = mapped_column(_enum(Modalidad))
    periodo_prueba_dias: Mapped[int] = mapped_column(Integer, default=0)
    sabado_laboral: Mapped[bool] = mapped_column(Boolean, default=False)  # define si el sábado es hábil
    preaviso_notificado_el: Mapped[date | None] = mapped_column(Date)
    estado: Mapped[EstadoContrato] = mapped_column(_enum(EstadoContrato), default=EstadoContrato.VIGENTE)

    colaborador: Mapped["Colaborador"] = relationship(foreign_keys=[colaborador_id], lazy="selectin")  # noqa: F821
    prorrogas: Mapped[list["Prorroga"]] = relationship(lazy="selectin", order_by="Prorroga.numero")
    terminacion: Mapped["Terminacion | None"] = relationship(lazy="selectin")

    @property
    def colaborador_nombre(self) -> str:
        return f"{self.colaborador.nombres} {self.colaborador.apellidos}"


class Prorroga(AuditMixin, Base):
    __tablename__ = "prorroga"
    __table_args__ = (UniqueConstraint("contrato_id", "numero"), _ESQUEMA)

    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"))
    numero: Mapped[int] = mapped_column(Integer)
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date] = mapped_column(Date)
    origen: Mapped[str] = mapped_column(String(12))  # pactada | automatica


class Otrosi(AuditMixin, Base):
    __tablename__ = "otrosi"
    __table_args__ = _ESQUEMA

    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"), index=True)
    vigente_desde: Mapped[date] = mapped_column(Date)
    valor_anterior: Mapped[dict] = mapped_column(JSONVariante)
    valor_nuevo: Mapped[dict] = mapped_column(JSONVariante)
    descripcion: Mapped[str] = mapped_column(Text)


class Terminacion(AuditMixin, Base):
    __tablename__ = "terminacion"
    __table_args__ = (UniqueConstraint("contrato_id"), _ESQUEMA)

    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"))
    fecha: Mapped[date] = mapped_column(Date)
    causal: Mapped[CausalTerminacion] = mapped_column(_enum(CausalTerminacion))
    clasificacion: Mapped[ClasificacionRetiro] = mapped_column(_enum(ClasificacionRetiro))
    observaciones: Mapped[str | None] = mapped_column(Text)
