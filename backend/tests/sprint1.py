"""Fábricas de datos para las pruebas del Sprint 1 (organización, personal, contratos)."""

from datetime import date
from itertools import count

_secuencia = count(1)

NIT_EMPRESA, DV_EMPRESA = "800197268", "4"
POLITICA = "Política de tratamiento de datos personales. " * 3


async def post(cliente, url: str, cuerpo: dict, headers: dict, esperado: int = 201) -> dict:
    r = await cliente.post(url, json=cuerpo, headers=headers)
    assert r.status_code == esperado, r.text
    return r.json()


async def estructura(cliente, admin) -> dict:
    """Empresa, sede, área, cargo y SMLMV de 2026, de este año y del siguiente (valor de prueba, no oficial)."""
    for anio in sorted({2026, date.today().year, date.today().year + 1}):
        await post(
            cliente,
            "/api/v1/parametros/smlmv",
            {"anio": anio, "valor": "1500000", "auxilio_transporte": "200000", "decreto": "Valor de prueba"},
            admin,
        )
    empresa = await post(
        cliente,
        "/api/v1/organizacion/empresas",
        {"nit": NIT_EMPRESA, "dv": DV_EMPRESA, "razon_social": "Empresa de Pruebas S.A.S."},
        admin,
    )
    e = empresa["id"]
    sede = await post(
        cliente,
        "/api/v1/organizacion/sedes",
        {"empresa_id": e, "nombre": "Bogotá", "municipio_dane": "11001"},
        admin,
    )
    area = await post(
        cliente, "/api/v1/organizacion/areas", {"empresa_id": e, "nombre": "Operaciones"}, admin
    )
    cargo = await post(
        cliente,
        "/api/v1/organizacion/cargos",
        {"empresa_id": e, "nombre": "Técnico", "area_id": area["id"], "nivel_riesgo_arl": 3},
        admin,
    )
    return {"empresa": e, "sede": sede["id"], "area": area["id"], "cargo": cargo["id"]}


async def colaborador(cliente, admin, empresa_id: str, **extra) -> dict:
    n = next(_secuencia)
    return await post(
        cliente,
        "/api/v1/colaboradores",
        {
            "empresa_id": empresa_id,
            "tipo_documento": "CC",
            "numero_documento": f"10{n:08d}",
            "nombres": f"Nombre{n}",
            "apellidos": "Pruebas",
            "fecha_nacimiento": "1990-05-10",
            "sexo": "F",
            **extra,
        },
        admin,
    )


async def contrato(cliente, admin, est: dict, colaborador_id: str, esperado: int = 201, **extra) -> dict:
    cuerpo = {
        "colaborador_id": colaborador_id,
        "cargo_id": est["cargo"],
        "area_id": est["area"],
        "sede_id": est["sede"],
        "fecha_inicio": "2026-08-01",
        "salario": "2500000",
        "horas_semanales": "42",
        "periodo_prueba_dias": 60,
        **extra,
    }
    return await post(cliente, "/api/v1/contratos", cuerpo, admin, esperado)
