"""Sprint 1: organizacion, personal (expediente y habeas data), contratos y acceso a datos sensibles

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-03

Generada con `python -m scripts.generar_ops` desde los modelos.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESQUEMAS = ("organizacion", "personal", "contratos")
TABLAS = (  # orden inverso de dependencias, para el downgrade
    "contratos.terminacion",
    "contratos.otrosi",
    "contratos.prorroga",
    "contratos.contrato",
    "personal.afiliacion",
    "personal.autorizacion_datos",
    "personal.colaborador_sensible",
    "personal.colaborador",
    "personal.politica_datos_version",
    "personal.entidad_ss",
    "organizacion.cargo",
    "organizacion.centro_costo",
    "organizacion.area",
    "organizacion.sede",
    "organizacion.empresa",
    "auditoria.acceso_sensible",
)


def upgrade() -> None:
    for esquema in ESQUEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
    op.create_table(
        "acceso_sensible",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("recurso", sa.String(length=60), nullable=False),
        sa.Column("finalidad", sa.String(length=200), nullable=False),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("ocurrido_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acceso_sensible")),
        schema="auditoria",
    )
    op.create_index(
        op.f("ix_auditoria_acceso_sensible_colaborador_id"),
        "acceso_sensible",
        ["colaborador_id"],
        unique=False,
        schema="auditoria",
    )
    op.create_index(
        op.f("ix_auditoria_acceso_sensible_usuario_id"),
        "acceso_sensible",
        ["usuario_id"],
        unique=False,
        schema="auditoria",
    )
    op.create_table(
        "empresa",
        sa.Column("nit", sa.String(length=15), nullable=False),
        sa.Column("dv", sa.String(length=1), nullable=False),
        sa.Column("razon_social", sa.String(length=200), nullable=False),
        sa.Column("ciiu", sa.String(length=6), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_empresa")),
        sa.UniqueConstraint("nit", name=op.f("uq_empresa_nit")),
        schema="organizacion",
    )
    op.create_table(
        "entidad_ss",
        sa.Column(
            "tipo",
            sa.Enum(
                "EPS", "AFP", "ARL", "CCF", "CESANTIAS", name="tipoentidadss", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column("nit", sa.String(length=15), nullable=False),
        sa.Column("nombre", sa.String(length=200), nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=True),
        sa.Column("activa", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entidad_ss")),
        sa.UniqueConstraint("tipo", "nit", name=op.f("uq_entidad_ss_tipo_nit")),
        schema="personal",
    )
    op.create_table(
        "politica_datos_version",
        sa.Column("numero_version", sa.String(length=20), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("hash", sa.String(length=64), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_politica_datos_version")),
        sa.UniqueConstraint("numero_version", name=op.f("uq_politica_datos_version_numero_version")),
        schema="personal",
    )
    op.create_table(
        "area",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("padre_id", sa.Uuid(), nullable=True),
        sa.Column("lider_colaborador_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_area_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(["padre_id"], ["organizacion.area.id"], name=op.f("fk_area_padre_id_area")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_area")),
        schema="organizacion",
    )
    op.create_index(
        op.f("ix_organizacion_area_empresa_id"), "area", ["empresa_id"], unique=False, schema="organizacion"
    )
    op.create_table(
        "centro_costo",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("codigo", sa.String(length=30), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_centro_costo_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_centro_costo")),
        sa.UniqueConstraint("empresa_id", "codigo", name=op.f("uq_centro_costo_empresa_id_codigo")),
        schema="organizacion",
    )
    op.create_index(
        op.f("ix_organizacion_centro_costo_empresa_id"),
        "centro_costo",
        ["empresa_id"],
        unique=False,
        schema="organizacion",
    )
    op.create_table(
        "sede",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("municipio_dane", sa.String(length=5), nullable=False),
        sa.Column("direccion", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_sede_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sede")),
        schema="organizacion",
    )
    op.create_index(
        op.f("ix_organizacion_sede_empresa_id"), "sede", ["empresa_id"], unique=False, schema="organizacion"
    )
    op.create_table(
        "colaborador",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo_documento",
            sa.Enum("CC", "CE", "TI", "PA", "PPT", "PEP", name="tipodocumento", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("numero_documento", sa.LargeBinary(), nullable=False),
        sa.Column("numero_documento_hash", sa.String(length=64), nullable=False),
        sa.Column("nombres", sa.String(length=120), nullable=False),
        sa.Column("apellidos", sa.String(length=120), nullable=False),
        sa.Column("fecha_nacimiento", sa.Date(), nullable=False),
        sa.Column("sexo", sa.String(length=1), nullable=False),
        sa.Column("identidad_genero", sa.String(length=40), nullable=True),
        sa.Column("estado_civil", sa.String(length=20), nullable=True),
        sa.Column("email_corporativo", sa.String(length=254), nullable=True),
        sa.Column("email_personal", sa.LargeBinary(), nullable=True),
        sa.Column("celular", sa.LargeBinary(), nullable=True),
        sa.Column("direccion", sa.LargeBinary(), nullable=True),
        sa.Column("municipio_dane", sa.String(length=5), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "aspirante", "activo", "retirado", name="estadocolaborador", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column("fecha_ingreso_empresa", sa.Date(), nullable=True),
        sa.Column("fecha_retiro_empresa", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_colaborador_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_colaborador")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_colaborador_empresa_id"),
        "colaborador",
        ["empresa_id"],
        unique=False,
        schema="personal",
    )
    op.create_index(
        "uq_colaborador_documento_vigente",
        "colaborador",
        ["empresa_id", "numero_documento_hash"],
        unique=True,
        schema="personal",
        postgresql_where=sa.text("deleted_at IS NULL"),
        sqlite_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "cargo",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("area_id", sa.Uuid(), nullable=True),
        sa.Column("nivel", sa.String(length=40), nullable=True),
        sa.Column("nivel_riesgo_arl", sa.SmallInteger(), nullable=False),
        sa.Column("requiere_dotacion", sa.Boolean(), nullable=False),
        sa.Column("es_critico", sa.Boolean(), nullable=False),
        sa.Column(
            "perfil",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint("nivel_riesgo_arl BETWEEN 1 AND 5", name=op.f("ck_cargo_riesgo_arl_valido")),
        sa.ForeignKeyConstraint(["area_id"], ["organizacion.area.id"], name=op.f("fk_cargo_area_id_area")),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_cargo_empresa_id_empresa")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cargo")),
        schema="organizacion",
    )
    op.create_index(
        op.f("ix_organizacion_cargo_empresa_id"), "cargo", ["empresa_id"], unique=False, schema="organizacion"
    )
    op.create_table(
        "afiliacion",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "EPS", "AFP", "ARL", "CCF", "CESANTIAS", name="tipoentidadss", native_enum=False, length=20
            ),
            nullable=False,
        ),
        sa.Column("entidad_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_afiliacion", sa.Date(), nullable=False),
        sa.Column("fecha_retiro", sa.Date(), nullable=True),
        sa.Column("nivel_riesgo_arl", sa.SmallInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(tipo = 'ARL' AND nivel_riesgo_arl BETWEEN 1 AND 5) OR (tipo <> 'ARL' AND nivel_riesgo_arl IS NULL)",
            name=op.f("ck_afiliacion_riesgo_solo_arl"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_afiliacion_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["entidad_id"], ["personal.entidad_ss.id"], name=op.f("fk_afiliacion_entidad_id_entidad_ss")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_afiliacion")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_afiliacion_colaborador_id"),
        "afiliacion",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "autorizacion_datos",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("politica_id", sa.Uuid(), nullable=False),
        sa.Column(
            "finalidades",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("incluye_sensibles", sa.Boolean(), nullable=False),
        sa.Column("canal", sa.String(length=10), nullable=False),
        sa.Column("otorgada_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revocada_at", sa.DateTime(timezone=True), nullable=True),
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
            name=op.f("fk_autorizacion_datos_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["politica_id"],
            ["personal.politica_datos_version.id"],
            name=op.f("fk_autorizacion_datos_politica_id_politica_datos_version"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_autorizacion_datos")),
        schema="personal",
    )
    op.create_index(
        op.f("ix_personal_autorizacion_datos_colaborador_id"),
        "autorizacion_datos",
        ["colaborador_id"],
        unique=False,
        schema="personal",
    )
    op.create_table(
        "colaborador_sensible",
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("grupo_sanguineo", sa.LargeBinary(), nullable=True),
        sa.Column("tiene_discapacidad", sa.LargeBinary(), nullable=True),
        sa.Column("tipo_discapacidad", sa.LargeBinary(), nullable=True),
        sa.Column("etnia", sa.LargeBinary(), nullable=True),
        sa.Column("victima_conflicto", sa.LargeBinary(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_colaborador_sensible_colaborador_id_colaborador"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_colaborador_sensible")),
        sa.UniqueConstraint("colaborador_id", name=op.f("uq_colaborador_sensible_colaborador_id")),
        schema="personal",
    )
    op.create_table(
        "contrato",
        sa.Column("empresa_id", sa.Uuid(), nullable=False),
        sa.Column("colaborador_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.String(length=30), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "indefinido",
                "fijo",
                "obra_labor",
                "aprendizaje",
                "practica_laboral",
                "ocasional",
                name="tipocontrato",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("cargo_id", sa.Uuid(), nullable=False),
        sa.Column("area_id", sa.Uuid(), nullable=True),
        sa.Column("sede_id", sa.Uuid(), nullable=True),
        sa.Column("centro_costo_id", sa.Uuid(), nullable=True),
        sa.Column("jefe_inmediato_id", sa.Uuid(), nullable=True),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin_pactada", sa.Date(), nullable=True),
        sa.Column("fecha_fin_vigente", sa.Date(), nullable=True),
        sa.Column("descripcion_obra", sa.Text(), nullable=True),
        sa.Column("salario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column(
            "tipo_salario",
            sa.Enum("ordinario", "integral", name="tiposalario", native_enum=False, length=30),
            nullable=False,
        ),
        sa.Column("horas_semanales", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column(
            "modalidad",
            sa.Enum(
                "presencial",
                "remoto",
                "teletrabajo",
                "trabajo_en_casa",
                "hibrido",
                name="modalidad",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("periodo_prueba_dias", sa.Integer(), nullable=False),
        sa.Column("preaviso_notificado_el", sa.Date(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum("vigente", "terminado", "anulado", name="estadocontrato", native_enum=False, length=30),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["organizacion.area.id"], name=op.f("fk_contrato_area_id_area")),
        sa.ForeignKeyConstraint(
            ["cargo_id"], ["organizacion.cargo.id"], name=op.f("fk_contrato_cargo_id_cargo")
        ),
        sa.ForeignKeyConstraint(
            ["centro_costo_id"],
            ["organizacion.centro_costo.id"],
            name=op.f("fk_contrato_centro_costo_id_centro_costo"),
        ),
        sa.ForeignKeyConstraint(
            ["colaborador_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_contrato_colaborador_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["organizacion.empresa.id"], name=op.f("fk_contrato_empresa_id_empresa")
        ),
        sa.ForeignKeyConstraint(
            ["jefe_inmediato_id"],
            ["personal.colaborador.id"],
            name=op.f("fk_contrato_jefe_inmediato_id_colaborador"),
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["organizacion.sede.id"], name=op.f("fk_contrato_sede_id_sede")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contrato")),
        sa.UniqueConstraint("empresa_id", "numero", name=op.f("uq_contrato_empresa_id_numero")),
        schema="contratos",
    )
    op.create_index(
        op.f("ix_contratos_contrato_area_id"), "contrato", ["area_id"], unique=False, schema="contratos"
    )
    op.create_index(
        op.f("ix_contratos_contrato_colaborador_id"),
        "contrato",
        ["colaborador_id"],
        unique=False,
        schema="contratos",
    )
    op.create_index(
        op.f("ix_contratos_contrato_jefe_inmediato_id"),
        "contrato",
        ["jefe_inmediato_id"],
        unique=False,
        schema="contratos",
    )
    op.create_index(
        op.f("ix_contratos_contrato_sede_id"), "contrato", ["sede_id"], unique=False, schema="contratos"
    )
    op.create_table(
        "otrosi",
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column(
            "valor_anterior",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "valor_nuevo",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("descripcion", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.contrato.id"], name=op.f("fk_otrosi_contrato_id_contrato")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_otrosi")),
        schema="contratos",
    )
    op.create_index(
        op.f("ix_contratos_otrosi_contrato_id"), "otrosi", ["contrato_id"], unique=False, schema="contratos"
    )
    op.create_table(
        "prorroga",
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("origen", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.contrato.id"], name=op.f("fk_prorroga_contrato_id_contrato")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prorroga")),
        sa.UniqueConstraint("contrato_id", "numero", name=op.f("uq_prorroga_contrato_id_numero")),
        schema="contratos",
    )
    op.create_table(
        "terminacion",
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "causal",
            sa.Enum(
                "renuncia",
                "mutuo_acuerdo",
                "justa_causa_empleador",
                "sin_justa_causa",
                "vencimiento_plazo",
                "fin_obra",
                "periodo_prueba",
                "pension",
                "fallecimiento",
                name="causalterminacion",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column(
            "clasificacion",
            sa.Enum(
                "voluntaria", "involuntaria", "otra", name="clasificacionretiro", native_enum=False, length=30
            ),
            nullable=False,
        ),
        sa.Column("observaciones", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.contrato.id"], name=op.f("fk_terminacion_contrato_id_contrato")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_terminacion")),
        sa.UniqueConstraint("contrato_id", name=op.f("uq_terminacion_contrato_id")),
        schema="contratos",
    )

    # Relación usuario -> colaborador (la tabla personal.colaborador ya existe).
    op.create_foreign_key(
        "fk_usuario_colaborador_id_colaborador",
        "usuario",
        "colaborador",
        ["colaborador_id"],
        ["id"],
        source_schema="seguridad",
        referent_schema="personal",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_usuario_colaborador_id_colaborador", "usuario", schema="seguridad", type_="foreignkey"
    )
    for tabla in TABLAS:
        op.execute(f"DROP TABLE IF EXISTS {tabla}")
    for esquema in reversed(ESQUEMAS):
        op.execute(f"DROP SCHEMA IF EXISTS {esquema}")
