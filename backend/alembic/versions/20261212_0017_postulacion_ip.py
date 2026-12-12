"""Huella de la IP de origen de cada postulación, para limitar abusos del portal público

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "postulacion", sa.Column("ip_hash", sa.String(length=64), nullable=True), schema="seleccion"
    )
    op.create_index(
        op.f("ix_seleccion_postulacion_ip_hash"), "postulacion", ["ip_hash"], unique=False, schema="seleccion"
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_seleccion_postulacion_ip_hash"), table_name="postulacion", schema="seleccion")
    op.drop_column("postulacion", "ip_hash", schema="seleccion")
