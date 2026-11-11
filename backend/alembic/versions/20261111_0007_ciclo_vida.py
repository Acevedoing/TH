"""Ciclo de vida: onboarding, offboarding, paz y salvo, activos y accesos

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops ciclo_vida` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "ciclo_vida.proceso_tarea",
    "ciclo_vida.paz_salvo",
    "ciclo_vida.proceso",
    "ciclo_vida.plantilla_tarea",
    "ciclo_vida.plantilla_checklist",
    "ciclo_vida.activo_asignado",
    "ciclo_vida.acceso_sistema",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS ciclo_vida")
    op.create_table(
        "acceso_sistema",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("sistema", sa.String(length=100), nullable=False),
        sa.Column("usuario", sa.String(length=120), nullable=True),
        sa.Column("otorgado_el", sa.Date(), nullable=False),
        sa.Column("bloqueado_el", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_acceso_sistema_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acceso_sistema")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_acceso_sistema_colaborador_id"),
        "acceso_sistema",
        ["colaborador_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_table(
        "activo_asignado",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "TI",
                "herramienta",
                "vehiculo",
                "llave",
                "tarjeta",
                "dotacion",
                "otro",
                name="tipoactivo",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("serial", sa.String(length=80), nullable=True),
        sa.Column("entregado_el", sa.Date(), nullable=False),
        sa.Column("devuelto_el", sa.Date(), nullable=True),
        sa.Column("estado_devolucion", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_activo_asignado_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activo_asignado")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_activo_asignado_colaborador_id"),
        "activo_asignado",
        ["colaborador_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_table(
        "plantilla_checklist",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("onboarding", "offboarding", name="tipoproceso", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("cargo_id", sa.Uuid(), nullable=True),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_plantilla_checklist_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"],
            ["organizacion.empresa.id"],
            name=op.f("fk_plantilla_checklist_empresa_id_empresa"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plantilla_checklist")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_plantilla_checklist_empresa_id"),
        "plantilla_checklist",
        ["empresa_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_table(
        "plantilla_tarea",
        sa.Column("plantilla_id", sa.Uuid(), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column(
            "area_responsable",
            sa.Enum(
                "TH",
                "JEFE",
                "TI",
                "HSEQ",
                "ALMACEN",
                "CONTABILIDAD",
                name="arearesponsable",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("dias_desde_evento", sa.Integer(), nullable=False),
        sa.Column("obligatoria", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["plantilla_id"],
            ["ciclo_vida.plantilla_checklist.id"],
            name=op.f("fk_plantilla_tarea_plantilla_id_plantilla_checklist"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plantilla_tarea")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_plantilla_tarea_plantilla_id"),
        "plantilla_tarea",
        ["plantilla_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_table(
        "proceso",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("onboarding", "offboarding", name="tipoproceso", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("fecha_evento", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("abierto", "cerrado", "cancelado", name="estadoproceso", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("cerrado_el", sa.Date(), nullable=True),
        sa.Column("observaciones", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_proceso_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.contrato.id"], name=op.f("fk_proceso_contrato_id_contrato")
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_proceso_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proceso")),
        sa.UniqueConstraint("contrato_id", "tipo", name=op.f("uq_proceso_contrato_id_tipo")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_proceso_colaborador_id"),
        "proceso",
        ["colaborador_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_proceso_empresa_id"), "proceso", ["empresa_id"], unique=False, schema="ciclo_vida"
    )
    op.create_table(
        "paz_salvo",
        sa.Column("proceso_id", sa.Uuid(), nullable=False),
        sa.Column(
            "area",
            sa.Enum(
                "TH",
                "JEFE",
                "TI",
                "HSEQ",
                "ALMACEN",
                "CONTABILIDAD",
                name="arearesponsable",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.Enum(
                "pendiente", "aprobado", "con_pendientes", name="estadopazsalvo", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column(
            "pendientes",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("valor_descuento", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("aprobador_id", sa.Uuid(), nullable=True),
        sa.Column("firmado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aprobador_id"], ["seguridad.usuario.id"], name=op.f("fk_paz_salvo_aprobador_id_usuario")
        ),
        sa.ForeignKeyConstraint(
            ["proceso_id"], ["ciclo_vida.proceso.id"], name=op.f("fk_paz_salvo_proceso_id_proceso")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paz_salvo")),
        sa.UniqueConstraint("proceso_id", "area", name=op.f("uq_paz_salvo_proceso_id_area")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_paz_salvo_proceso_id"),
        "paz_salvo",
        ["proceso_id"],
        unique=False,
        schema="ciclo_vida",
    )
    op.create_table(
        "proceso_tarea",
        sa.Column("proceso_id", sa.Uuid(), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column(
            "area_responsable",
            sa.Enum(
                "TH",
                "JEFE",
                "TI",
                "HSEQ",
                "ALMACEN",
                "CONTABILIDAD",
                name="arearesponsable",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("obligatoria", sa.Boolean(), nullable=False),
        sa.Column("vence_el", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("pendiente", "completada", "no_aplica", name="estadotarea", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("completada_por", sa.Uuid(), nullable=True),
        sa.Column("completada_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observacion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["completada_por"], ["seguridad.usuario.id"], name=op.f("fk_proceso_tarea_completada_por_usuario")
        ),
        sa.ForeignKeyConstraint(
            ["proceso_id"], ["ciclo_vida.proceso.id"], name=op.f("fk_proceso_tarea_proceso_id_proceso")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proceso_tarea")),
        schema="ciclo_vida",
    )
    op.create_index(
        op.f("ix_ciclo_vida_proceso_tarea_proceso_id"),
        "proceso_tarea",
        ["proceso_id"],
        unique=False,
        schema="ciclo_vida",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS ciclo_vida")
