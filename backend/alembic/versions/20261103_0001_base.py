"""Base: esquemas seguridad, auditoria y param

Revision ID: 0001
Revises:
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESQUEMAS = ("seguridad", "auditoria", "param")


def _auditoria() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("updated_by", sa.Uuid()),
        sa.Column("version", sa.Integer(), nullable=False),
    ]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    for esquema in ESQUEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")

    # ---------- seguridad ----------
    op.create_table(
        "permiso",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("codigo", sa.String(80), nullable=False),
        sa.Column("modulo", sa.String(40), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=False),
        sa.UniqueConstraint("codigo", name="uq_permiso_codigo"),
        schema="seguridad",
    )
    op.create_table(
        "rol",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("codigo", sa.String(40), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("alcance_por_defecto", sa.String(10), nullable=False),
        sa.Column("es_sistema", sa.Boolean(), nullable=False),
        *_auditoria(),
        sa.UniqueConstraint("codigo", name="uq_rol_codigo"),
        schema="seguridad",
    )
    op.create_table(
        "rol_permiso",
        sa.Column(
            "rol_id", sa.Uuid(), sa.ForeignKey("seguridad.rol.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column(
            "permiso_id",
            sa.Uuid(),
            sa.ForeignKey("seguridad.permiso.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        schema="seguridad",
    )
    op.create_table(
        "usuario",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("colaborador_id", sa.Uuid()),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("debe_cambiar_password", sa.Boolean(), nullable=False),
        sa.Column("intentos_fallidos", sa.Integer(), nullable=False),
        sa.Column("bloqueado_hasta", sa.DateTime(timezone=True)),
        sa.Column("ultimo_acceso", sa.DateTime(timezone=True)),
        sa.Column("token_version", sa.Integer(), nullable=False),
        *_auditoria(),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", sa.Uuid()),
        schema="seguridad",
    )
    op.create_index(
        "uq_usuario_email_vigente",
        "usuario",
        ["email"],
        unique=True,
        schema="seguridad",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "usuario_rol",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "usuario_id", sa.Uuid(), sa.ForeignKey("seguridad.usuario.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("rol_id", sa.Uuid(), sa.ForeignKey("seguridad.rol.id"), nullable=False),
        sa.Column("alcance", sa.String(10), nullable=False),
        sa.Column("alcance_ref_id", sa.Uuid()),
        *_auditoria(),
        sa.UniqueConstraint("usuario_id", "rol_id", name="uq_usuario_rol_usuario_id_rol_id"),
        sa.CheckConstraint(
            "alcance IN ('propio','equipo','area','sede','empresa')", name="ck_usuario_rol_alcance_valido"
        ),
        schema="seguridad",
    )
    op.create_table(
        "refresh_token",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "usuario_id", sa.Uuid(), sa.ForeignKey("seguridad.usuario.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("familia", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expira_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revocado_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip", sa.String(45)),
        sa.Column("user_agent", sa.String(255)),
        sa.UniqueConstraint("token_hash", name="uq_refresh_token_token_hash"),
        schema="seguridad",
    )
    op.create_index(
        "ix_seguridad_refresh_token_usuario_id", "refresh_token", ["usuario_id"], schema="seguridad"
    )
    op.create_index("ix_seguridad_refresh_token_familia", "refresh_token", ["familia"], schema="seguridad")

    # ---------- auditoria ----------
    op.create_table(
        "cambio",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tabla", sa.String(120), nullable=False),
        sa.Column("registro_id", sa.Uuid(), nullable=False),
        sa.Column("operacion", sa.String(12), nullable=False),
        sa.Column("antes", postgresql.JSONB()),
        sa.Column("despues", postgresql.JSONB()),
        sa.Column("usuario_id", sa.Uuid()),
        sa.Column("ip", sa.String(45)),
        sa.Column("ocurrido_at", sa.DateTime(timezone=True), nullable=False),
        schema="auditoria",
    )
    op.create_index("ix_cambio_registro", "cambio", ["tabla", "registro_id"], schema="auditoria")
    op.create_index("ix_auditoria_cambio_ocurrido_at", "cambio", ["ocurrido_at"], schema="auditoria")

    # ---------- param ----------
    op.create_table(
        "parametro_legal",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("codigo", sa.String(60), nullable=False),
        sa.Column("valor", sa.Numeric(18, 6)),
        sa.Column("valor_texto", sa.String(120)),
        sa.Column("unidad", sa.String(20), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column("vigente_hasta", sa.Date()),
        sa.Column("norma_fuente", sa.String(200), nullable=False),
        sa.Column("observacion", sa.Text()),
        *_auditoria(),
        sa.UniqueConstraint("codigo", "vigente_desde", name="uq_parametro_legal_codigo_vigente_desde"),
        sa.CheckConstraint(
            "(valor IS NOT NULL) <> (valor_texto IS NOT NULL)", name="ck_parametro_legal_un_solo_valor"
        ),
        sa.CheckConstraint(
            "vigente_hasta IS NULL OR vigente_hasta >= vigente_desde", name="ck_parametro_legal_rango_valido"
        ),
        schema="param",
    )
    op.create_index("ix_param_parametro_legal_codigo", "parametro_legal", ["codigo"], schema="param")
    # Respaldo en BD de la regla de no solapamiento de vigencias.
    op.execute(
        "ALTER TABLE param.parametro_legal ADD CONSTRAINT ex_parametro_legal_sin_solape "
        "EXCLUDE USING gist (codigo WITH =, daterange(vigente_desde, vigente_hasta, '[]') WITH &&)"
    )
    op.create_table(
        "festivo",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("tipo", sa.String(10), nullable=False),
        *_auditoria(),
        sa.UniqueConstraint("fecha", name="uq_festivo_fecha"),
        schema="param",
    )
    op.create_table(
        "smlmv",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("anio", sa.Integer(), nullable=False),
        sa.Column("valor", sa.Numeric(14, 2), nullable=False),
        sa.Column("auxilio_transporte", sa.Numeric(14, 2), nullable=False),
        sa.Column("decreto", sa.String(120), nullable=False),
        *_auditoria(),
        sa.UniqueConstraint("anio", name="uq_smlmv_anio"),
        schema="param",
    )

    # La auditoría es de solo inserción: se revoca UPDATE/DELETE al rol de la aplicación en el despliegue.


def downgrade() -> None:
    for esquema in reversed(ESQUEMAS):
        op.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
