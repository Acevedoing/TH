from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin


class ParametroLegal(AuditMixin, Base):
    """Valor normativo con vigencia. En PostgreSQL, una restricción EXCLUDE impide solapamientos."""

    __tablename__ = "parametro_legal"
    __table_args__ = (
        UniqueConstraint("codigo", "vigente_desde"),
        CheckConstraint("(valor IS NOT NULL) <> (valor_texto IS NOT NULL)", name="un_solo_valor"),
        CheckConstraint("vigente_hasta IS NULL OR vigente_hasta >= vigente_desde", name="rango_valido"),
        {"schema": "param"},
    )

    codigo: Mapped[str] = mapped_column(String(60), index=True)
    valor: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    valor_texto: Mapped[str | None] = mapped_column(String(120))
    unidad: Mapped[str] = mapped_column(String(20))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_hasta: Mapped[date | None] = mapped_column(Date)
    norma_fuente: Mapped[str] = mapped_column(String(200))
    observacion: Mapped[str | None] = mapped_column(Text)


class Festivo(AuditMixin, Base):
    __tablename__ = "festivo"
    __table_args__ = {"schema": "param"}

    fecha: Mapped[date] = mapped_column(Date, unique=True)
    nombre: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(10))


class Smlmv(AuditMixin, Base):
    __tablename__ = "smlmv"
    __table_args__ = {"schema": "param"}

    anio: Mapped[int] = mapped_column(Integer, unique=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    auxilio_transporte: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    decreto: Mapped[str] = mapped_column(String(120))
