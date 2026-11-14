import uuid
from datetime import date

from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

C = "/api/v1/colaboradores"


async def _titular(cliente, admin, est, email):
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    u = await crear_usuario(cliente, admin, email, [{"rol": "COLABORADOR"}])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    return c, await iniciar_sesion(cliente, email, "ClaveSegura123")


async def test_autoservicio_contactos_y_familia(cliente, admin):
    est = await estructura(cliente, admin)
    yo, token = await _titular(cliente, admin, est, "yo@empresa.com.co")
    otro, token_otro = await _titular(cliente, admin, est, "otro@empresa.com.co")

    # El titular registra sus contactos; solo uno queda como principal.
    await post(
        cliente,
        f"{C}/{yo['id']}/contactos",
        {"nombre": "Ana Pérez", "parentesco": "madre", "telefono": "3001234567", "principal": True},
        token,
    )
    contactos = await post(
        cliente,
        f"{C}/{yo['id']}/contactos",
        {"nombre": "Luis Gómez", "parentesco": "hermano", "telefono": "+57 310 555 0000", "principal": True},
        token,
    )
    assert [(c["nombre"], c["principal"]) for c in contactos] == [("Ana Pérez", False), ("Luis Gómez", True)]
    r = await cliente.post(
        f"{C}/{yo['id']}/contactos",
        json={"nombre": "X Y", "parentesco": "otro", "telefono": "abc"},
        headers=token,
    )
    assert r.status_code == 422

    # Nadie fuera de su alcance ve ni modifica el expediente ajeno (404, sin revelar que existe).
    assert (await cliente.get(f"{C}/{yo['id']}/contactos", headers=token_otro)).status_code == 404
    r = await cliente.post(
        f"{C}/{yo['id']}/contactos",
        json={"nombre": "Intruso", "parentesco": "otro", "telefono": "3000000000"},
        headers=token_otro,
    )
    assert r.status_code == 403  # no tiene permiso de gestión: no se revela si el expediente existe

    hoy = date.today()
    mayor = date(hoy.year - 26, 1, 1).isoformat()
    familia = await post(
        cliente,
        f"{C}/{yo['id']}/familiares",
        {"nombres": "Hijo Mayor", "parentesco": "hijo", "fecha_nacimiento": mayor, "beneficiario_eps": True},
        token,
    )
    assert familia[0]["edad"] == 26 and "25 años" in familia[0]["advertencias"][0]
    familia = await post(
        cliente,
        f"{C}/{yo['id']}/familiares",
        {
            "nombres": "Madre",
            "parentesco": "madre",
            "fecha_nacimiento": "1960-05-01",
            "beneficiario_eps": True,
        },
        token,
    )
    madre = next(f for f in familia if f["parentesco"] == "madre")
    assert madre["advertencias"] == [
        "Los padres solo son beneficiarios en salud si no hay pareja ni hijos beneficiarios"
    ]

    # Corregir y retirar: el hijo deja de ser beneficiario y desaparece la advertencia de la madre al retirarlo.
    hijo = next(f for f in familia if f["parentesco"] == "hijo")
    r = await cliente.put(
        f"{C}/{yo['id']}/familiares/{hijo['id']}", json={**hijo, "beneficiario_eps": False}, headers=token
    )
    assert r.status_code == 200 and all(f["advertencias"] == [] for f in r.json())
    assert (await cliente.delete(f"{C}/{yo['id']}/familiares/{hijo['id']}", headers=token)).status_code == 204
    assert [
        f["nombres"] for f in (await cliente.get(f"{C}/{yo['id']}/familiares", headers=admin)).json()
    ] == ["Madre"]
    assert (await cliente.delete(f"{C}/{yo['id']}/familiares/{hijo['id']}", headers=token)).status_code == 404
    assert otro["id"]


async def test_formacion_experiencia_y_antecedentes(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    yo, token = await _titular(cliente, admin, est, "yo@empresa.com.co")

    r = await cliente.post(
        f"{C}/{yo['id']}/formacion-academica",
        json={
            "nivel": "profesional",
            "titulo": "Ingeniería",
            "institucion": "Universidad",
            "archivo_id": str(uuid.uuid4()),
        },
        headers=token,
    )
    assert r.status_code == 422  # soporte inexistente o ajeno
    r = await cliente.post(
        f"{C}/{yo['id']}/formacion-academica",
        json={
            "nivel": "maestria",
            "titulo": "Maestría",
            "institucion": "U",
            "en_curso": True,
            "fecha_grado": "2025-01-01",
        },
        headers=token,
    )
    assert r.status_code == 422  # en curso y con grado no tiene sentido
    await post(
        cliente,
        f"{C}/{yo['id']}/formacion-academica",
        {
            "nivel": "profesional",
            "titulo": "Ingeniería industrial",
            "institucion": "Universidad Nacional",
            "fecha_grado": "2015-06-20",
            "tarjeta_profesional": "TP-123",
        },
        token,
    )
    exp = await post(
        cliente,
        f"{C}/{yo['id']}/experiencia",
        {"empresa": "Constructora Andes", "cargo": "Auxiliar", "desde": "2016-02-01", "hasta": "2018-08-01"},
        token,
    )
    assert exp[0]["meses"] == 30
    r = await cliente.post(
        f"{C}/{yo['id']}/experiencia",
        json={"empresa": "X", "cargo": "Y", "desde": "2020-01-01", "hasta": "2019-01-01"},
        headers=token,
    )
    assert r.status_code == 422

    # Antecedentes: solo la empresa los registra y los consulta; la observación queda cifrada.
    cuerpo = {
        "tipo": "procuraduria",
        "fecha_consulta": "2026-07-25",
        "resultado": "sin_anotaciones",
        "observacion": "Consulta en línea sin novedad",
    }
    assert (await cliente.post(f"{C}/{yo['id']}/antecedentes", json=cuerpo, headers=token)).status_code == 403
    antecedentes = await post(cliente, f"{C}/{yo['id']}/antecedentes", cuerpo, admin)
    assert antecedentes[0]["observacion"] == "Consulta en línea sin novedad"
    assert (await cliente.get(f"{C}/{yo['id']}/antecedentes", headers=token)).status_code == 403
    async with base_datos.engine.connect() as conn:
        crudo = (await conn.execute(consulta_cruda(conn, "personal.antecedente", "observacion"))).scalar_one()
    assert b"novedad" not in (crudo if isinstance(crudo, bytes) else crudo.encode())
