"""Certificado laboral en autoservicio con código de verificación

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-20

Generada con `python -m scripts.generar_ops personal.certificado_laboral` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "certificado_laboral",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("codigo", sa.String(length=16), nullable=False),
        sa.Column("emitido_el", sa.Date(), nullable=False),
        sa.Column("dirigido_a", sa.String(length=150), nullable=False),
        sa.Column("incluye_salario", sa.Boolean(), nullable=False),
        sa.Column(
            "contenido",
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
            name=op.f("fk_certificado_laboral_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_certificado_laboral")),
        sa.UniqueConstraint("codigo", name=op.f("uq_certificado_laboral_codigo")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_certificado_laboral_colaborador_id"),
        "certificado_laboral",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS personal.certificado_laboral")
