"""Plantillas de Word y documentos generados (contratos y otrosíes)

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "plantilla_documento",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column(
            "clase",
            sa.Enum("contrato", "otrosi", name="claseplantilla", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("tipo_contrato", sa.String(length=20), nullable=True),
        sa.Column("numero_version", sa.Integer(), nullable=False),
        sa.Column("nombre_original", sa.String(length=255), nullable=False),
        sa.Column("clave_almacenamiento", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "campos",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "valores_defecto",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"],
            ["organizacion.empresa.id"],
            name=op.f("fk_plantilla_documento_empresa_id_empresa"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plantilla_documento")),
        sa.UniqueConstraint(
            "empresa_id",
            "clase",
            "nombre",
            "numero_version",
            name=op.f("uq_plantilla_documento_empresa_id_clase_nombre_numero_version"),
        ),
        schema="documento",
    )
    op.create_table(
        "documento_generado",
        sa.Column("plantilla_id", sa.Uuid(), nullable=False),
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("otrosi_id", sa.Uuid(), nullable=True),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column("clave_almacenamiento", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("valores", sa.LargeBinary(), nullable=False),
        sa.Column("generado_el", sa.Date(), nullable=False),
        sa.Column("archivo_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_documento_generado_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_documento_generado_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["contrato_id"],
            ["contratos.contrato.id"],
            name=op.f("fk_documento_generado_contrato_id_contrato"),
        ),
        sa.ForeignKeyConstraint(
            ["otrosi_id"], ["contratos.otrosi.id"], name=op.f("fk_documento_generado_otrosi_id_otrosi")
        ),
        sa.ForeignKeyConstraint(
            ["plantilla_id"],
            ["documento.plantilla_documento.id"],
            name=op.f("fk_documento_generado_plantilla_id_plantilla_documento"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documento_generado")),
        schema="documento",
    )
    op.create_index(
        op.f("ix_documento_documento_generado_contrato_id"),
        "documento_generado",
        ["contrato_id"],
        unique=False,
        schema="documento",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_documento_documento_generado_contrato_id"),
        table_name="documento_generado",
        schema="documento",
    )
    op.drop_table("documento_generado", schema="documento")
    op.drop_table("plantilla_documento", schema="documento")
