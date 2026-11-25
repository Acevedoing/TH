"""Encuestas con anonimato garantizado por diseño.

Esquema `encuesta` (identificado): encuesta, aplicación, participación (quién respondió, solo la fecha)
y respuestas identificadas (onboarding, retiro).

Esquema `encuesta_anon` (anónimo): NO hereda AuditMixin (sin created_by ni auditoría), UUID v4
aleatorio, sin hora y sin ninguna referencia a personas. Las respuestas esperan cifradas en
`respuesta_pendiente` y se publican por lotes en orden aleatorio, para que el orden de llegada
no permita cruzarlas con la participación.
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import AuditMixin
from app.shared.types import JSONVariante, TextoCifrado


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class TipoEncuesta(StrEnum):
    CLIMA = "clima"
    PULSO = "pulso"
    ENPS = "enps"
    ONBOARDING_30 = "onboarding_30"
    ONBOARDING_90 = "onboarding_90"
    RETIRO = "retiro"
    SATISFACCION_EVENTO = "satisfaccion_evento"
    LIBRE = "libre"


class EstadoAplicacion(StrEnum):
    ABIERTA = "abierta"
    CERRADA = "cerrada"


class Encuesta(AuditMixin, Base):
    __tablename__ = "encuesta"
    __table_args__ = {"schema": "encuesta"}

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[TipoEncuesta] = mapped_column(_enum(TipoEncuesta))
    anonima: Mapped[bool] = mapped_column(Boolean)
    descripcion: Mapped[str | None] = mapped_column(Text)
    preguntas: Mapped[list] = mapped_column(JSONVariante)


class Aplicacion(AuditMixin, Base):
    """Un lanzamiento de la encuesta. Congela las preguntas para que no cambien a mitad de camino."""

    __tablename__ = "aplicacion"
    __table_args__ = {"schema": "encuesta"}

    encuesta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("encuesta.encuesta.id"), index=True)
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoAplicacion] = mapped_column(
        _enum(EstadoAplicacion), default=EstadoAplicacion.ABIERTA
    )
    anonima: Mapped[bool] = mapped_column(Boolean)
    preguntas: Mapped[list] = mapped_column(JSONVariante)
    umbral_minimo_reporte: Mapped[int] = mapped_column(Integer, default=5)
    poblacion: Mapped[dict] = mapped_column(JSONVariante)

    encuesta: Mapped[Encuesta] = relationship(lazy="selectin")


class Participacion(AuditMixin, Base):
    """Quién debe responder y si ya lo hizo. Nunca contiene ni referencia el contenido anónimo."""

    __tablename__ = "participacion"
    __table_args__ = (UniqueConstraint("aplicacion_id", "colaborador_id"), {"schema": "encuesta"})
    # La hora exacta de la respuesta no debe quedar en la auditoría de la participación.
    __audit_ignorar__ = frozenset({"completada", "completada_fecha"})

    aplicacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("encuesta.aplicacion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    completada: Mapped[bool] = mapped_column(Boolean, default=False)
    completada_fecha: Mapped[date | None] = mapped_column(Date)


class RespuestaIdentificada(AuditMixin, Base):
    """Solo para encuestas no anónimas (onboarding, entrevista de retiro)."""

    __tablename__ = "respuesta_identificada"
    __table_args__ = (UniqueConstraint("aplicacion_id", "colaborador_id"), {"schema": "encuesta"})

    aplicacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("encuesta.aplicacion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    respuestas: Mapped[dict] = mapped_column(JSONVariante)


# ---------------- esquema anónimo ----------------


class RespuestaPendiente(Base):
    """Cola cifrada a la espera de completar un lote. Sin fechas ni referencias a personas."""

    __tablename__ = "respuesta_pendiente"
    __table_args__ = {"schema": "encuesta_anon"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    aplicacion_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    contenido: Mapped[str] = mapped_column(TextoCifrado)  # JSON {fecha, segmento, respuestas}


class RespuestaAnonima(Base):
    __tablename__ = "respuesta_anonima"
    __table_args__ = {"schema": "encuesta_anon"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    aplicacion_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    fecha: Mapped[date] = mapped_column(Date)  # solo el día
    segmento: Mapped[dict] = mapped_column(JSONVariante)  # área, sede, rango de antigüedad


class ItemRespuestaAnonima(Base):
    __tablename__ = "item_respuesta_anonima"
    __table_args__ = {"schema": "encuesta_anon"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    respuesta_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("encuesta_anon.respuesta_anonima.id"), index=True
    )
    pregunta_id: Mapped[str] = mapped_column(String(20))
    valor_num: Mapped[int | None] = mapped_column(Integer)
    opciones: Mapped[list | None] = mapped_column(JSONVariante)
    texto: Mapped[str | None] = mapped_column(Text)


class EstadoPlan(StrEnum):
    ABIERTO = "abierto"
    CERRADO = "cerrado"


class PlanAccion(AuditMixin, Base):
    """Plan de acción sobre una dimensión con resultado bajo. Solo se crea sobre grupos publicables
    (con al menos `umbral_minimo_reporte` respuestas) y guarda el resultado de partida como foto."""

    __tablename__ = "plan_accion"
    __table_args__ = {"schema": "encuesta"}

    aplicacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("encuesta.aplicacion.id"), index=True)
    dimension: Mapped[str] = mapped_column(String(80))
    segmento: Mapped[str | None] = mapped_column(String(150))  # p. ej. «Operaciones»; None = total
    favorable_inicial: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    n_respuestas: Mapped[int] = mapped_column(Integer)
    objetivo: Mapped[str] = mapped_column(Text)
    responsable_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha_limite: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoPlan] = mapped_column(_enum(EstadoPlan), default=EstadoPlan.ABIERTO)
    cierre: Mapped[str | None] = mapped_column(Text)

    acciones: Mapped[list["AccionPlan"]] = relationship(lazy="selectin", order_by="AccionPlan.fecha_limite")


class AccionPlan(AuditMixin, Base):
    __tablename__ = "accion_plan"
    __table_args__ = {"schema": "encuesta"}

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("encuesta.plan_accion.id"), index=True)
    descripcion: Mapped[str] = mapped_column(Text)
    responsable_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha_limite: Mapped[date] = mapped_column(Date)
    completada_el: Mapped[date | None] = mapped_column(Date)
    evidencia: Mapped[str | None] = mapped_column(Text)
