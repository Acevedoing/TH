import uuid
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.reglas_legales.incapacidades import Origen
from app.shared.ids import uuid7
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "tiempos"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=30, values_callable=lambda e: [m.value for m in e])


class CategoriaNovedad(StrEnum):
    VACACIONES = "vacaciones"
    LICENCIA_REMUNERADA = "licencia_remunerada"
    LICENCIA_NO_REMUNERADA = "licencia_no_remunerada"
    PERMISO = "permiso"
    SUSPENSION = "suspension"
    AUSENCIA = "ausencia"


class Unidad(StrEnum):
    DIAS_HABILES = "dias_habiles"
    DIAS_CALENDARIO = "dias_calendario"
    HORAS = "horas"


class EstadoSolicitud(StrEnum):
    PENDIENTE = "pendiente"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"
    ANULADA = "anulada"


class EstadoCobro(StrEnum):
    PENDIENTE = "pendiente"
    RADICADA = "radicada"
    PAGADA = "pagada"
    RECHAZADA = "rechazada"
    NO_APLICA = "no_aplica"  # días a cargo del empleador


class TipoNovedad(AuditMixin, Base):
    """Catálogo de vacaciones, licencias, permisos y ausencias. El tope legal, si existe, se lee
    del parámetro `parametro_dias_max` vigente a la fecha de inicio."""

    __tablename__ = "tipo_novedad"
    __table_args__ = (UniqueConstraint("codigo"), _ESQUEMA)

    codigo: Mapped[str] = mapped_column(String(10))
    nombre: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[CategoriaNovedad] = mapped_column(_enum(CategoriaNovedad))
    remunerada: Mapped[bool] = mapped_column(Boolean)
    unidad: Mapped[Unidad] = mapped_column(_enum(Unidad))
    parametro_dias_max: Mapped[str | None] = mapped_column(String(60))
    requiere_soporte: Mapped[bool] = mapped_column(Boolean, default=False)
    norma: Mapped[str] = mapped_column(String(200))
    codigo_exportacion: Mapped[str] = mapped_column(String(20))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)


class SolicitudNovedad(AuditMixin, Base):
    __tablename__ = "solicitud_novedad"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    tipo_novedad_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tiempos.tipo_novedad.id"))
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date] = mapped_column(Date)
    horas: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(6, 2))  # en la unidad del tipo
    fecha_reintegro: Mapped[date | None] = mapped_column(Date)
    motivo: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[EstadoSolicitud] = mapped_column(_enum(EstadoSolicitud), default=EstadoSolicitud.PENDIENTE)
    solicitada_por: Mapped[uuid.UUID] = mapped_column(Uuid)
    decidida_por: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    decidida_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    comentario_decision: Mapped[str | None] = mapped_column(Text)

    tipo: Mapped[TipoNovedad] = relationship(lazy="selectin")


class Incapacidad(AuditMixin, Base):
    __tablename__ = "incapacidad"
    __table_args__ = _ESQUEMA
    __audit_mask__ = frozenset({"diagnostico_cie10"})

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    origen: Mapped[Origen] = mapped_column(_enum(Origen))
    tipo: Mapped[str] = mapped_column(
        String(30)
    )  # enfermedad_general | accidente_trabajo | enfermedad_laboral
    prorroga_de_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tiempos.incapacidad.id"))
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date] = mapped_column(Date)
    dias: Mapped[int] = mapped_column(Integer)
    dias_previos: Mapped[int] = mapped_column(Integer, default=0)  # acumulados por las prórrogas anteriores
    diagnostico_cie10: Mapped[str | None] = mapped_column(TextoCifrado)  # dato de salud (Ley 1581 art. 5)
    entidad_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("personal.entidad_ss.id"))
    numero_radicado: Mapped[str | None] = mapped_column(String(40))
    estado_cobro: Mapped[EstadoCobro] = mapped_column(_enum(EstadoCobro), default=EstadoCobro.PENDIENTE)
    valor_reconocido: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    anulada: Mapped[bool] = mapped_column(Boolean, default=False)


class RegistroHoras(AuditMixin, Base):
    """Horas trabajadas en hora local de Colombia (sin horario de verano). Si hora_fin <= hora_inicio,
    el turno termina al día siguiente."""

    __tablename__ = "registro_horas"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date, index=True)
    hora_inicio: Mapped[time] = mapped_column(Time)
    hora_fin: Mapped[time] = mapped_column(Time)
    es_extra: Mapped[bool] = mapped_column(Boolean)
    motivo: Mapped[str | None] = mapped_column(Text)
    calculo: Mapped[dict] = mapped_column(
        JSONVariante
    )  # horas por concepto, porcentajes y parámetros aplicados
    anulado: Mapped[bool] = mapped_column(Boolean, default=False)


class EstadoCorte(StrEnum):
    ABIERTO = "abierto"
    CERRADO = "cerrado"


class PrenominaCorte(AuditMixin, Base):
    __tablename__ = "prenomina_corte"
    __table_args__ = (UniqueConstraint("empresa_id", "periodo_desde", "periodo_hasta"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"))
    periodo_desde: Mapped[date] = mapped_column(Date)
    periodo_hasta: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoCorte] = mapped_column(_enum(EstadoCorte), default=EstadoCorte.ABIERTO)
    cerrado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    cerrado_por: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class PrenominaItem(Base):
    """Fotografía del consolidado al cerrar el corte (no se recalcula después)."""

    __tablename__ = "prenomina_item"
    __table_args__ = _ESQUEMA

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    corte_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tiempos.prenomina_corte.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    concepto: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    unidad: Mapped[str] = mapped_column(String(20))
    detalle: Mapped[str] = mapped_column(String(200))
    origen_tipo: Mapped[str] = mapped_column(String(30))
    origen_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)


# ======================= asistencia (marcación) =======================


class PuntoMarcacion(AuditMixin, SoftDeleteMixin, Base):
    """Lugar donde se marca: muestra un QR rotativo y, si tiene coordenadas, define una geocerca."""

    __tablename__ = "punto_marcacion"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    sede_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.sede.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    latitud: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitud: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    radio_m: Mapped[int | None] = mapped_column(Integer)  # geocerca; sin coordenadas solo se marca por QR


class Marcacion(AuditMixin, Base):
    """Marca de entrada o salida. Por minimización de datos (Ley 1581) no se guardan las coordenadas
    del teléfono: solo el punto y la distancia a él."""

    __tablename__ = "marcacion"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(8))  # entrada | salida
    instante: Mapped[datetime] = mapped_column(FechaHoraUTC, index=True)
    metodo: Mapped[str] = mapped_column(String(8))  # qr | gps | manual
    punto_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tiempos.punto_marcacion.id"))
    distancia_m: Mapped[int | None] = mapped_column(Integer)
    registrada_por: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # usuario, en las manuales
    motivo: Mapped[str | None] = mapped_column(Text)
    anulada: Mapped[bool] = mapped_column(Boolean, default=False)
    motivo_anulacion: Mapped[str | None] = mapped_column(Text)


class JornadaAprobada(AuditMixin, Base):
    """Jornada marcada que el jefe aprobó: genera los registros de horas (recargos y extras)."""

    __tablename__ = "jornada_aprobada"
    __table_args__ = (UniqueConstraint("colaborador_id", "fecha"), _ESQUEMA)

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    horas_trabajadas: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    horas_extra: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    extra_autorizada: Mapped[bool] = mapped_column(Boolean)
    registros: Mapped[list] = mapped_column(JSONVariante)  # ids de registro_horas generados
    aprobada_por: Mapped[uuid.UUID] = mapped_column(Uuid)
