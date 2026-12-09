"""Etapa 2D: asistencia (puntos de marcación, marcaciones y jornadas aprobadas)

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-09

Generada con `python -m scripts.generar_ops tiempos.punto_marcacion tiempos.marcacion tiempos.jornada_aprobada`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = ("tiempos.jornada_aprobada", "tiempos.marcacion", "tiempos.punto_marcacion")


def upgrade() -> None:
    op.create_table(
        "jornada_aprobada",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("horas_trabajadas", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("horas_extra", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("extra_autorizada", sa.Boolean(), nullable=False),
        sa.Column(
            "registros",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("aprobada_por", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_jornada_aprobada_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jornada_aprobada")),
        sa.UniqueConstraint("colaborador_id", "fecha", name=op.f("uq_jornada_aprobada_colaborador_id_fecha")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_jornada_aprobada_colaborador_id"),
        "jornada_aprobada",
        ["colaborador_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_table(
        "punto_marcacion",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=True),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("latitud", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitud", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("radio_m", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_punto_marcacion_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["sede_id"], ["organizacion.sede.id"], name=op.f("fk_punto_marcacion_sede_id_sede")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_punto_marcacion")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_punto_marcacion_empresa_id"),
        "punto_marcacion",
        ["empresa_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_table(
        "marcacion",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("tipo", sa.String(length=8), nullable=False),
        sa.Column("instante", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metodo", sa.String(length=8), nullable=False),
        sa.Column("punto_id", sa.Uuid(), nullable=True),
        sa.Column("distancia_m", sa.Integer(), nullable=True),
        sa.Column("registrada_por", sa.Uuid(), nullable=True),
        sa.Column("motivo", sa.Text(), nullable=True),
        sa.Column("anulada", sa.Boolean(), nullable=False),
        sa.Column("motivo_anulacion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_marcacion_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["punto_id"], ["tiempos.punto_marcacion.id"], name=op.f("fk_marcacion_punto_id_punto_marcacion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_marcacion")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_marcacion_colaborador_id"),
        "marcacion",
        ["colaborador_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_marcacion_instante"), "marcacion", ["instante"], unique=False, schema="tiempos"
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
