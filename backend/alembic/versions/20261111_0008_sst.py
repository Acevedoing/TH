"""SST: exámenes médicos, restricciones, dotación y EPP, batería psicosocial

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops sst` desde los modelos.
Los registros de SST se conservan mínimo 20 años (Decreto 1072/2015, art. 2.2.4.6.13).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "sst.restriccion_medica",
    "sst.resultado_examen",
    "sst.orden_examen",
    "sst.entrega_elemento",
    "sst.elemento_cargo",
    "sst.elemento",
    "sst.actividad_intervencion",
    "sst.psicosocial_resultado",
    "sst.psicosocial_aplicacion",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS sst")
    op.create_table(
        "elemento",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("dotacion", "epp", name="tipoelemento", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("requiere_talla", sa.Boolean(), nullable=False),
        sa.Column("vida_util_dias", sa.Integer(), nullable=True),
        sa.Column("norma_tecnica", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_elemento_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_elemento")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_elemento_empresa_id"), "elemento", ["empresa_id"], unique=False, schema="sst"
    )
    op.create_table(
        "psicosocial_aplicacion",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("anio", sa.Integer(), nullable=False),
        sa.Column("proveedor", sa.String(length=150), nullable=False),
        sa.Column("psicologo", sa.String(length=150), nullable=False),
        sa.Column("licencia_sst", sa.String(length=60), nullable=False),
        sa.Column("fecha_aplicacion", sa.Date(), nullable=False),
        sa.Column("poblacion_objetivo", sa.Integer(), nullable=False),
        sa.Column("evaluados", sa.Integer(), nullable=False),
        sa.Column("cobertura_pct", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column(
            "nivel_riesgo_general",
            sa.Enum(
                "sin_riesgo",
                "bajo",
                "medio",
                "alto",
                "muy_alto",
                name="nivelriesgo",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("proxima_aplicacion", sa.Date(), nullable=False),
        sa.Column("observaciones", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"],
            ["organizacion.empresa.id"],
            name=op.f("fk_psicosocial_aplicacion_empresa_id_empresa"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_psicosocial_aplicacion")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_psicosocial_aplicacion_empresa_id"),
        "psicosocial_aplicacion",
        ["empresa_id"],
        unique=False,
        schema="sst",
    )
    op.create_table(
        "actividad_intervencion",
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("dominio", sa.String(length=120), nullable=True),
        sa.Column("responsable", sa.String(length=150), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "pendiente", "en_curso", "cumplida", name="estadoactividad", native_enum=False, length=25
            ),
            nullable=False,
        ),
        sa.Column("evidencia", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_id"],
            ["sst.psicosocial_aplicacion.id"],
            name=op.f("fk_actividad_intervencion_aplicacion_id_psicosocial_aplicacion"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actividad_intervencion")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_actividad_intervencion_aplicacion_id"),
        "actividad_intervencion",
        ["aplicacion_id"],
        unique=False,
        schema="sst",
    )
    op.create_table(
        "entrega_elemento",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("elemento_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("talla", sa.String(length=20), nullable=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "motivo",
            sa.Enum(
                "dotacion_ley",
                "epp_inicial",
                "reposicion",
                name="motivoentrega",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("dotacion_anio", sa.Integer(), nullable=True),
        sa.Column("dotacion_numero", sa.Integer(), nullable=True),
        sa.Column("proxima_reposicion", sa.Date(), nullable=True),
        sa.Column("recibido_conforme", sa.Boolean(), nullable=False),
        sa.Column("observacion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_entrega_elemento_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["elemento_id"], ["sst.elemento.id"], name=op.f("fk_entrega_elemento_elemento_id_elemento")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entrega_elemento")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_entrega_elemento_colaborador_id"),
        "entrega_elemento",
        ["colaborador_id"],
        unique=False,
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_entrega_elemento_elemento_id"),
        "entrega_elemento",
        ["elemento_id"],
        unique=False,
        schema="sst",
    )
    op.create_table(
        "orden_examen",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "momento",
            sa.Enum(
                "ingreso",
                "periodico",
                "egreso",
                "post_incapacidad",
                "cambio_cargo",
                name="momentoexamen",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column(
            "examenes",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("ips", sa.String(length=150), nullable=True),
        sa.Column("fecha_orden", sa.Date(), nullable=False),
        sa.Column("fecha_programada", sa.Date(), nullable=True),
        sa.Column("fecha_limite", sa.Date(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum("ordenada", "realizada", "anulada", name="estadoorden", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("observacion", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_orden_examen_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_orden_examen_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orden_examen")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_orden_examen_colaborador_id"),
        "orden_examen",
        ["colaborador_id"],
        unique=False,
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_orden_examen_empresa_id"), "orden_examen", ["empresa_id"], unique=False, schema="sst"
    )
    op.create_table(
        "psicosocial_resultado",
        sa.Column("aplicacion_id", sa.Uuid(), nullable=False),
        sa.Column("dominio", sa.String(length=120), nullable=False),
        sa.Column("area_id", sa.Uuid(), nullable=True),
        sa.Column(
            "nivel_riesgo",
            sa.Enum(
                "sin_riesgo",
                "bajo",
                "medio",
                "alto",
                "muy_alto",
                name="nivelriesgo",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_id"],
            ["sst.psicosocial_aplicacion.id"],
            name=op.f("fk_psicosocial_resultado_aplicacion_id_psicosocial_aplicacion"),
        ),
        sa.ForeignKeyConstraint(
            ["area_id"], ["organizacion.area.id"], name=op.f("fk_psicosocial_resultado_area_id_area")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_psicosocial_resultado")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_psicosocial_resultado_aplicacion_id"),
        "psicosocial_resultado",
        ["aplicacion_id"],
        unique=False,
        schema="sst",
    )
    op.create_table(
        "elemento_cargo",
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("elemento_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_elemento_cargo_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["elemento_id"], ["sst.elemento.id"], name=op.f("fk_elemento_cargo_elemento_id_elemento")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_elemento_cargo")),
        sa.UniqueConstraint("cargo_id", "elemento_id", name=op.f("uq_elemento_cargo_cargo_id_elemento_id")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_elemento_cargo_cargo_id"), "elemento_cargo", ["cargo_id"], unique=False, schema="sst"
    )
    op.create_table(
        "resultado_examen",
        sa.Column("orden_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_realizacion", sa.Date(), nullable=False),
        sa.Column(
            "concepto",
            sa.Enum(
                "apto",
                "apto_con_restricciones",
                "aplazado",
                "no_apto",
                name="conceptoaptitud",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("recomendaciones", sa.LargeBinary(), nullable=True),
        sa.Column("proximo_examen", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["orden_id"], ["sst.orden_examen.id"], name=op.f("fk_resultado_examen_orden_id_orden_examen")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resultado_examen")),
        sa.UniqueConstraint("orden_id", name=op.f("uq_resultado_examen_orden_id")),
        schema="sst",
    )
    op.create_table(
        "restriccion_medica",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "origen",
            sa.Enum(
                "examen",
                "incapacidad",
                "calificacion_pcl",
                "otro",
                name="origenrestriccion",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("resultado_id", sa.Uuid(), nullable=True),
        sa.Column("descripcion", sa.LargeBinary(), nullable=False),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=True),
        sa.Column("reubicacion_cargo_id", sa.Uuid(), nullable=True),
        sa.Column("seguimiento", sa.LargeBinary(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_restriccion_medica_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["resultado_id"],
            ["sst.resultado_examen.id"],
            name=op.f("fk_restriccion_medica_resultado_id_resultado_examen"),
        ),
        sa.ForeignKeyConstraint(
            ["reubicacion_cargo_id"],
            ["organizacion.cargo.id"],
            name=op.f("fk_restriccion_medica_reubicacion_cargo_id_cargo"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_restriccion_medica")),
        schema="sst",
    )
    op.create_index(
        op.f("ix_sst_restriccion_medica_colaborador_id"),
        "restriccion_medica",
        ["colaborador_id"],
        unique=False,
        schema="sst",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS sst")
