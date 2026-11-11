"""Bienestar (plan, actividades, beneficios) y comités (elecciones, miembros, reuniones, convivencia)

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-11

Generada con `python -m scripts.generar_ops bienestar comites` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "bienestar.asistencia_bienestar",
    "bienestar.actividad_bienestar",
    "bienestar.beneficio_otorgado",
    "bienestar.beneficio",
    "bienestar.plan_bienestar",
    "comites.votante",
    "comites.candidato",
    "comites.eleccion",
    "comites.compromiso_comite",
    "comites.reunion_comite",
    "comites.caso_convivencia",
    "comites.miembro_comite",
    "comites.comite",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS bienestar")
    op.execute("CREATE SCHEMA IF NOT EXISTS comites")
    op.create_table(
        "beneficio",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "salario_emocional",
                "reconocimiento",
                "dia_libre",
                "auxilio_extralegal",
                "auxilio_conectividad",
                name="tipobeneficio",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("constituye_salario", sa.Boolean(), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=True),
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
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_beneficio_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_beneficio")),
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_beneficio_empresa_id"),
        "beneficio",
        ["empresa_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_table(
        "plan_bienestar",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("anio", sa.Integer(), nullable=False),
        sa.Column("presupuesto_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("objetivo", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_plan_bienestar_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan_bienestar")),
        sa.UniqueConstraint("empresa_id", "anio", name=op.f("uq_plan_bienestar_empresa_id_anio")),
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_plan_bienestar_empresa_id"),
        "plan_bienestar",
        ["empresa_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_table(
        "comite",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "copasst",
                "vigia_sst",
                "convivencia",
                "brigada",
                "otro",
                name="tipocomite",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("periodo_desde", sa.Date(), nullable=False),
        sa.Column("periodo_hasta", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_comite_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_comite")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_comite_empresa_id"), "comite", ["empresa_id"], unique=False, schema="comites"
    )
    op.create_table(
        "beneficio_otorgado",
        sa.Column("beneficio_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("motivo", sa.String(length=300), nullable=False),
        sa.Column("genera_novedad_prenomina", sa.Boolean(), nullable=False),
        sa.Column("anulado", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["beneficio_id"],
            ["bienestar.beneficio.id"],
            name=op.f("fk_beneficio_otorgado_beneficio_id_beneficio"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_beneficio_otorgado_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_beneficio_otorgado")),
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_beneficio_otorgado_beneficio_id"),
        "beneficio_otorgado",
        ["beneficio_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_beneficio_otorgado_colaborador_id"),
        "beneficio_otorgado",
        ["colaborador_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_table(
        "caso_convivencia",
        sa.Column("comite_id", sa.Uuid(), nullable=False),
        sa.Column("radicado", sa.String(length=20), nullable=False),
        sa.Column("fecha_recepcion", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "recibido",
                "en_tramite",
                "conciliado",
                "cerrado_sin_acuerdo",
                "remitido",
                name="estadocaso",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("descripcion", sa.LargeBinary(), nullable=False),
        sa.Column("partes", sa.LargeBinary(), nullable=False),
        sa.Column("actuaciones", sa.LargeBinary(), nullable=True),
        sa.Column("fecha_cierre", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comite_id"], ["comites.comite.id"], name=op.f("fk_caso_convivencia_comite_id_comite")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_caso_convivencia")),
        sa.UniqueConstraint("comite_id", "radicado", name=op.f("uq_caso_convivencia_comite_id_radicado")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_caso_convivencia_comite_id"),
        "caso_convivencia",
        ["comite_id"],
        unique=False,
        schema="comites",
    )
    op.create_table(
        "eleccion",
        sa.Column("comite_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_convocatoria", sa.Date(), nullable=False),
        sa.Column("votacion_desde", sa.Date(), nullable=False),
        sa.Column("votacion_hasta", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "inscripcion", "votacion", "escrutada", name="estadoeleccion", native_enum=False, length=25
            ),
            nullable=False,
        ),
        sa.Column("votos_en_blanco", sa.Integer(), nullable=False),
        sa.Column(
            "resultado",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comite_id"], ["comites.comite.id"], name=op.f("fk_eleccion_comite_id_comite")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eleccion")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_eleccion_comite_id"), "eleccion", ["comite_id"], unique=False, schema="comites"
    )
    op.create_table(
        "miembro_comite",
        sa.Column("comite_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "representacion",
            sa.Enum("empleador", "trabajadores", name="representacion", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column(
            "calidad",
            sa.Enum("principal", "suplente", name="calidad", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("cargo_comite", sa.String(length=30), nullable=True),
        sa.Column("desde", sa.Date(), nullable=False),
        sa.Column("hasta", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_miembro_comite_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["comite_id"], ["comites.comite.id"], name=op.f("fk_miembro_comite_comite_id_comite")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_miembro_comite")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_miembro_comite_colaborador_id"),
        "miembro_comite",
        ["colaborador_id"],
        unique=False,
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_miembro_comite_comite_id"),
        "miembro_comite",
        ["comite_id"],
        unique=False,
        schema="comites",
    )
    op.create_table(
        "reunion_comite",
        sa.Column("comite_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("extraordinaria", sa.Boolean(), nullable=False),
        sa.Column(
            "asistentes",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("quorum", sa.Boolean(), nullable=False),
        sa.Column("acta", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comite_id"], ["comites.comite.id"], name=op.f("fk_reunion_comite_comite_id_comite")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reunion_comite")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_reunion_comite_comite_id"),
        "reunion_comite",
        ["comite_id"],
        unique=False,
        schema="comites",
    )
    op.create_table(
        "actividad_bienestar",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "recreativa",
                "cultural",
                "salud",
                "integracion_familiar",
                "deportiva",
                "reconocimiento",
                name="tipoactividad",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column("aliado", sa.String(length=150), nullable=True),
        sa.Column("fecha_programada", sa.Date(), nullable=False),
        sa.Column("presupuesto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_real", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("incluye_familia", sa.Boolean(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "programada", "realizada", "cancelada", name="estadoactividad", native_enum=False, length=25
            ),
            nullable=False,
        ),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("aplicacion_encuesta_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["aplicacion_encuesta_id"],
            ["encuesta.aplicacion.id"],
            name=op.f("fk_actividad_bienestar_aplicacion_encuesta_id_aplicacion"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["bienestar.plan_bienestar.id"],
            name=op.f("fk_actividad_bienestar_plan_id_plan_bienestar"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actividad_bienestar")),
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_actividad_bienestar_plan_id"),
        "actividad_bienestar",
        ["plan_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_table(
        "candidato",
        sa.Column("eleccion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("votos", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_candidato_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["eleccion_id"], ["comites.eleccion.id"], name=op.f("fk_candidato_eleccion_id_eleccion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidato")),
        sa.UniqueConstraint(
            "eleccion_id", "colaborador_id", name=op.f("uq_candidato_eleccion_id_colaborador_id")
        ),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_candidato_eleccion_id"), "candidato", ["eleccion_id"], unique=False, schema="comites"
    )
    op.create_table(
        "compromiso_comite",
        sa.Column("reunion_id", sa.Uuid(), nullable=False),
        sa.Column("descripcion", sa.String(length=500), nullable=False),
        sa.Column("responsable_id", sa.Uuid(), nullable=True),
        sa.Column("fecha_compromiso", sa.Date(), nullable=False),
        sa.Column("cumplido_el", sa.Date(), nullable=True),
        sa.Column("evidencia", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["responsable_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_compromiso_comite_responsable_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["reunion_id"],
            ["comites.reunion_comite.id"],
            name=op.f("fk_compromiso_comite_reunion_id_reunion_comite"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compromiso_comite")),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_compromiso_comite_reunion_id"),
        "compromiso_comite",
        ["reunion_id"],
        unique=False,
        schema="comites",
    )
    op.create_table(
        "votante",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("eleccion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_votante_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["eleccion_id"], ["comites.eleccion.id"], name=op.f("fk_votante_eleccion_id_eleccion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_votante")),
        sa.UniqueConstraint(
            "eleccion_id", "colaborador_id", name=op.f("uq_votante_eleccion_id_colaborador_id")
        ),
        schema="comites",
    )
    op.create_index(
        op.f("ix_comites_votante_eleccion_id"), "votante", ["eleccion_id"], unique=False, schema="comites"
    )
    op.create_table(
        "asistencia_bienestar",
        sa.Column("actividad_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("acompanantes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actividad_id"],
            ["bienestar.actividad_bienestar.id"],
            name=op.f("fk_asistencia_bienestar_actividad_id_actividad_bienestar"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_asistencia_bienestar_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_asistencia_bienestar")),
        sa.UniqueConstraint(
            "actividad_id", "colaborador_id", name=op.f("uq_asistencia_bienestar_actividad_id_colaborador_id")
        ),
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_asistencia_bienestar_actividad_id"),
        "asistencia_bienestar",
        ["actividad_id"],
        unique=False,
        schema="bienestar",
    )
    op.create_index(
        op.f("ix_bienestar_asistencia_bienestar_colaborador_id"),
        "asistencia_bienestar",
        ["colaborador_id"],
        unique=False,
        schema="bienestar",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS comites")
    op.execute("DROP SCHEMA IF EXISTS bienestar")
