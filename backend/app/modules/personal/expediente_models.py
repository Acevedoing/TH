"""Expediente del colaborador (esquema `personal`): contactos de emergencia, núcleo familiar y beneficiarios,
formación académica, experiencia laboral y antecedentes. Cada registro puede enlazar su soporte en
`documento.archivo` (cifrado en disco). Se retiran con borrado lógico: el historial se conserva."""

import uuid
from datetime import date
from enum import StrEnum

from sqlalchemy import Boolean, Date, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import JSONVariante, TextoCifrado

_ESQUEMA = {"schema": "personal"}


def _enum(tipo: type[StrEnum]) -> Enum:
    return Enum(tipo, native_enum=False, length=25, values_callable=lambda e: [m.value for m in e])


class Parentesco(StrEnum):
    CONYUGE = "conyuge"
    COMPANERO_PERMANENTE = "companero_permanente"
    HIJO = "hijo"
    HIJASTRO = "hijastro"
    PADRE = "padre"
    MADRE = "madre"
    HERMANO = "hermano"
    OTRO = "otro"


class NivelAcademico(StrEnum):
    BACHILLER = "bachiller"
    TECNICO = "tecnico"
    TECNOLOGO = "tecnologo"
    PROFESIONAL = "profesional"
    ESPECIALIZACION = "especializacion"
    MAESTRIA = "maestria"
    DOCTORADO = "doctorado"
    CURSO = "curso"


class TipoAntecedente(StrEnum):
    PROCURADURIA = "procuraduria"
    CONTRALORIA = "contraloria"
    POLICIA = "policia"
    RNMC = "rnmc"  # Registro Nacional de Medidas Correctivas
    REFERENCIA_LABORAL = "referencia_laboral"
    REFERENCIA_PERSONAL = "referencia_personal"


class ResultadoAntecedente(StrEnum):
    SIN_ANOTACIONES = "sin_anotaciones"
    CON_ANOTACIONES = "con_anotaciones"
    FAVORABLE = "favorable"
    DESFAVORABLE = "desfavorable"


class ContactoEmergencia(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "contacto_emergencia"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(150))
    parentesco: Mapped[Parentesco] = mapped_column(_enum(Parentesco))
    telefono: Mapped[str] = mapped_column(TextoCifrado)
    principal: Mapped[bool] = mapped_column(Boolean, default=False)


class Familiar(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "familiar"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    nombres: Mapped[str] = mapped_column(String(150))
    parentesco: Mapped[Parentesco] = mapped_column(_enum(Parentesco))
    fecha_nacimiento: Mapped[date | None] = mapped_column(Date)
    tipo_documento: Mapped[str | None] = mapped_column(String(5))
    numero_documento: Mapped[str | None] = mapped_column(TextoCifrado)
    beneficiario_eps: Mapped[bool] = mapped_column(Boolean, default=False)
    beneficiario_ccf: Mapped[bool] = mapped_column(Boolean, default=False)
    # Solo para la regla de edad de los beneficiarios; el detalle de la discapacidad no se registra aquí.
    discapacidad: Mapped[bool] = mapped_column(Boolean, default=False)


class FormacionAcademica(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "formacion_academica"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    nivel: Mapped[NivelAcademico] = mapped_column(_enum(NivelAcademico))
    titulo: Mapped[str] = mapped_column(String(200))
    institucion: Mapped[str] = mapped_column(String(200))
    fecha_grado: Mapped[date | None] = mapped_column(Date)
    en_curso: Mapped[bool] = mapped_column(Boolean, default=False)
    tarjeta_profesional: Mapped[str | None] = mapped_column(String(50))
    archivo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documento.archivo.id"))


class ExperienciaLaboral(AuditMixin, SoftDeleteMixin, Base):
    __tablename__ = "experiencia_laboral"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    empresa: Mapped[str] = mapped_column(String(200))
    cargo: Mapped[str] = mapped_column(String(150))
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)
    funciones: Mapped[str | None] = mapped_column(Text)
    archivo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documento.archivo.id"))


class Antecedente(AuditMixin, SoftDeleteMixin, Base):
    """Consulta de antecedentes o referencias. La observación se cifra: puede contener información
    disciplinaria o penal que solo debe ver quien gestiona el expediente."""

    __tablename__ = "antecedente"
    __table_args__ = _ESQUEMA

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    tipo: Mapped[TipoAntecedente] = mapped_column(_enum(TipoAntecedente))
    fecha_consulta: Mapped[date] = mapped_column(Date)
    resultado: Mapped[ResultadoAntecedente] = mapped_column(_enum(ResultadoAntecedente))
    observacion: Mapped[str | None] = mapped_column(TextoCifrado)
    archivo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documento.archivo.id"))


class CertificadoLaboral(AuditMixin, Base):
    """Certificado laboral expedido (CST art. 57 num. 7). Guarda una copia de lo certificado para que la
    verificación pública por código confirme el contenido exacto aunque el contrato cambie después."""

    __tablename__ = "certificado_laboral"
    __table_args__ = (UniqueConstraint("codigo"), _ESQUEMA)

    colaborador_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("personal.colaborador.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(16))
    emitido_el: Mapped[date] = mapped_column(Date)
    dirigido_a: Mapped[str] = mapped_column(String(150))
    incluye_salario: Mapped[bool] = mapped_column(Boolean, default=False)
    contenido: Mapped[dict] = mapped_column(JSONVariante)
