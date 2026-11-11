"""Notificaciones del worker de alertas y bitácora de ejecuciones

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops notificacion` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("notificacion.notificacion", "notificacion.ejecucion_alertas")


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS notificacion")
    op.create_table(
        "ejecucion_alertas",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("iniciada_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("terminada_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("origen", sa.String(length=20), nullable=False),
        sa.Column("creadas", sa.Integer(), nullable=False),
        sa.Column("correos", sa.Integer(), nullable=False),
        sa.Column(
            "detalle",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ejecucion_alertas")),
        schema="notificacion",
    )
    op.create_table(
        "notificacion",
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("empresa_id", sa.Uuid(), nullable=True),
        sa.Column("tipo", sa.String(length=40), nullable=False),
        sa.Column("clave", sa.String(length=200), nullable=False),
        sa.Column(
            "severidad",
            sa.Enum("info", "aviso", "urgente", name="severidad", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column("titulo", sa.String(length=200), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=False),
        sa.Column("enlace", sa.String(length=300), nullable=True),
        sa.Column("fecha_ref", sa.Date(), nullable=True),
        sa.Column("leida_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("correo_enviado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_notificacion_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"], ["seguridad.usuario.id"], name=op.f("fk_notificacion_usuario_id_usuario")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notificacion")),
        sa.UniqueConstraint("usuario_id", "clave", name=op.f("uq_notificacion_usuario_id_clave")),
        schema="notificacion",
    )
    op.create_index(
        op.f("ix_notificacion_notificacion_usuario_id"),
        "notificacion",
        ["usuario_id"],
        unique=False,
        schema="notificacion",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS notificacion")
