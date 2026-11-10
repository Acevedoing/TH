"""Sprint 2: esquema tiempos (novedades, incapacidades, horas, pre-nómina) y sábado laboral en contratos

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-10

Generada con `python -m scripts.generar_ops tiempos` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "tiempos.prenomina_item",
    "tiempos.prenomina_corte",
    "tiempos.registro_horas",
    "tiempos.incapacidad",
    "tiempos.solicitud_novedad",
    "tiempos.tipo_novedad",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS tiempos")
    op.add_column(
        "contrato",
        sa.Column("sabado_laboral", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="contratos",
    )
    op.create_table(
        "tipo_novedad",
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column(
            "categoria",
            sa.Enum(
                "vacaciones",
                "licencia_remunerada",
                "licencia_no_remunerada",
                "permiso",
                "suspension",
                "ausencia",
                name="categorianovedad",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("remunerada", sa.Boolean(), nullable=False),
        sa.Column(
            "unidad",
            sa.Enum("dias_habiles", "dias_calendario", "horas", name="unidad", native_enum=False, length=30),
            nullable=False,
        ),
        sa.Column("parametro_dias_max", sa.String(length=60), nullable=True),
        sa.Column("requiere_soporte", sa.Boolean(), nullable=False),
        sa.Column("norma", sa.String(length=200), nullable=False),
        sa.Column("codigo_exportacion", sa.String(length=20), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tipo_novedad")),
        sa.UniqueConstraint("codigo", name=op.f("uq_tipo_novedad_codigo")),
        schema="tiempos",
    )
    op.create_table(
        "prenomina_corte",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("periodo_desde", sa.Date(), nullable=False),
        sa.Column("periodo_hasta", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("abierto", "cerrado", name="estadocorte", native_enum=False, length=30),
            nullable=False,
        ),
        sa.Column("cerrado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cerrado_por", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_prenomina_corte_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prenomina_corte")),
        sa.UniqueConstraint(
            "empresa_id",
            "periodo_desde",
            "periodo_hasta",
            name=op.f("uq_prenomina_corte_empresa_id_periodo_desde_periodo_hasta"),
        ),
        schema="tiempos",
    )
    op.create_table(
        "incapacidad",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "origen", sa.Enum("comun", "laboral", name="origen", native_enum=False, length=30), nullable=False
        ),
        sa.Column("tipo", sa.String(length=30), nullable=False),
        sa.Column("prorroga_de_id", sa.Uuid(), nullable=True),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("dias", sa.Integer(), nullable=False),
        sa.Column("dias_previos", sa.Integer(), nullable=False),
        sa.Column("diagnostico_cie10", sa.LargeBinary(), nullable=True),
        sa.Column("entidad_id", sa.Uuid(), nullable=True),
        sa.Column("numero_radicado", sa.String(length=40), nullable=True),
        sa.Column(
            "estado_cobro",
            sa.Enum(
                "pendiente",
                "radicada",
                "pagada",
                "rechazada",
                "no_aplica",
                name="estadocobro",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("valor_reconocido", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("anulada", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_incapacidad_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["entidad_id"], ["personal.entidad_ss.id"], name=op.f("fk_incapacidad_entidad_id_entidad_ss")
        ),
        sa.ForeignKeyConstraint(
            ["prorroga_de_id"],
            ["tiempos.incapacidad.id"],
            name=op.f("fk_incapacidad_prorroga_de_id_incapacidad"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_incapacidad")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_incapacidad_colaborador_id"),
        "incapacidad",
        ["colaborador_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_table(
        "prenomina_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("corte_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("concepto", sa.String(length=20), nullable=False),
        sa.Column("cantidad", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unidad", sa.String(length=20), nullable=False),
        sa.Column("detalle", sa.String(length=200), nullable=False),
        sa.Column("origen_tipo", sa.String(length=30), nullable=False),
        sa.Column("origen_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["corte_id"],
            ["tiempos.prenomina_corte.id"],
            name=op.f("fk_prenomina_item_corte_id_prenomina_corte"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prenomina_item")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_prenomina_item_corte_id"),
        "prenomina_item",
        ["corte_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_table(
        "registro_horas",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("hora_inicio", sa.Time(), nullable=False),
        sa.Column("hora_fin", sa.Time(), nullable=False),
        sa.Column("es_extra", sa.Boolean(), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=True),
        sa.Column(
            "calculo",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("anulado", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_registro_horas_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_registro_horas")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_registro_horas_colaborador_id"),
        "registro_horas",
        ["colaborador_id"],
        unique=False,
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_registro_horas_fecha"), "registro_horas", ["fecha"], unique=False, schema="tiempos"
    )
    op.create_table(
        "solicitud_novedad",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("tipo_novedad_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("horas", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("cantidad", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("fecha_reintegro", sa.Date(), nullable=True),
        sa.Column("motivo", sa.Text(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "pendiente",
                "aprobada",
                "rechazada",
                "anulada",
                name="estadosolicitud",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("solicitada_por", sa.Uuid(), nullable=False),
        sa.Column("decidida_por", sa.Uuid(), nullable=True),
        sa.Column("decidida_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("comentario_decision", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_solicitud_novedad_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["tipo_novedad_id"],
            ["tiempos.tipo_novedad.id"],
            name=op.f("fk_solicitud_novedad_tipo_novedad_id_tipo_novedad"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_solicitud_novedad")),
        schema="tiempos",
    )
    op.create_index(
        op.f("ix_tiempos_solicitud_novedad_colaborador_id"),
        "solicitud_novedad",
        ["colaborador_id"],
        unique=False,
        schema="tiempos",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS tiempos")
    op.drop_column("contrato", "sabado_laboral", schema="contratos")
