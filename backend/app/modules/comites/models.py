"""Comités (esquema `comites`): COPASST o vigía de SST, Comité de Convivencia Laboral, brigada y otros;
elecciones con voto secreto, miembros, reuniones con acta, compromisos y casos de convivencia.

Voto secreto: `votante` registra quién votó (sin el voto) y el voto solo incrementa un contador del
candidato, que no se audita. No existe ninguna fila que una a una persona con su voto.
Casos de convivencia (Ley 1010/2006): descripción, partes y actuaciones cifradas; solo los ve quien tenga
`convivencia_caso:gestionar` (el comité), ni siquiera Talento Humano.
"""

import uuid
from datetime import date
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "comites"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class TipoComite(StrEnum):
    COPASST = "copasst"
    VIGIA_SST = "vigia_sst"
    CONVIVENCIA = "convivencia"
    BRIGADA = "brigada"
    OTRO = "otro"


class Representacion(StrEnum):
    EMPLEADOR = "empleador"
    TRABAJADORES = "trabajadores"


class Calidad(StrEnum):
    PRINCIPAL = "principal"
    SUPLENTE = "suplente"


class EstadoEleccion(StrEnum):
    INSCRIPCION = "inscripcion"
    VOTACION = "votacion"
    ESCRUTADA = "escrutada"


class EstadoCaso(StrEnum):
    RECIBIDO = "recibido"
    EN_TRAMITE = "en_tramite"
    CONCILIADO = "conciliado"
    CERRADO_SIN_ACUERDO = "cerrado_sin_acuerdo"
    REMITIDO = "remitido"


class Comite(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "comite"
    __table_args__ = _ESQUEMA

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    tipo: Mapped[TipoComite] = mapped_column(_enum(TipoComite))
    nombre: Mapped[str] = mapped_column(String(150))
    periodo_desde: Mapped[date] = mapped_column(Date)
    periodo_hasta: Mapped[date] = mapped_column(Date)


class Miembro(AuditMixin, Base):
    __tablename__ = "miembro_comite"
    __table_args__ = _ESQUEMA

    comite_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.comite.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    representacion: Mapped[Representacion] = mapped_column(_enum(Representacion))
    calidad: Mapped[Calidad] = mapped_column(_enum(Calidad))
    cargo_comite: Mapped[str | None] = mapped_column(String(30))  # presidente | secretario
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)  # retiro del comité


class Eleccion(AuditMixin, Base):
    __tablename__ = "eleccion"
    __table_args__ = _ESQUEMA

    comite_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.comite.id"), index=True)
    fecha_convocatoria: Mapped[date] = mapped_column(Date)
    votacion_desde: Mapped[date] = mapped_column(Date)
    votacion_hasta: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoEleccion] = mapped_column(_enum(EstadoEleccion), default=EstadoEleccion.INSCRIPCION)
    votos_en_blanco: Mapped[int] = mapped_column(Integer, default=0)
    resultado: Mapped[dict | None] = mapped_column(JSONVariante)  # escrutinio
    # El conteo en blanco cambia con cada voto: no se audita (rompería el secreto por la hora del cambio).
    __audit_ignorar__ = frozenset({"votos_en_blanco"})


class Candidato(AuditMixin, Base):
    __tablename__ = "candidato"
    __table_args__ = (UniqueConstraint("eleccion_id", "colaborador_id"), _ESQUEMA)
    __audit_ignorar__ = frozenset({"votos"})

    eleccion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.eleccion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"))
    votos: Mapped[int] = mapped_column(Integer, default=0)


class Votante(Base):
    """Quién votó y cuándo (solo la fecha), para impedir el doble voto. Nunca guarda el voto.
    Sin AuditMixin: la auditoría no debe registrar la hora exacta del voto."""

    __tablename__ = "votante"
    __table_args__ = (UniqueConstraint("eleccion_id", "colaborador_id"), _ESQUEMA)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    eleccion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.eleccion.id"), index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"))
    fecha: Mapped[date] = mapped_column(Date)


class Reunion(AuditMixin, Base):
    __tablename__ = "reunion_comite"
    __table_args__ = _ESQUEMA

    comite_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.comite.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    extraordinaria: Mapped[bool] = mapped_column(Boolean, default=False)
    asistentes: Mapped[list] = mapped_column(JSONVariante)  # ids de miembros presentes
    quorum: Mapped[bool] = mapped_column(Boolean)
    acta: Mapped[str] = mapped_column(TextoCifrado)  # en convivencia es confidencial


class Compromiso(AuditMixin, Base):
    __tablename__ = "compromiso_comite"
    __table_args__ = _ESQUEMA

    reunion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.reunion_comite.id"), index=True)
    descripcion: Mapped[str] = mapped_column(String(500))
    responsable_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("personal.colaborador.id"))
    fecha_compromiso: Mapped[date] = mapped_column(Date)
    cumplido_el: Mapped[date | None] = mapped_column(Date)
    evidencia: Mapped[str | None] = mapped_column(Text)


class CasoConvivencia(AuditMixin, Base):
    __tablename__ = "caso_convivencia"
    __table_args__ = (UniqueConstraint("comite_id", "radicado"), _ESQUEMA)

    comite_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comites.comite.id"), index=True)
    radicado: Mapped[str] = mapped_column(String(20))
    fecha_recepcion: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoCaso] = mapped_column(_enum(EstadoCaso), default=EstadoCaso.RECIBIDO)
    descripcion: Mapped[str] = mapped_column(TextoCifrado)
    partes: Mapped[str] = mapped_column(TextoCifrado)
    actuaciones: Mapped[str | None] = mapped_column(TextoCifrado)
    fecha_cierre: Mapped[date | None] = mapped_column(Date)
