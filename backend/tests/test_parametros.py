import pytest

from tests.conftest import crear_usuario, iniciar_sesion

URL = "/api/v1/parametros"


@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [
        ("2025-06-30", "0.750000"),
        ("2026-06-30", "0.800000"),
        ("2026-07-01", "0.900000"),
        ("2027-07-01", "1.000000"),
    ],
)
async def test_recargo_dominical_escalonado_ley_2466(cliente, admin, fecha, esperado):
    r = await cliente.get(f"{URL}/RECARGO_DOMINICAL_FESTIVO/vigente", params={"fecha": fecha}, headers=admin)
    assert r.status_code == 200
    assert r.json()["valor"] == esperado


@pytest.mark.parametrize(("fecha", "horas"), [("2026-07-14", "44.000000"), ("2026-07-15", "42.000000")])
async def test_jornada_maxima_ley_2101(cliente, admin, fecha, horas):
    r = await cliente.get(f"{URL}/JORNADA_MAX_SEMANAL_H/vigente", params={"fecha": fecha}, headers=admin)
    assert r.json()["valor"] == horas


async def test_hora_nocturna_sin_vigencia_antes_de_la_carga(cliente, admin):
    r = await cliente.get(
        f"{URL}/HORA_INICIO_NOCTURNO/vigente", params={"fecha": "2025-12-25"}, headers=admin
    )
    assert r.json()["valor_texto"] == "19:00"
    r = await cliente.get(
        f"{URL}/HORA_INICIO_NOCTURNO/vigente", params={"fecha": "2025-12-24"}, headers=admin
    )
    assert r.status_code == 404 and r.json()["error"]["codigo"] == "parametro_sin_vigencia"


async def test_nueva_vigencia_cierra_la_abierta(cliente, admin):
    nueva = {
        "codigo": "JORNADA_MAX_SEMANAL_H",
        "valor": "40",
        "unidad": "horas",
        "vigente_desde": "2030-01-01",
        "norma_fuente": "Norma hipotética de prueba",
    }
    assert (await cliente.post(URL, json=nueva, headers=admin)).status_code == 201
    vigencias = (await cliente.get(URL, params={"codigo": "JORNADA_MAX_SEMANAL_H"}, headers=admin)).json()
    assert [(v["vigente_desde"], v["vigente_hasta"]) for v in vigencias][-2:] == [
        ("2026-07-15", "2029-12-31"),
        ("2030-01-01", None),
    ]
    # Repetir la misma fecha de inicio es un solapamiento.
    r = await cliente.post(URL, json=nueva, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "vigencia_solapada"


async def test_valor_y_valor_texto_excluyentes(cliente, admin):
    r = await cliente.post(
        URL,
        json={
            "codigo": "X",
            "valor": "1",
            "valor_texto": "a",
            "unidad": "u",
            "vigente_desde": "2030-01-01",
            "norma_fuente": "Prueba",
        },
        headers=admin,
    )
    assert r.status_code == 422


async def test_colaborador_lee_pero_no_gestiona(cliente, admin):
    await crear_usuario(cliente, admin, "col@empresa.com.co", [{"rol": "COLABORADOR"}])
    col = await iniciar_sesion(cliente, "col@empresa.com.co", "ClaveSegura123")
    # COLABORADOR no tiene parametros:leer
    assert (await cliente.get(URL, headers=col)).status_code == 403
    await crear_usuario(cliente, admin, "ger@empresa.com.co", [{"rol": "GERENCIA"}])
    ger = await iniciar_sesion(cliente, "ger@empresa.com.co", "ClaveSegura123")
    assert (await cliente.get(URL, headers=ger)).status_code == 200
    r = await cliente.post(
        URL,
        json={
            "codigo": "X",
            "valor": "1",
            "unidad": "u",
            "vigente_desde": "2030-01-01",
            "norma_fuente": "Prueba",
        },
        headers=ger,
    )
    assert r.status_code == 403


async def test_festivos_y_smlmv(cliente, admin):
    festivos = (await cliente.get(f"{URL}/festivos", params={"anio": 2026}, headers=admin)).json()
    assert len(festivos) == 18
    smlmv = (await cliente.get(f"{URL}/smlmv", headers=admin)).json()
    assert smlmv[0]["anio"] == 2025
    r = await cliente.post(
        f"{URL}/smlmv",
        json={"anio": 2025, "valor": "1", "auxilio_transporte": "1", "decreto": "Duplicado"},
        headers=admin,
    )
    assert r.status_code == 409
