"""Etapa 2C: cultura (valores, reconocimientos, comunicados), planes de acción de encuestas,
1:1 y retroalimentación continua

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-21

Generada con `python -m scripts.generar_ops cultura encuesta.plan_accion encuesta.accion_plan
desempeno.reunion_uno_a_uno desempeno.acuerdo_uno_a_uno desempeno.solicitud_feedback desempeno.feedback`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "desempeno.feedback",
    "desempeno.solicitud_feedback",
    "desempeno.acuerdo_uno_a_uno",
    "desempeno.reunion_uno_a_uno",
    "encuesta.accion_plan",
    "encuesta.plan_accion",
    "cultura.lectura_comunicado",
    "cultura.comunicado",
    "cultura.aplauso",
    "cultura.reconocimiento",
    "cultura.valor_empresa",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS cultura")
    op.create_table(
        "valor_empresa",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_valor_empresa_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valor_empresa")),
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_valor_empresa_empresa_id"),
        "valor_empresa",
        ["empresa_id"],
        unique=False,
        schema="cultura",
    )
    op.create_table(
        "comunicado",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("titulo", sa.String(length=200), nullable=False),
        sa.Column("cuerpo", sa.Text(), nullable=False),
        sa.Column("categoria", sa.String(length=20), nullable=False),
        sa.Column("area_id", sa.Uuid(), nullable=True),
        sa.Column("sede_id", sa.Uuid(), nullable=True),
        sa.Column("requiere_confirmacion", sa.Boolean(), nullable=False),
        sa.Column("publicado_el", sa.Date(), nullable=False),
        sa.Column("vence_el", sa.Date(), nullable=True),
        sa.Column("fijado", sa.Boolean(), nullable=False),
        sa.Column("autor_usuario_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["area_id"], ["organizacion.area.id"], name=op.f("fk_comunicado_area_id_area")
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_comunicado_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["sede_id"], ["organizacion.sede.id"], name=op.f("fk_comunicado_sede_id_sede")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_comunicado")),
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_comunicado_empresa_id"), "comunicado", ["empresa_id"], unique=False, schema="cultura"
    )
    op.create_table(
        "reconocimiento",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("de_id", sa.Uuid(), nullable=False),
        sa.Column("para_id", sa.Uuid(), nullable=False),
        sa.Column("valor_id", sa.Uuid(), nullable=True),
        sa.Column("mensaje", sa.Text(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("oculto", sa.Boolean(), nullable=False),
        sa.Column("motivo_oculto", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["de_id"], ["personal.colaborador.id"], name=op.f("fk_reconocimiento_de_id_colaborador")
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_reconocimiento_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["para_id"], ["personal.colaborador.id"], name=op.f("fk_reconocimiento_para_id_colaborador")
        ),
        sa.ForeignKeyConstraint(
            ["valor_id"], ["cultura.valor_empresa.id"], name=op.f("fk_reconocimiento_valor_id_valor_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconocimiento")),
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_reconocimiento_de_id"), "reconocimiento", ["de_id"], unique=False, schema="cultura"
    )
    op.create_index(
        op.f("ix_cultura_reconocimiento_empresa_id"),
        "reconocimiento",
        ["empresa_id"],
        unique=False,
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_reconocimiento_fecha"), "reconocimiento", ["fecha"], unique=False, schema="cultura"
    )
    op.create_index(
        op.f("ix_cultura_reconocimiento_para_id"),
        "reconocimiento",
        ["para_id"],
        unique=False,
        schema="cultura",
    )
    op.create_table(
        "reunion_uno_a_uno",
        sa.Column("jefe_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("temas", sa.Text(), nullable=True),
        sa.Column("notas_compartidas", sa.Text(), nullable=True),
        sa.Column("notas_privadas", sa.LargeBinary(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_reunion_uno_a_uno_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["jefe_id"], ["personal.colaborador.id"], name=op.f("fk_reunion_uno_a_uno_jefe_id_colaborador")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reunion_uno_a_uno")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_reunion_uno_a_uno_colaborador_id"),
        "reunion_uno_a_uno",
        ["colaborador_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_reunion_uno_a_uno_jefe_id"),
        "reunion_uno_a_uno",
        ["jefe_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "solicitud_feedback",
        sa.Column("solicitante_id", sa.Uuid(), nullable=False),
        sa.Column("evaluador_id", sa.Uuid(), nullable=False),
        sa.Column("pregunta", sa.Text(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["evaluador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_solicitud_feedback_evaluador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["solicitante_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_solicitud_feedback_solicitante_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_solicitud_feedback")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_solicitud_feedback_evaluador_id"),
        "solicitud_feedback",
        ["evaluador_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_solicitud_feedback_solicitante_id"),
        "solicitud_feedback",
        ["solicitante_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "aplauso",
        sa.Column("reconocimiento_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_aplauso_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["reconocimiento_id"],
            ["cultura.reconocimiento.id"],
            name=op.f("fk_aplauso_reconocimiento_id_reconocimiento"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aplauso")),
        sa.UniqueConstraint(
            "reconocimiento_id", "colaborador_id", name=op.f("uq_aplauso_reconocimiento_id_colaborador_id")
        ),
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_aplauso_reconocimiento_id"),
        "aplauso",
        ["reconocimiento_id"],
        unique=False,
        schema="cultura",
    )
    op.create_table(
        "lectura_comunicado",
        sa.Column("comunicado_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("leido_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_lectura_comunicado_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["comunicado_id"],
            ["cultura.comunicado.id"],
            name=op.f("fk_lectura_comunicado_comunicado_id_comunicado"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lectura_comunicado")),
        sa.UniqueConstraint(
            "comunicado_id", "colaborador_id", name=op.f("uq_lectura_comunicado_comunicado_id_colaborador_id")
        ),
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_lectura_comunicado_colaborador_id"),
        "lectura_comunicado",
        ["colaborador_id"],
        unique=False,
        schema="cultura",
    )
    op.create_index(
        op.f("ix_cultura_lectura_comunicado_comunicado_id"),
        "lectura_comunicado",
        ["comunicado_id"],
        unique=False,
        schema="cultura",
    )
    op.create_table(
        "acuerdo_uno_a_uno",
        sa.Column("reunion_id", sa.Uuid(), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("responsable_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_limite", sa.Date(), nullable=True),
        sa.Column("cumplido_el", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["responsable_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_acuerdo_uno_a_uno_responsable_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["reunion_id"],
            ["desempeno.reunion_uno_a_uno.id"],
            name=op.f("fk_acuerdo_uno_a_uno_reunion_id_reunion_uno_a_uno"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acuerdo_uno_a_uno")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_acuerdo_uno_a_uno_responsable_id"),
        "acuerdo_uno_a_uno",
        ["responsable_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_acuerdo_uno_a_uno_reunion_id"),
        "acuerdo_uno_a_uno",
        ["reunion_id"],
        unique=False,
        schema="desempeno",
    )
    op.create_table(
        "feedback",
        sa.Column("de_id", sa.Uuid(), nullable=False),
        sa.Column("para_id", sa.Uuid(), nullable=False),
        sa.Column("solicitud_id", sa.Uuid(), nullable=True),
        sa.Column("tipo", sa.String(length=10), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=False),
        sa.Column("compartir_con_jefe", sa.Boolean(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["de_id"], ["personal.colaborador.id"], name=op.f("fk_feedback_de_id_colaborador")
        ),
        sa.ForeignKeyConstraint(
            ["para_id"], ["personal.colaborador.id"], name=op.f("fk_feedback_para_id_colaborador")
        ),
        sa.ForeignKeyConstraint(
            ["solicitud_id"],
            ["desempeno.solicitud_feedback.id"],
            name=op.f("fk_feedback_solicitud_id_solicitud_feedback"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback")),
        schema="desempeno",
    )
    op.create_index(
        op.f("ix_desempeno_feedback_de_id"), "feedback", ["de_id"], unique=False, schema="desempeno"
    )
    op.create_index(
        op.f("ix_desempeno_feedback_fecha"), "feedback", ["fecha"], unique=False, schema="desempeno"
    )
    op.create_index(
        op.f("ix_desempeno_feedback_para_id"), "feedback", ["para_id"], unique=False, schema="desempeno"
    )
    op.create_table(
        "plan_accion",
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("dimension", sa.String(length=80), nullable=False),
        sa.Column("segmento", sa.String(length=150), nullable=True),
        sa.Column("favorable_inicial", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("n_respuestas", sa.Integer(), nullable=False),
        sa.Column("objetivo", sa.Text(), nullable=False),
        sa.Column("responsable_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_limite", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("abierto", "cerrado", name="estadoplan", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("cierre", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_id"],
            ["encuesta.aplicacion.id"],
            name=op.f("fk_plan_accion_aplicacion_id_aplicacion"),
        ),
        sa.ForeignKeyConstraint(
            ["responsable_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_plan_accion_responsable_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan_accion")),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_plan_accion_aplicacion_id"),
        "plan_accion",
        ["aplicacion_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_plan_accion_responsable_id"),
        "plan_accion",
        ["responsable_id"],
        unique=False,
        schema="encuesta",
    )
    op.create_table(
        "accion_plan",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("responsable_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_limite", sa.Date(), nullable=False),
        sa.Column("completada_el", sa.Date(), nullable=True),
        sa.Column("evidencia", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["encuesta.plan_accion.id"], name=op.f("fk_accion_plan_plan_id_plan_accion")
        ),
        sa.ForeignKeyConstraint(
            ["responsable_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_accion_plan_responsable_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_accion_plan")),
        schema="encuesta",
    )
    op.create_index(
        op.f("ix_encuesta_accion_plan_plan_id"), "accion_plan", ["plan_id"], unique=False, schema="encuesta"
    )
    op.create_index(
        op.f("ix_encuesta_accion_plan_responsable_id"),
        "accion_plan",
        ["responsable_id"],
        unique=False,
        schema="encuesta",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS cultura")
