"""Documentos y firma electrónica: esquema documento

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-10

Generada con `python -m scripts.generar_ops documento` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS documento")
    op.create_table(
        "tipo_documento",
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column(
            "categoria",
            sa.Enum(
                "hoja_vida",
                "identificacion",
                "academico",
                "experiencia",
                "antecedente",
                "contrato",
                "politica",
                "licencia",
                "formacion",
                "sst",
                "incapacidad",
                "otro",
                name="categoriadocumento",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("es_sensible", sa.Boolean(), nullable=False),
        sa.Column("controla_vencimiento", sa.Boolean(), nullable=False),
        sa.Column("titular_puede_cargar", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tipo_documento")),
        sa.UniqueConstraint("codigo", name=op.f("uq_tipo_documento_codigo")),
        schema="documento",
    )
    op.create_table(
        "archivo",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=True),
        sa.Column("tipo_documento_id", sa.Uuid(), nullable=False),
        sa.Column("entidad", sa.String(length=30), nullable=True),
        sa.Column("entidad_id", sa.Uuid(), nullable=True),
        sa.Column("nombre_original", sa.String(length=255), nullable=False),
        sa.Column("mime", sa.String(length=80), nullable=False),
        sa.Column("tamano", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("clave_almacenamiento", sa.String(length=255), nullable=False),
        sa.Column("es_sensible", sa.Boolean(), nullable=False),
        sa.Column("vence_el", sa.Date(), nullable=True),
        sa.Column("descripcion", sa.Text(), nullable=True),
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
            name=op.f("fk_archivo_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_archivo_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["tipo_documento_id"],
            ["documento.tipo_documento.id"],
            name=op.f("fk_archivo_tipo_documento_id_tipo_documento"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_archivo")),
        schema="documento",
    )
    op.create_index(
        op.f("ix_documento_archivo_colaborador_id"),
        "archivo",
        ["colaborador_id"],
        unique=False,
        schema="documento",
    )
    op.create_index(
        op.f("ix_documento_archivo_entidad_id"), "archivo", ["entidad_id"], unique=False, schema="documento"
    )
    op.create_table(
        "solicitud_firma",
        sa.Column("archivo_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("hash_documento", sa.String(length=64), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "pendiente",
                "firmada",
                "rechazada",
                "anulada",
                name="estadofirma",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("solicitada_por", sa.Uuid(), nullable=False),
        sa.Column("vence_el", sa.Date(), nullable=True),
        sa.Column("visto_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("firmado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("firmado_por_usuario", sa.Uuid(), nullable=True),
        sa.Column("nombre_declarado", sa.String(length=200), nullable=True),
        sa.Column("firma_imagen", sa.LargeBinary(), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("motivo_rechazo", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_solicitud_firma_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_solicitud_firma_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_solicitud_firma")),
        schema="documento",
    )
    op.create_index(
        op.f("ix_documento_solicitud_firma_archivo_id"),
        "solicitud_firma",
        ["archivo_id"],
        unique=False,
        schema="documento",
    )
    op.create_index(
        op.f("ix_documento_solicitud_firma_colaborador_id"),
        "solicitud_firma",
        ["colaborador_id"],
        unique=False,
        schema="documento",
    )


def downgrade() -> None:
    for tabla in ("documento.solicitud_firma", "documento.archivo", "documento.tipo_documento"):
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS documento")
