import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "formacion"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class CategoriaCurso(StrEnum):
    INDUCCION = "induccion"
    REINDUCCION = "reinduccion"
    TECNICA = "tecnica"
    BLANDA = "blanda"
    SST = "sst"
    PESV = "pesv"
    CERTIFICACION_CRITICA = "certificacion_critica"


class Modalidad(StrEnum):
    PRESENCIAL = "presencial"
    VIRTUAL = "virtual"
    MIXTA = "mixta"


class EstadoSesion(StrEnum):
    PROGRAMADA = "programada"
    REALIZADA = "realizada"
    CANCELADA = "cancelada"


class Curso(AuditMixin, SoftDeleteMixin, Base):
    """Las preguntas de evaluación viven en `evaluacion` (lista de {texto, opciones, correcta});
    la respuesta correcta nunca se envía a los participantes."""

    __tablename__ = "curso"
    __table_args__ = (UniqueConstraint("empresa_id", "codigo"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"))
    codigo: Mapped[str] = mapped_column(String(20))
    nombre: Mapped[str] = mapped_column(String(200))
    categoria: Mapped[CategoriaCurso] = mapped_column(_enum(CategoriaCurso))
    modalidad: Mapped[Modalidad] = mapped_column(_enum(Modalidad))
    horas: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    vigencia_meses: Mapped[int | None] = mapped_column(Integer)  # None: no vence
    puntaje_minimo: Mapped[int] = mapped_column(Integer, default=70)
    descripcion: Mapped[str | None] = mapped_column(Text)
    evaluacion: Mapped[list] = mapped_column(JSONVariante, default=list)


class RequisitoFormacion(AuditMixin, Base):
    """Matriz de formación: qué curso exige cada cargo y en qué plazo desde el ingreso."""

    __tablename__ = "requisito_formacion"
    __table_args__ = (UniqueConstraint("curso_id", "cargo_id"), _ESQUEMA)

    curso_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.curso.id"))
    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"), index=True)
    plazo_dias_ingreso: Mapped[int] = mapped_column(Integer, default=30)

    curso: Mapped[Curso] = relationship(lazy="selectin")


class Sesion(AuditMixin, Base):
    __tablename__ = "sesion"
    __table_args__ = _ESQUEMA

    curso_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.curso.id"), index=True)
    inicio: Mapped[datetime] = mapped_column(FechaHoraUTC)
    fin: Mapped[datetime] = mapped_column(FechaHoraUTC)
    lugar: Mapped[str] = mapped_column(String(200))  # sala o enlace de la reunión virtual
    facilitador: Mapped[str] = mapped_column(String(150))
    cupo: Mapped[int | None] = mapped_column(Integer)
    estado: Mapped[EstadoSesion] = mapped_column(_enum(EstadoSesion), default=EstadoSesion.PROGRAMADA)

    curso: Mapped[Curso] = relationship(lazy="selectin")


class Convocatoria(AuditMixin, Base):
    __tablename__ = "convocatoria"
    __table_args__ = (UniqueConstraint("sesion_id", "colaborador_id"), _ESQUEMA)

    sesion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.sesion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)


class Asistencia(AuditMixin, Base):
    __tablename__ = "asistencia"
    __table_args__ = (UniqueConstraint("sesion_id", "colaborador_id"), _ESQUEMA)
    __audit_mask__ = frozenset({"firma_imagen"})

    sesion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.sesion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    registrada_at: Mapped[datetime] = mapped_column(FechaHoraUTC)
    metodo: Mapped[str] = mapped_column(String(10))  # qr | manual
    firma_imagen: Mapped[str | None] = mapped_column(TextoCifrado)
    ip: Mapped[str | None] = mapped_column(String(45))


class IntentoEvaluacion(AuditMixin, Base):
    __tablename__ = "intento_evaluacion"
    __table_args__ = _ESQUEMA

    sesion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.sesion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    momento: Mapped[str] = mapped_column(String(4))  # pre | post
    puntaje: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    aprobado: Mapped[bool] = mapped_column(Boolean)
    respuestas: Mapped[list] = mapped_column(JSONVariante)


class Certificado(AuditMixin, Base):
    __tablename__ = "certificado"
    __table_args__ = (UniqueConstraint("codigo_verificacion"), _ESQUEMA)

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    curso_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("formacion.curso.id"), index=True)
    sesion_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("formacion.sesion.id"))
    archivo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documento.archivo.id")
    )  # soporte externo
    origen: Mapped[str] = mapped_column(String(10))  # interno | externo
    codigo_verificacion: Mapped[str] = mapped_column(String(16))
    emitido_el: Mapped[date] = mapped_column(Date)
    vence_el: Mapped[date | None] = mapped_column(Date)
    puntaje: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    emisor_externo: Mapped[str | None] = mapped_column(String(200))
    revocado: Mapped[bool] = mapped_column(Boolean, default=False)

    curso: Mapped[Curso] = relationship(lazy="selectin")
