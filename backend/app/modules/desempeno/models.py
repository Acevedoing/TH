"""Gestión del desempeño (esquema `desempeno`): ciclos, competencias por cargo, objetivos,
evaluaciones 90/180/360, calibración y brechas que alimentan la formación."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "desempeno"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class TipoCiclo(StrEnum):
    PERIODO_PRUEBA = "periodo_prueba"
    ANUAL = "anual"
    SEMESTRAL = "semestral"


class Metodologia(StrEnum):
    G90 = "90"
    G180 = "180"
    G360 = "360"


class EstadoCiclo(StrEnum):
    BORRADOR = "borrador"
    ABIERTO = "abierto"
    CERRADO = "cerrado"


class EstadoEvaluacion(StrEnum):
    EN_CURSO = "en_curso"
    COMPLETADA = "completada"
    CALIBRADA = "calibrada"


class Relacion(StrEnum):
    AUTO = "auto"
    JEFE = "jefe"
    PAR = "par"
    COLABORADOR = "colaborador"


class Decision(StrEnum):
    """Solo para el periodo de prueba: la decisión la toma la empresa, no el sistema."""

    CONTINUAR = "continuar"
    NO_CONTINUAR = "no_continuar"


class Competencia(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "competencia"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    descripcion: Mapped[str | None] = mapped_column(Text)


class CompetenciaCargo(AuditMixin, Base):
    __tablename__ = "competencia_cargo"
    __table_args__ = (UniqueConstraint("cargo_id", "competencia_id"), _ESQUEMA)

    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"), index=True)
    competencia_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.competencia.id"))
    nivel_esperado: Mapped[int] = mapped_column(Integer)  # 1..escala


class Ciclo(AuditMixin, Base):
    __tablename__ = "ciclo"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[TipoCiclo] = mapped_column(_enum(TipoCiclo))
    metodologia: Mapped[Metodologia] = mapped_column(_enum(Metodologia))
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date] = mapped_column(Date)
    escala_max: Mapped[int] = mapped_column(Integer, default=5)
    # {"objetivos": 40, "competencias": 60, "relaciones": {"jefe": 50, "auto": 20, ...}}
    pesos: Mapped[dict] = mapped_column(JSONVariante)
    estado: Mapped[EstadoCiclo] = mapped_column(_enum(EstadoCiclo), default=EstadoCiclo.BORRADOR)


class Evaluacion(AuditMixin, Base):
    __tablename__ = "evaluacion"
    __table_args__ = (UniqueConstraint("ciclo_id", "evaluado_id"), _ESQUEMA)

    ciclo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.ciclo.id"), index=True)
    evaluado_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    contrato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contratos.contrato.id"))
    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"))
    jefe_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("personal.colaborador.id"))
    estado: Mapped[EstadoEvaluacion] = mapped_column(
        _enum(EstadoEvaluacion), default=EstadoEvaluacion.EN_CURSO
    )
    puntaje_competencias: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    puntaje_objetivos: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    puntaje_final: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    puntaje_calculado: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # antes de calibrar
    comentario_calibracion: Mapped[str | None] = mapped_column(Text)
    decision: Mapped[Decision | None] = mapped_column(_enum(Decision))
    retroalimentacion: Mapped[str | None] = mapped_column(Text)

    evaluadores: Mapped[list["EvaluacionEvaluador"]] = relationship(lazy="selectin")
    objetivos: Mapped[list["Objetivo"]] = relationship(lazy="selectin", order_by="Objetivo.orden")


class EvaluacionEvaluador(AuditMixin, Base):
    __tablename__ = "evaluacion_evaluador"
    __table_args__ = (UniqueConstraint("evaluacion_id", "evaluador_id"), _ESQUEMA)

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.evaluacion.id"), index=True)
    evaluador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    relacion: Mapped[Relacion] = mapped_column(_enum(Relacion))
    completada: Mapped[bool] = mapped_column(Boolean, default=False)
    completada_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)

    calificaciones: Mapped[list["Calificacion"]] = relationship(lazy="selectin")


class Calificacion(AuditMixin, Base):
    __tablename__ = "evaluacion_calificacion"
    __table_args__ = (UniqueConstraint("evaluador_fila_id", "competencia_id"), _ESQUEMA)

    evaluador_fila_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("desempeno.evaluacion_evaluador.id"), index=True
    )
    competencia_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.competencia.id"))
    puntaje: Mapped[int] = mapped_column(Integer)
    comentario: Mapped[str | None] = mapped_column(Text)


class Objetivo(AuditMixin, Base):
    __tablename__ = "objetivo"
    __table_args__ = _ESQUEMA

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.evaluacion.id"), index=True)
    orden: Mapped[int] = mapped_column(Integer)
    descripcion: Mapped[str] = mapped_column(String(300))
    indicador: Mapped[str] = mapped_column(String(200))
    meta: Mapped[str] = mapped_column(String(120))
    peso: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    resultado: Mapped[str | None] = mapped_column(String(200))
    cumplimiento_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))


class Brecha(AuditMixin, Base):
    __tablename__ = "brecha"
    __table_args__ = (UniqueConstraint("evaluacion_id", "competencia_id"), _ESQUEMA)

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.evaluacion.id"), index=True)
    competencia_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.competencia.id"))
    nivel_esperado: Mapped[int] = mapped_column(Integer)
    nivel_obtenido: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    curso_sugerido_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("formacion.curso.id"))
    plan_accion: Mapped[str | None] = mapped_column(Text)
    convocatoria_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("formacion.convocatoria.id"))


# ---------- desempeño continuo: 1:1 y retroalimentación ----------


class ReunionUnoAUno(AuditMixin, Base):
    """Conversación periódica jefe–colaborador. Las notas privadas son solo del jefe (cifradas)."""

    __tablename__ = "reunion_uno_a_uno"
    __table_args__ = _ESQUEMA

    jefe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    temas: Mapped[str | None] = mapped_column(Text)  # agenda compartida: ambos la editan
    notas_compartidas: Mapped[str | None] = mapped_column(Text)
    notas_privadas: Mapped[str | None] = mapped_column(TextoCifrado)

    acuerdos: Mapped[list["AcuerdoUnoAUno"]] = relationship(
        lazy="selectin", order_by="AcuerdoUnoAUno.created_at"
    )


class AcuerdoUnoAUno(AuditMixin, Base):
    __tablename__ = "acuerdo_uno_a_uno"
    __table_args__ = _ESQUEMA

    reunion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("desempeno.reunion_uno_a_uno.id"), index=True)
    descripcion: Mapped[str] = mapped_column(Text)
    responsable_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha_limite: Mapped[date | None] = mapped_column(Date)
    cumplido_el: Mapped[date | None] = mapped_column(Date)


class SolicitudFeedback(AuditMixin, Base):
    __tablename__ = "solicitud_feedback"
    __table_args__ = _ESQUEMA

    solicitante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    evaluador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    pregunta: Mapped[str] = mapped_column(Text)
    fecha: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(12), default="pendiente")  # pendiente | respondida | declinada


class Feedback(AuditMixin, Base):
    """Retroalimentación entre personas. La ven quien la da, quien la recibe y, si se autoriza,
    el jefe inmediato de quien la recibe (alimenta la evaluación del ciclo)."""

    __tablename__ = "feedback"
    __table_args__ = _ESQUEMA

    de_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    para_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    solicitud_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("desempeno.solicitud_feedback.id"))
    tipo: Mapped[str] = mapped_column(String(10))  # reconocer | mejorar
    mensaje: Mapped[str] = mapped_column(Text)
    compartir_con_jefe: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha: Mapped[date] = mapped_column(Date, index=True)
