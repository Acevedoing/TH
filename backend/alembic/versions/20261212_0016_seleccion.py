"""Etapa 2D: selección (vacantes, candidatos, postulaciones y notas)

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-12

Generada con `python -m scripts.generar_ops seleccion`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLAS = (
    "seleccion.nota_postulacion",
    "seleccion.postulacion",
    "seleccion.candidato_empleo",
    "seleccion.vacante",
)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS seleccion")
    op.create_table(
        "candidato_empleo",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("tipo_documento", sa.String(length=5), nullable=False),
        sa.Column("numero_documento", sa.LargeBinary(), nullable=True),
        sa.Column("numero_documento_hash", sa.String(length=64), nullable=False),
        sa.Column("nombres", sa.String(length=120), nullable=False),
        sa.Column("apellidos", sa.String(length=120), nullable=False),
        sa.Column("email", sa.LargeBinary(), nullable=True),
        sa.Column("celular", sa.LargeBinary(), nullable=True),
        sa.Column("ciudad", sa.String(length=80), nullable=True),
        sa.Column("politica_id", sa.Uuid(), nullable=True),
        sa.Column("autorizado_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("acepta_futuras", sa.Boolean(), nullable=False),
        sa.Column("conservar_hasta", sa.Date(), nullable=False),
        sa.Column("depurado_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_candidato_empleo_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["politica_id"],
            ["personal.politica_datos_version.id"],
            name=op.f("fk_candidato_empleo_politica_id_politica_datos_version"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidato_empleo")),
        sa.UniqueConstraint(
            "empresa_id",
            "numero_documento_hash",
            name=op.f("uq_candidato_empleo_empresa_id_numero_documento_hash"),
        ),
        schema="seleccion",
    )
    op.create_index(
        op.f("ix_seleccion_candidato_empleo_empresa_id"),
        "candidato_empleo",
        ["empresa_id"],
        unique=False,
        schema="seleccion",
    )
    op.create_table(
        "vacante",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("codigo", sa.String(length=12), nullable=False),
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("area_id", sa.Uuid(), nullable=True),
        sa.Column("sede_id", sa.Uuid(), nullable=True),
        sa.Column("responsable_id", sa.Uuid(), nullable=True),
        sa.Column("titulo", sa.String(length=150), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("requisitos", sa.Text(), nullable=True),
        sa.Column("tipo_contrato", sa.String(length=20), nullable=False),
        sa.Column("modalidad", sa.String(length=20), nullable=False),
        sa.Column("salario_min", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("salario_max", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("mostrar_salario", sa.Boolean(), nullable=False),
        sa.Column("cupos", sa.Integer(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "borrador",
                "publicada",
                "cerrada",
                "cubierta",
                name="estadovacante",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("publicada_el", sa.Date(), nullable=True),
        sa.Column("cierra_el", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["area_id"], ["organizacion.area.id"], name=op.f("fk_vacante_area_id_area")),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_vacante_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_vacante_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["responsable_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_vacante_responsable_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["organizacion.sede.id"], name=op.f("fk_vacante_sede_id_sede")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vacante")),
        sa.UniqueConstraint("codigo", name=op.f("uq_vacante_codigo")),
        schema="seleccion",
    )
    op.create_index(
        op.f("ix_seleccion_vacante_empresa_id"), "vacante", ["empresa_id"], unique=False, schema="seleccion"
    )
    op.create_table(
        "postulacion",
        sa.Column("vacante_id", sa.Uuid(), nullable=False),
        sa.Column("candidato_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "recibida",
                "preseleccion",
                "entrevista",
                "pruebas",
                "oferta",
                "contratada",
                "descartada",
                "retirada",
                name="estadopostulacion",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("estado_desde", sa.Date(), nullable=False),
        sa.Column("hoja_vida_clave", sa.String(length=255), nullable=True),
        sa.Column("hoja_vida_sha256", sa.String(length=64), nullable=True),
        sa.Column("hoja_vida_tamano", sa.Integer(), nullable=True),
        sa.Column("presentacion", sa.LargeBinary(), nullable=True),
        sa.Column("puntaje", sa.Integer(), nullable=True),
        sa.Column("motivo_descarte", sa.Text(), nullable=True),
        sa.Column("colaborador_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidato_id"],
            ["seleccion.candidato_empleo.id"],
            name=op.f("fk_postulacion_candidato_id_candidato_empleo"),
        ),
        sa.ForeignKeyConstraint(
            ["vacante_id"], ["seleccion.vacante.id"], name=op.f("fk_postulacion_vacante_id_vacante")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_postulacion")),
        sa.UniqueConstraint(
            "vacante_id", "candidato_id", name=op.f("uq_postulacion_vacante_id_candidato_id")
        ),
        schema="seleccion",
    )
    op.create_index(
        op.f("ix_seleccion_postulacion_candidato_id"),
        "postulacion",
        ["candidato_id"],
        unique=False,
        schema="seleccion",
    )
    op.create_index(
        op.f("ix_seleccion_postulacion_vacante_id"),
        "postulacion",
        ["vacante_id"],
        unique=False,
        schema="seleccion",
    )
    op.create_table(
        "nota_postulacion",
        sa.Column("postulacion_id", sa.Uuid(), nullable=False),
        sa.Column("autor_usuario_id", sa.Uuid(), nullable=False),
        sa.Column("autor_nombre", sa.String(length=150), nullable=False),
        sa.Column("tipo", sa.String(length=12), nullable=False),
        sa.Column("texto", sa.LargeBinary(), nullable=False),
        sa.Column("calificacion", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["postulacion_id"],
            ["seleccion.postulacion.id"],
            name=op.f("fk_nota_postulacion_postulacion_id_postulacion"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nota_postulacion")),
        schema="seleccion",
    )
    op.create_index(
        op.f("ix_seleccion_nota_postulacion_postulacion_id"),
        "nota_postulacion",
        ["postulacion_id"],
        unique=False,
        schema="seleccion",
    )


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    op.execute("DROP SCHEMA IF EXISTS seleccion")
