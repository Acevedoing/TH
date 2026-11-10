"""Detecta desalineación entre los modelos ORM y las migraciones sin necesitar PostgreSQL:
se genera la SQL de `alembic upgrade head --sql` y se comparan tablas y columnas."""

import io
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Integer, inspect

from app.core.db import Base
from app.shared.models import AuditMixin

RAIZ = Path(__file__).resolve().parents[1]


def _sql_migraciones() -> str:
    salida = io.StringIO()
    config = Config(str(RAIZ / "alembic.ini"), output_buffer=salida)
    config.set_main_option("script_location", str(RAIZ / "alembic"))
    command.upgrade(config, "head", sql=True)
    return salida.getvalue()


def _tablas_en_sql(sql: str) -> dict[str, set[str]]:
    tablas = {}
    for nombre, cuerpo in re.findall(r"CREATE TABLE (\S+) \((.*?)\n\);", sql, flags=re.S):
        columnas = set()
        for linea in cuerpo.splitlines():
            linea = linea.strip()
            if linea and not linea.startswith(
                ("CONSTRAINT", "PRIMARY KEY", "UNIQUE", "FOREIGN KEY", "CHECK")
            ):
                columnas.add(linea.split()[0])
        tablas[nombre] = columnas
    for nombre, columna in re.findall(r"ALTER TABLE (\S+) ADD COLUMN (\S+)", sql):
        tablas[nombre].add(columna)
    for nombre, columna in re.findall(r"ALTER TABLE (\S+) DROP COLUMN (\S+)", sql):
        tablas[nombre].discard(columna.rstrip(";"))
    return tablas


def test_migraciones_coinciden_con_modelos():
    en_sql = _tablas_en_sql(_sql_migraciones())
    en_sql.pop("public.alembic_version")
    en_modelos = {f"{t.schema}.{t.name}": {c.name for c in t.columns} for t in Base.metadata.sorted_tables}
    assert set(en_sql) == set(en_modelos), "Tablas sin migración o migraciones sin modelo"
    diferencias = {t: (en_modelos[t] ^ en_sql[t]) for t in en_modelos if en_modelos[t] != en_sql[t]}
    assert not diferencias, f"Columnas distintas entre modelo y migración: {diferencias}"


def test_ningun_modelo_pisa_columnas_de_auditoria():
    for mapper in Base.registry.mappers:
        if issubclass(mapper.class_, AuditMixin):
            assert isinstance(inspect(mapper.class_).columns["version"].type, Integer), mapper.class_.__name__
