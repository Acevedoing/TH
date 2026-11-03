"""Genera el código Alembic (create_table / create_index) de las tablas indicadas a partir de los modelos.

Útil cuando no hay un PostgreSQL disponible para `alembic revision --autogenerate`.
Uso: python -m scripts.generar_ops organizacion personal contratos auditoria.acceso_sensible
"""

import sys

from alembic.autogenerate import render_python_code
from alembic.operations import ops

import app.models  # noqa: F401
from app.core.db import Base
from app.shared.types import FechaHoraUTC, TextoCifrado


def _render(tipo, obj, contexto):
    if tipo == "type" and isinstance(obj, TextoCifrado):
        return "sa.LargeBinary()"
    if tipo == "type" and isinstance(obj, FechaHoraUTC):
        return "sa.DateTime(timezone=True)"
    return False


def _incluida(tabla, filtros: list[str]) -> bool:
    return any(tabla.schema == f or f"{tabla.schema}.{tabla.name}" == f for f in filtros)


def main(filtros: list[str]) -> None:
    operaciones = []
    for tabla in Base.metadata.sorted_tables:
        if not _incluida(tabla, filtros):
            continue
        operaciones.append(ops.CreateTableOp.from_table(tabla))
        operaciones.extend(
            ops.CreateIndexOp.from_index(i) for i in sorted(tabla.indexes, key=lambda i: i.name)
        )
    print(render_python_code(ops.UpgradeOps(ops=operaciones), render_item=_render))


if __name__ == "__main__":
    main(sys.argv[1:])
