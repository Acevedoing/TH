"""Desempeño: ciclos, competencias por cargo, objetivos, evaluaciones 90/180/360 y brechas

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops desempeno` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "desempeno.evaluacion_calificacion",
    "desempeno.objetivo",
    "desempeno.evaluacion_evaluador",
    "desempeno.brecha",
    "desempeno.evaluacion",
    "desempeno.competencia_cargo",
    "desempeno.competencia",
    "desempeno.ciclo",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS desempeno")
    op.create_table(
        "ciclo",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("periodo_prueba", "anual", "semestral", name="tipociclo", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column(
            "metodologia",
            sa.Enum("90", "180", "360", name="metodologia", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=False),
        sa.Column("escala_max", sa.Integer(), nullable=False),
        sa.Column(
            "pesos",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.Enum("borrador", "abierto", "cerrado", name="estadociclo", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_ciclo_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ciclo")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_ciclo_empresa_id"), "ciclo", ["empresa_id"], unique=False, schema="desempeno"
    )
    op.create_table(
        "competencia",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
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
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_competencia_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_competencia")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_competencia_empresa_id"),
        "competencia",
        ["empresa_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "competencia_cargo",
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("competencia_id", sa.Uuid(), nullable=False),
        sa.Column("nivel_esperado", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_competencia_cargo_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["competencia_id"],
            ["desempeno.competencia.id"],
            name=op.f("fk_competencia_cargo_competencia_id_competencia"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_competencia_cargo")),
        sa.UniqueConstraint(
            "cargo_id", "competencia_id", name=op.f("uq_competencia_cargo_cargo_id_competencia_id")
        ),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_competencia_cargo_cargo_id"),
        "competencia_cargo",
        ["cargo_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "evaluacion",
        sa.Column("ciclo_id", sa.Uuid(), nullable=False),
        sa.Column("evaluado_id", sa.Uuid(), nullable=False),
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("jefe_id", sa.Uuid(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "en_curso", "completada", "calibrada", name="estadoevaluacion", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column("puntaje_competencias", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("puntaje_objetivos", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("puntaje_final", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("puntaje_calculado", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("comentario_calibracion", sa.Text(), nullable=True),
        sa.Column(
            "decision",
            sa.Enum("continuar", "no_continuar", name="decision", native_enum=False, length=20),
            nullable=True,
        ),
        sa.Column("retroalimentacion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_evaluacion_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["ciclo_id"], ["desempeno.ciclo.id"], name=op.f("fk_evaluacion_ciclo_id_ciclo")
        ),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.contrato.id"], name=op.f("fk_evaluacion_contrato_id_contrato")
        ),
        sa.ForeignKeyConstraint(
            ["evaluado_id"], ["personal.colaborador.id"], name=op.f("fk_evaluacion_evaluado_id_colaborador")
        ),
        sa.ForeignKeyConstraint(
            ["jefe_id"], ["personal.colaborador.id"], name=op.f("fk_evaluacion_jefe_id_colaborador")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluacion")),
        sa.UniqueConstraint("ciclo_id", "evaluado_id", name=op.f("uq_evaluacion_ciclo_id_evaluado_id")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_evaluacion_ciclo_id"), "evaluacion", ["ciclo_id"], unique=False, schema="desempeno"
    )
    op.create_index(
        op.f("ix_desempeno_evaluacion_evaluado_id"),
        "evaluacion",
        ["evaluado_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "brecha",
        sa.Column("evaluacion_id", sa.Uuid(), nullable=False),
        sa.Column("competencia_id", sa.Uuid(), nullable=False),
        sa.Column("nivel_esperado", sa.Integer(), nullable=False),
        sa.Column("nivel_obtenido", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("curso_sugerido_id", sa.Uuid(), nullable=True),
        sa.Column("plan_accion", sa.Text(), nullable=True),
        sa.Column("convocatoria_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["competencia_id"],
            ["desempeno.competencia.id"],
            name=op.f("fk_brecha_competencia_id_competencia"),
        ),
        sa.ForeignKeyConstraint(
            ["convocatoria_id"],
            ["formacion.convocatoria.id"],
            name=op.f("fk_brecha_convocatoria_id_convocatoria"),
        ),
        sa.ForeignKeyConstraint(
            ["curso_sugerido_id"], ["formacion.curso.id"], name=op.f("fk_brecha_curso_sugerido_id_curso")
        ),
        sa.ForeignKeyConstraint(
            ["evaluacion_id"], ["desempeno.evaluacion.id"], name=op.f("fk_brecha_evaluacion_id_evaluacion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brecha")),
        sa.UniqueConstraint(
            "evaluacion_id", "competencia_id", name=op.f("uq_brecha_evaluacion_id_competencia_id")
        ),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_brecha_evaluacion_id"),
        "brecha",
        ["evaluacion_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "evaluacion_evaluador",
        sa.Column("evaluacion_id", sa.Uuid(), nullable=False),
        sa.Column("evaluador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "relacion",
            sa.Enum("auto", "jefe", "par", "colaborador", name="relacion", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("completada", sa.Boolean(), nullable=False),
        sa.Column("completada_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["evaluacion_id"],
            ["desempeno.evaluacion.id"],
            name=op.f("fk_evaluacion_evaluador_evaluacion_id_evaluacion"),
        ),
        sa.ForeignKeyConstraint(
            ["evaluador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_evaluacion_evaluador_evaluador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluacion_evaluador")),
        sa.UniqueConstraint(
            "evaluacion_id", "evaluador_id", name=op.f("uq_evaluacion_evaluador_evaluacion_id_evaluador_id")
        ),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_evaluacion_evaluador_evaluacion_id"),
        "evaluacion_evaluador",
        ["evaluacion_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_evaluacion_evaluador_evaluador_id"),
        "evaluacion_evaluador",
        ["evaluador_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "objetivo",
        sa.Column("evaluacion_id", sa.Uuid(), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("descripcion", sa.String(length=300), nullable=False),
        sa.Column("indicador", sa.String(length=200), nullable=False),
        sa.Column("meta", sa.String(length=120), nullable=False),
        sa.Column("peso", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("resultado", sa.String(length=200), nullable=True),
        sa.Column("cumplimiento_pct", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["evaluacion_id"], ["desempeno.evaluacion.id"], name=op.f("fk_objetivo_evaluacion_id_evaluacion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_objetivo")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_objetivo_evaluacion_id"),
        "objetivo",
        ["evaluacion_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "evaluacion_calificacion",
        sa.Column("evaluador_fila_id", sa.Uuid(), nullable=False),
        sa.Column("competencia_id", sa.Uuid(), nullable=False),
        sa.Column("puntaje", sa.Integer(), nullable=False),
        sa.Column("comentario", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["competencia_id"],
            ["desempeno.competencia.id"],
            name=op.f("fk_evaluacion_calificacion_competencia_id_competencia"),
        ),
        sa.ForeignKeyConstraint(
            ["evaluador_fila_id"],
            ["desempeno.evaluacion_evaluador.id"],
            name=op.f("fk_evaluacion_calificacion_evaluador_fila_id_evaluacion_evaluador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluacion_calificacion")),
        sa.UniqueConstraint(
            "evaluador_fila_id",
            "competencia_id",
            name=op.f("uq_evaluacion_calificacion_evaluador_fila_id_competencia_id"),
        ),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_evaluacion_calificacion_evaluador_fila_id"),
        "evaluacion_calificacion",
        ["evaluador_fila_id"],
        unique=False,
        schema="desempeno",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS desempeno")
