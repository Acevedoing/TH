"""Formación: cursos, matriz por cargo, sesiones, asistencia, evaluaciones y certificados

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-10

Generada con `python -m scripts.generar_ops formacion` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "formacion.certificado",
    "formacion.intento_evaluacion",
    "formacion.asistencia",
    "formacion.convocatoria",
    "formacion.sesion",
    "formacion.requisito_formacion",
    "formacion.curso",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS formacion")
    op.create_table(
        "curso",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column(
            "categoria",
            sa.Enum(
                "induccion",
                "reinduccion",
                "tecnica",
                "blanda",
                "sst",
                "pesv",
                "certificacion_critica",
                name="categoriacurso",
                native_enum=False,
                length=25,
            ),
            nullable=False,
        ),
        sa.Column(
            "modalidad",
            sa.Enum("presencial", "virtual", "mixta", name="modalidad", native_enum=False, length=25),
            nullable=False,
        ),
        sa.Column("horas", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("vigencia_meses", sa.Integer(), nullable=True),
        sa.Column("puntaje_minimo", sa.Integer(), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column(
            "evaluacion",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_curso_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_curso")),
        sa.UniqueConstraint("empresa_id", "codigo", name=op.f("uq_curso_empresa_id_codigo")),
        schema="formacion",
    )
    op.create_table(
        "sesion",
        sa.Column("curso_id", sa.Uuid(), nullable=False),
        sa.Column("inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fin", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lugar", sa.String(length=200), nullable=False),
        sa.Column("facilitador", sa.String(length=150), nullable=False),
        sa.Column("cupo", sa.Integer(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "programada", "realizada", "cancelada", name="estadosesion", native_enum=False, length=25
            ),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["curso_id"], ["formacion.curso.id"], name=op.f("fk_sesion_curso_id_curso")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sesion")),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_sesion_curso_id"), "sesion", ["curso_id"], unique=False, schema="formacion"
    )
    op.create_table(
        "asistencia",
        sa.Column("sesion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("registrada_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metodo", sa.String(length=10), nullable=False),
        sa.Column("firma_imagen", sa.LargeBinary(), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_asistencia_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["sesion_id"], ["formacion.sesion.id"], name=op.f("fk_asistencia_sesion_id_sesion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_asistencia")),
        sa.UniqueConstraint(
            "sesion_id", "colaborador_id", name=op.f("uq_asistencia_sesion_id_colaborador_id")
        ),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_asistencia_colaborador_id"),
        "asistencia",
        ["colaborador_id"],
        unique=False,
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_asistencia_sesion_id"),
        "asistencia",
        ["sesion_id"],
        unique=False,
        schema="formacion",
    )
    op.create_table(
        "certificado",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("curso_id", sa.Uuid(), nullable=False),
        sa.Column("sesion_id", sa.Uuid(), nullable=True),
        sa.Column("archivo_id", sa.Uuid(), nullable=True),
        sa.Column("origen", sa.String(length=10), nullable=False),
        sa.Column("codigo_verificacion", sa.String(length=16), nullable=False),
        sa.Column("emitido_el", sa.Date(), nullable=False),
        sa.Column("vence_el", sa.Date(), nullable=True),
        sa.Column("puntaje", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("emisor_externo", sa.String(length=200), nullable=True),
        sa.Column("revocado", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["archivo_id"], ["documento.archivo.id"], name=op.f("fk_certificado_archivo_id_archivo")
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_certificado_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["curso_id"], ["formacion.curso.id"], name=op.f("fk_certificado_curso_id_curso")
        ),
        sa.ForeignKeyConstraint(
            ["sesion_id"], ["formacion.sesion.id"], name=op.f("fk_certificado_sesion_id_sesion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_certificado")),
        sa.UniqueConstraint("codigo_verificacion", name=op.f("uq_certificado_codigo_verificacion")),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_certificado_colaborador_id"),
        "certificado",
        ["colaborador_id"],
        unique=False,
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_certificado_curso_id"),
        "certificado",
        ["curso_id"],
        unique=False,
        schema="formacion",
    )
    op.create_table(
        "convocatoria",
        sa.Column("sesion_id", sa.Uuid(), nullable=False),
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
            name=op.f("fk_convocatoria_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["sesion_id"], ["formacion.sesion.id"], name=op.f("fk_convocatoria_sesion_id_sesion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_convocatoria")),
        sa.UniqueConstraint(
            "sesion_id", "colaborador_id", name=op.f("uq_convocatoria_sesion_id_colaborador_id")
        ),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_convocatoria_colaborador_id"),
        "convocatoria",
        ["colaborador_id"],
        unique=False,
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_convocatoria_sesion_id"),
        "convocatoria",
        ["sesion_id"],
        unique=False,
        schema="formacion",
    )
    op.create_table(
        "intento_evaluacion",
        sa.Column("sesion_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("momento", sa.String(length=4), nullable=False),
        sa.Column("puntaje", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("aprobado", sa.Boolean(), nullable=False),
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
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_intento_evaluacion_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["sesion_id"], ["formacion.sesion.id"], name=op.f("fk_intento_evaluacion_sesion_id_sesion")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_intento_evaluacion")),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_intento_evaluacion_colaborador_id"),
        "intento_evaluacion",
        ["colaborador_id"],
        unique=False,
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_intento_evaluacion_sesion_id"),
        "intento_evaluacion",
        ["sesion_id"],
        unique=False,
        schema="formacion",
    )
    op.create_table(
        "requisito_formacion",
        sa.Column("curso_id", sa.Uuid(), nullable=False),
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("plazo_dias_ingreso", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_requisito_formacion_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["curso_id"], ["formacion.curso.id"], name=op.f("fk_requisito_formacion_curso_id_curso")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_requisito_formacion")),
        sa.UniqueConstraint("curso_id", "cargo_id", name=op.f("uq_requisito_formacion_curso_id_cargo_id")),
        schema="formacion",
    )
    op.create_index(
        op.f("ix_formacion_requisito_formacion_cargo_id"),
        "requisito_formacion",
        ["cargo_id"],
        unique=False,
        schema="formacion",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS formacion")
