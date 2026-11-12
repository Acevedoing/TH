"""Expediente: contactos de emergencia, familiares y beneficiarios, formación académica, experiencia y antecedentes

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops personal.<tabla> ...` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "personal.antecedente",
    "personal.experiencia_laboral",
    "personal.formacion_academica",
    "personal.familiar",
    "personal.contacto_emergencia",
)


def upgrade() -> None:
    op.create_table(
        "contacto_emergencia",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column(
            "parentesco",
            sa.Enum(
                "conyuge",
                "companero_permanente",
                "hijo",
                "hijastro",
                "padre",
                "madre",
                "hermano",
                "otro",
                name="parentesco",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("telefono", sa.LargeBinary(), nullable=False),
        sa.Column("principal", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_contacto_emergencia_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contacto_emergencia")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_contacto_emergencia_colaborador_id"),
        "contacto_emergencia",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "familiar",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("nombres", sa.String(length=150), nullable=False),
        sa.Column(
            "parentesco",
            sa.Enum(
                "conyuge",
                "companero_permanente",
                "hijo",
                "hijastro",
                "padre",
                "madre",
                "hermano",
                "otro",
                name="parentesco",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("fecha_nacimiento", sa.Date(), nullable=True),
        sa.Column("tipo_documento", sa.String(length=5), nullable=True),
        sa.Column("numero_documento", sa.LargeBinary(), nullable=True),
        sa.Column("beneficiario_eps", sa.Boolean(), nullable=False),
        sa.Column("beneficiario_ccf", sa.Boolean(), nullable=False),
        sa.Column("discapacidad", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_familiar_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_familiar")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_familiar_colaborador_id"),
        "familiar",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "antecedente",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "procuraduria",
                "contraloria",
                "policia",
                "rnmc",
                "referencia_laboral",
                "referencia_personal",
                name="tipoantecedente",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("fecha_consulta", sa.Date(), nullable=False),
        sa.Column(
            "resultado",
            sa.Enum(
                "sin_anotaciones",
                "con_anotaciones",
                "favorable",
                "desfavorable",
                name="resultadoantecedente",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("observacion", sa.LargeBinary(), nullable=True),
        sa.Column("archivo_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_antecedente_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_antecedente_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_antecedente")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_antecedente_colaborador_id"),
        "antecedente",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "experiencia_laboral",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("empresa", sa.String(length=200), nullable=False),
        sa.Column("cargo", sa.String(length=150), nullable=False),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=True),
        sa.Column("funciones", sa.Text(), nullable=True),
        sa.Column("archivo_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_experiencia_laboral_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_experiencia_laboral_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_experiencia_laboral")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_experiencia_laboral_colaborador_id"),
        "experiencia_laboral",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "formacion_academica",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "nivel",
            sa.Enum(
                "bachiller",
                "tecnico",
                "tecnologo",
                "profesional",
                "especializacion",
                "maestria",
                "doctorado",
                "curso",
                name="nivelacademico",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("titulo", sa.String(length=200), nullable=False),
        sa.Column("institucion", sa.String(length=200), nullable=False),
        sa.Column("fecha_grado", sa.Date(), nullable=True),
        sa.Column("en_curso", sa.Boolean(), nullable=False),
        sa.Column("tarjeta_profesional", sa.String(length=50), nullable=True),
        sa.Column("archivo_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_formacion_academica_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_formacion_academica_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_formacion_academica")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_formacion_academica_colaborador_id"),
        "formacion_academica",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
