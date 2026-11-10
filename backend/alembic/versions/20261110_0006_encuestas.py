"""Encuestas: esquema identificado (encuesta) y anónimo (encuesta_anon)

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-10

Generada con `python -m scripts.generar_ops encuesta encuesta_anon` desde los modelos.
En producción, el rol de la aplicación que escribe en encuesta_anon no necesita leer `personal`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "encuesta_anon.item_respuesta_anonima",
    "encuesta_anon.respuesta_anonima",
    "encuesta_anon.respuesta_pendiente",
    "encuesta.respuesta_identificada",
    "encuesta.participacion",
    "encuesta.aplicacion",
    "encuesta.encuesta",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS encuesta")
    op.execute("CREATE SCHEMA IF NOT EXISTS encuesta_anon")
    op.create_table(
        "respuesta_anonima",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "segmento",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_respuesta_anonima")),
        schema="encuesta_anon",
    )
    op.create_index(
        op.f("ix_encuesta_anon_respuesta_anonima_aplicacion_id"),
        "respuesta_anonima",
        ["aplicacion_id"],
        unique=False,
        schema="encuesta_anon",
    )
    op.create_table(
        "respuesta_pendiente",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("contenido", sa.LargeBinary(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_respuesta_pendiente")),
        schema="encuesta_anon",
    )
    op.create_index(
        op.f("ix_encuesta_anon_respuesta_pendiente_aplicacion_id"),
        "respuesta_pendiente",
        ["aplicacion_id"],
        unique=False,
        schema="encuesta_anon",
    )
    op.create_table(
        "encuesta",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "clima",
                "pulso",
                "enps",
                "onboarding_30",
                "onboarding_90",
                "retiro",
                "satisfaccion_evento",
                "libre",
                name="tipoencuesta",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("anonima", sa.Boolean(), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column(
            "preguntas",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_encuesta_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_encuesta")),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_encuesta_empresa_id"), "encuesta", ["empresa_id"], unique=False, schema="encuesta"
    )
    op.create_table(
        "item_respuesta_anonima",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("respuesta_id", sa.Uuid(), nullable=False),
        sa.Column("pregunta_id", sa.String(length=20), nullable=False),
        sa.Column("valor_num", sa.Integer(), nullable=True),
        sa.Column(
            "opciones",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column("texto", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["respuesta_id"],
            ["encuesta_anon.respuesta_anonima.id"],
            name=op.f("fk_item_respuesta_anonima_respuesta_id_respuesta_anonima"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_respuesta_anonima")),
        schema="encuesta_anon",
    )
    op.create_index(
        op.f("ix_encuesta_anon_item_respuesta_anonima_respuesta_id"),
        "item_respuesta_anonima",
        ["respuesta_id"],
        unique=False,
        schema="encuesta_anon",
    )
    op.create_table(
        "aplicacion",
        sa.Column("encuesta_id", sa.Uuid(), nullable=False),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("abierta", "cerrada", name="estadoaplicacion", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("anonima", sa.Boolean(), nullable=False),
        sa.Column(
            "preguntas",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("umbral_minimo_reporte", sa.Integer(), nullable=False),
        sa.Column(
            "poblacion",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["encuesta_id"], ["encuesta.encuesta.id"], name=op.f("fk_aplicacion_encuesta_id_encuesta")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aplicacion")),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_aplicacion_encuesta_id"),
        "aplicacion",
        ["encuesta_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_table(
        "participacion",
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("completada", sa.Boolean(), nullable=False),
        sa.Column("completada_fecha", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_id"],
            ["encuesta.aplicacion.id"],
            name=op.f("fk_participacion_aplicacion_id_aplicacion"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_participacion_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_participacion")),
        sa.UniqueConstraint(
            "aplicacion_id", "colaborador_id", name=op.f("uq_participacion_aplicacion_id_colaborador_id")
        ),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_participacion_aplicacion_id"),
        "participacion",
        ["aplicacion_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_participacion_colaborador_id"),
        "participacion",
        ["colaborador_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_table(
        "respuesta_identificada",
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "respuestas",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_id"],
            ["encuesta.aplicacion.id"],
            name=op.f("fk_respuesta_identificada_aplicacion_id_aplicacion"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_respuesta_identificada_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_respuesta_identificada")),
        sa.UniqueConstraint(
            "aplicacion_id",
            "colaborador_id",
            name=op.f("uq_respuesta_identificada_aplicacion_id_colaborador_id"),
        ),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_respuesta_identificada_aplicacion_id"),
        "respuesta_identificada",
        ["aplicacion_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_respuesta_identificada_colaborador_id"),
        "respuesta_identificada",
        ["colaborador_id"],
        unique=False,
        schema="encuesta",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS encuesta_anon")
    op.execute("DROP SCHEMA IF EXISTS encuesta")
