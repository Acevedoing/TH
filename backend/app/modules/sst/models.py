"""SG-SST (esquema `sst`): exámenes médicos ocupacionales, restricciones, dotación y EPP,
y seguimiento de la batería de riesgo psicosocial.

El empleador guarda solo el concepto de aptitud y las recomendaciones; nunca la historia clínica
(custodia de la IPS). Recomendaciones y restricciones son datos de salud: van cifradas.
Los registros de SST se conservan mínimo 20 años (Decreto 1072/2015, art. 2.2.4.6.13): no se borran.
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.reglas_legales.sst import NivelRiesgo
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "sst"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class MomentoExamen(StrEnum):
    INGRESO = "ingreso"
    PERIODICO = "periodico"
    EGRESO = "egreso"
    POST_INCAPACIDAD = "post_incapacidad"
    CAMBIO_CARGO = "cambio_cargo"


class EstadoOrden(StrEnum):
    ORDENADA = "ordenada"
    REALIZADA = "realizada"
    ANULADA = "anulada"


class ConceptoAptitud(StrEnum):
    APTO = "apto"
    APTO_CON_RESTRICCIONES = "apto_con_restricciones"
    APLAZADO = "aplazado"
    NO_APTO = "no_apto"


class OrigenRestriccion(StrEnum):
    EXAMEN = "examen"
    INCAPACIDAD = "incapacidad"
    CALIFICACION_PCL = "calificacion_pcl"
    OTRO = "otro"


class TipoElemento(StrEnum):
    DOTACION = "dotacion"
    EPP = "epp"


class MotivoEntrega(StrEnum):
    DOTACION_LEY = "dotacion_ley"
    EPP_INICIAL = "epp_inicial"
    REPOSICION = "reposicion"


class EstadoActividad(StrEnum):
    PENDIENTE = "pendiente"
    EN_CURSO = "en_curso"
    CUMPLIDA = "cumplida"


# ---------- exámenes médicos ----------


class OrdenExamen(AuditMixin, Base):
    __tablename__ = "orden_examen"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    momento: Mapped[MomentoExamen] = mapped_column(_enum(MomentoExamen))
    examenes: Mapped[list] = mapped_column(JSONVariante)  # ["Examen ocupacional", "Audiometría", ...]
    ips: Mapped[str | None] = mapped_column(String(150))
    fecha_orden: Mapped[date] = mapped_column(Date)
    fecha_programada: Mapped[date | None] = mapped_column(Date)
    fecha_limite: Mapped[date | None] = mapped_column(Date)  # p. ej. 5 días hábiles para el egreso
    estado: Mapped[EstadoOrden] = mapped_column(_enum(EstadoOrden), default=EstadoOrden.ORDENADA)
    observacion: Mapped[str | None] = mapped_column(Text)


class ResultadoExamen(AuditMixin, Base):
    __tablename__ = "resultado_examen"
    __table_args__ = (UniqueConstraint("orden_id"), _ESQUEMA)

    orden_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sst.orden_examen.id"))
    fecha_realizacion: Mapped[date] = mapped_column(Date)
    concepto: Mapped[ConceptoAptitud] = mapped_column(_enum(ConceptoAptitud))
    recomendaciones: Mapped[str | None] = mapped_column(TextoCifrado)
    proximo_examen: Mapped[date | None] = mapped_column(Date)


class RestriccionMedica(AuditMixin, Base):
    __tablename__ = "restriccion_medica"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    origen: Mapped[OrigenRestriccion] = mapped_column(_enum(OrigenRestriccion))
    resultado_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sst.resultado_examen.id"))
    descripcion: Mapped[str] = mapped_column(TextoCifrado)
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)
    reubicacion_cargo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.cargo.id"))
    seguimiento: Mapped[str | None] = mapped_column(TextoCifrado)


# ---------- dotación y EPP ----------


class Elemento(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "elemento"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    tipo: Mapped[TipoElemento] = mapped_column(_enum(TipoElemento))
    nombre: Mapped[str] = mapped_column(String(150))
    requiere_talla: Mapped[bool] = mapped_column(Boolean, default=False)
    vida_util_dias: Mapped[int | None] = mapped_column(Integer)
    norma_tecnica: Mapped[str | None] = mapped_column(String(120))


class ElementoCargo(AuditMixin, Base):
    """Matriz de dotación y EPP por cargo."""

    __tablename__ = "elemento_cargo"
    __table_args__ = (UniqueConstraint("cargo_id", "elemento_id"), _ESQUEMA)

    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"), index=True)
    elemento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sst.elemento.id"))
    cantidad: Mapped[int] = mapped_column(Integer, default=1)


class EntregaElemento(AuditMixin, Base):
    __tablename__ = "entrega_elemento"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    elemento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sst.elemento.id"), index=True)
    cantidad: Mapped[int] = mapped_column(Integer)
    talla: Mapped[str | None] = mapped_column(String(20))
    fecha: Mapped[date] = mapped_column(Date)
    motivo: Mapped[MotivoEntrega] = mapped_column(_enum(MotivoEntrega))
    # Entrega legal de dotación a la que corresponde (año y número 1..3).
    dotacion_anio: Mapped[int | None] = mapped_column(Integer)
    dotacion_numero: Mapped[int | None] = mapped_column(Integer)
    proxima_reposicion: Mapped[date | None] = mapped_column(Date)
    recibido_conforme: Mapped[bool] = mapped_column(Boolean, default=True)
    observacion: Mapped[str | None] = mapped_column(Text)


# ---------- batería de riesgo psicosocial ----------


class PsicosocialAplicacion(AuditMixin, Base):
    """Seguimiento de la aplicación de la batería: la plataforma no aplica los instrumentos."""

    __tablename__ = "psicosocial_aplicacion"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    anio: Mapped[int] = mapped_column(Integer)
    proveedor: Mapped[str] = mapped_column(String(150))
    psicologo: Mapped[str] = mapped_column(String(150))
    licencia_sst: Mapped[str] = mapped_column(String(60))
    fecha_aplicacion: Mapped[date] = mapped_column(Date)
    poblacion_objetivo: Mapped[int] = mapped_column(Integer)
    evaluados: Mapped[int] = mapped_column(Integer)
    cobertura_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    nivel_riesgo_general: Mapped[NivelRiesgo] = mapped_column(_enum(NivelRiesgo))
    proxima_aplicacion: Mapped[date] = mapped_column(Date)
    observaciones: Mapped[str | None] = mapped_column(Text)


class PsicosocialResultado(AuditMixin, Base):
    """Resultado agregado por dominio (y opcionalmente por área). Nunca individual."""

    __tablename__ = "psicosocial_resultado"
    __table_args__ = _ESQUEMA

    aplicacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sst.psicosocial_aplicacion.id"), index=True)
    dominio: Mapped[str] = mapped_column(String(120))
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"))
    nivel_riesgo: Mapped[NivelRiesgo] = mapped_column(_enum(NivelRiesgo))
    n: Mapped[int] = mapped_column(Integer)


class ActividadIntervencion(AuditMixin, Base):
    __tablename__ = "actividad_intervencion"
    __table_args__ = _ESQUEMA

    aplicacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sst.psicosocial_aplicacion.id"), index=True)
    descripcion: Mapped[str] = mapped_column(Text)
    dominio: Mapped[str | None] = mapped_column(String(120))
    responsable: Mapped[str] = mapped_column(String(150))
    fecha: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoActividad] = mapped_column(_enum(EstadoActividad), default=EstadoActividad.PENDIENTE)
    evidencia: Mapped[str | None] = mapped_column(Text)
