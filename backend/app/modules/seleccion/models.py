"""Selección (esquema `seleccion`): vacantes, candidatos, postulaciones con su embudo y notas.

Los candidatos no son colaboradores: sus datos de contacto e identificación van cifrados, se
recogen con autorización expresa (Ley 1581 de 2012) y se depuran al vencer el plazo de conservación
si no autorizaron tenerlos en cuenta para futuras vacantes.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, TextoCifrado

_ESQUEMA = {"schema": "seleccion"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class EstadoVacante(StrEnum):
    BORRADOR = "borrador"
    PUBLICADA = "publicada"
    CERRADA = "cerrada"  # no recibe más postulaciones
    CUBIERTA = "cubierta"  # se contrataron todos los cupos


class EstadoPostulacion(StrEnum):
    RECIBIDA = "recibida"
    PRESELECCION = "preseleccion"
    ENTREVISTA = "entrevista"
    PRUEBAS = "pruebas"
    OFERTA = "oferta"
    CONTRATADA = "contratada"
    DESCARTADA = "descartada"
    RETIRADA = "retirada"  # el candidato desistió


class Vacante(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "vacante"
    __table_args__ = (UniqueConstraint("codigo"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(12))  # enlace público
    cargo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.cargo.id"))
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.area.id"))
    sede_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizacion.sede.id"))
    responsable_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("personal.colaborador.id")
    )  # jefe que entrevista
    titulo: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str] = mapped_column(Text)
    requisitos: Mapped[str | None] = mapped_column(Text)
    tipo_contrato: Mapped[str] = mapped_column(String(20))
    modalidad: Mapped[str] = mapped_column(String(20))
    salario_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salario_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    mostrar_salario: Mapped[bool] = mapped_column(Boolean, default=False)
    cupos: Mapped[int] = mapped_column(Integer, default=1)
    estado: Mapped[EstadoVacante] = mapped_column(_enum(EstadoVacante), default=EstadoVacante.BORRADOR)
    publicada_el: Mapped[date | None] = mapped_column(Date)
    cierra_el: Mapped[date | None] = mapped_column(Date)


class Candidato(AuditMixin, Base):
    __tablename__ = "candidato_empleo"
    __table_args__ = (UniqueConstraint("empresa_id", "numero_documento_hash"), _ESQUEMA)

    empresa_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizacion.empresa.id"), index=True)
    tipo_documento: Mapped[str] = mapped_column(String(5))
    numero_documento: Mapped[str | None] = mapped_column(TextoCifrado)
    numero_documento_hash: Mapped[str] = mapped_column(String(64))
    nombres: Mapped[str] = mapped_column(String(120))
    apellidos: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(TextoCifrado)
    celular: Mapped[str | None] = mapped_column(TextoCifrado)
    ciudad: Mapped[str | None] = mapped_column(String(80))
    politica_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("personal.politica_datos_version.id"))
    autorizado_at: Mapped[datetime] = mapped_column(FechaHoraUTC)
    ip: Mapped[str | None] = mapped_column(String(45))
    acepta_futuras: Mapped[bool] = mapped_column(Boolean, default=False)  # conservar para otras vacantes
    conservar_hasta: Mapped[date] = mapped_column(Date)
    depurado_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)  # datos personales eliminados


class Postulacion(AuditMixin, Base):
    __tablename__ = "postulacion"
    __table_args__ = (UniqueConstraint("vacante_id", "candidato_id"), _ESQUEMA)

    vacante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seleccion.vacante.id"), index=True)
    candidato_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seleccion.candidato_empleo.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoPostulacion] = mapped_column(
        _enum(EstadoPostulacion), default=EstadoPostulacion.RECIBIDA
    )
    estado_desde: Mapped[date] = mapped_column(Date)
    hoja_vida_clave: Mapped[str | None] = mapped_column(String(255))  # archivo cifrado
    hoja_vida_sha256: Mapped[str | None] = mapped_column(String(64))
    hoja_vida_tamano: Mapped[int | None] = mapped_column(Integer)
    presentacion: Mapped[str | None] = mapped_column(TextoCifrado)  # carta breve del candidato
    puntaje: Mapped[int | None] = mapped_column(Integer)  # 1 a 5
    motivo_descarte: Mapped[str | None] = mapped_column(Text)
    colaborador_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # al contratarlo
    # Huella (HMAC) de la IP de origen, para limitar postulaciones automatizadas; nunca la IP en claro.
    ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)


class NotaPostulacion(AuditMixin, Base):
    __tablename__ = "nota_postulacion"
    __table_args__ = _ESQUEMA

    postulacion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("seleccion.postulacion.id"), index=True)
    autor_usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    autor_nombre: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(12))  # nota | entrevista
    texto: Mapped[str] = mapped_column(TextoCifrado)
    calificacion: Mapped[int | None] = mapped_column(Integer)
