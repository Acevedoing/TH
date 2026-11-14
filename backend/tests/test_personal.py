from sqlalchemy import select

from app.core.audit import AccesoSensible
from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import POLITICA, colaborador, contrato, estructura, post


async def test_nit_con_dv_invalido(cliente, admin):
    r = await cliente.post(
        "/api/v1/organizacion/empresas",
        json={"nit": "800197268", "dv": "5", "razon_social": "X S.A.S."},
        headers=admin,
    )
    assert r.status_code == 422


async def test_jerarquia_de_areas_sin_ciclos(cliente, admin):
    est = await estructura(cliente, admin)
    hija = await post(
        cliente,
        "/api/v1/organizacion/areas",
        {"empresa_id": est["empresa"], "nombre": "Mantenimiento", "padre_id": est["area"]},
        admin,
    )
    r = await cliente.patch(
        f"/api/v1/organizacion/areas/{est['area']}", json={"padre_id": hija["id"]}, headers=admin
    )
    assert r.status_code == 422


async def test_documento_cifrado_buscable_y_unico(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"], numero_documento="52123456")
    assert c["numero_documento"] == "52123456" and c["estado"] == "aspirante"

    r = await cliente.post(
        "/api/v1/colaboradores",
        json={**{k: c[k] for k in ("empresa_id", "tipo_documento", "nombres", "apellidos", "fecha_nacimiento", "sexo")},
              "numero_documento": "52123456"},
        headers=admin,
    )  # fmt: skip
    assert r.status_code == 409

    encontrados = (
        await cliente.get("/api/v1/colaboradores", params={"buscar": "52123456"}, headers=admin)
    ).json()
    assert [x["id"] for x in encontrados["items"]] == [c["id"]]

    async with base_datos.engine.connect() as conn:
        crudo = (
            await conn.execute(consulta_cruda(conn, "personal.colaborador", "numero_documento"))
        ).scalar_one()
    assert b"52123456" not in crudo


async def test_sensibles_requieren_autorizacion_vigente(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    url = f"/api/v1/colaboradores/{c['id']}"
    sensibles = {"grupo_sanguineo": "O+", "tiene_discapacidad": True, "tipo_discapacidad": "Auditiva"}

    r = await cliente.put(f"{url}/sensibles", json=sensibles, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "sin_autorizacion_sensibles"

    politica = await post(
        cliente,
        "/api/v1/habeas-data/politicas",
        {"numero_version": "1.0", "texto": POLITICA, "vigente_desde": "2026-01-01"},
        admin,
    )
    # Autorización sin datos sensibles no basta.
    await post(
        cliente,
        f"{url}/autorizaciones",
        {
            "politica_id": politica["id"],
            "finalidades": ["Gestión laboral"],
            "incluye_sensibles": False,
            "canal": "fisico",
        },
        admin,
    )
    assert (await cliente.put(f"{url}/sensibles", json=sensibles, headers=admin)).status_code == 422

    aut = await post(
        cliente,
        f"{url}/autorizaciones",
        {
            "politica_id": politica["id"],
            "finalidades": ["SST", "Cuota de inclusión"],
            "incluye_sensibles": True,
            "canal": "fisico",
        },
        admin,
    )
    assert (await cliente.put(f"{url}/sensibles", json=sensibles, headers=admin)).status_code == 204

    r = await cliente.get(
        f"{url}/sensibles", params={"finalidad": "Reporte de cuota de inclusión"}, headers=admin
    )
    assert r.status_code == 200 and r.json()["tipo_discapacidad"] == "Auditiva"
    async with base_datos.sessionmaker() as s:
        accesos = list(await s.scalars(select(AccesoSensible)))
    assert len(accesos) == 1 and accesos[0].finalidad == "Reporte de cuota de inclusión"

    # La auditoría no expone los valores cifrados.
    cambios = (
        await cliente.get(
            "/api/v1/auditoria", params={"tabla": "personal.colaborador_sensible"}, headers=admin
        )
    ).json()["items"]
    assert cambios[0]["despues"]["tipo_discapacidad"] == "***"

    # Revocada la autorización, ya no se pueden registrar sensibles.
    await post(cliente, f"{url}/autorizaciones/{aut['id']}/revocar", {}, admin, 200)
    assert (await cliente.put(f"{url}/sensibles", json=sensibles, headers=admin)).status_code == 422


async def test_autorizacion_solo_sobre_politica_vigente(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    vieja = await post(
        cliente,
        "/api/v1/habeas-data/politicas",
        {"numero_version": "1.0", "texto": POLITICA, "vigente_desde": "2025-01-01"},
        admin,
    )
    await post(
        cliente,
        "/api/v1/habeas-data/politicas",
        {"numero_version": "2.0", "texto": POLITICA + "v2", "vigente_desde": "2026-01-01"},
        admin,
    )
    r = await cliente.post(
        f"/api/v1/colaboradores/{c['id']}/autorizaciones",
        json={"politica_id": vieja["id"], "finalidades": ["x"], "incluye_sensibles": True, "canal": "fisico"},
        headers=admin,
    )
    assert r.status_code == 422


async def test_afiliaciones_traslado_y_riesgo_arl(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    eps1 = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS Uno"}, admin
    )
    eps2 = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000002", "nombre": "EPS Dos"}, admin
    )
    arl = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "ARL", "nit": "900000003", "nombre": "ARL"}, admin
    )
    url = f"/api/v1/colaboradores/{c['id']}/afiliaciones"

    await post(cliente, url, {"entidad_id": eps1["id"], "fecha_afiliacion": "2026-01-01"}, admin)
    await post(cliente, url, {"entidad_id": eps2["id"], "fecha_afiliacion": "2026-06-01"}, admin)
    await post(cliente, url, {"entidad_id": arl["id"], "fecha_afiliacion": "2026-01-01"}, admin, 422)
    await post(
        cliente,
        url,
        {"entidad_id": arl["id"], "fecha_afiliacion": "2026-01-01", "nivel_riesgo_arl": 3},
        admin,
    )

    afiliaciones = (await cliente.get(url, headers=admin)).json()
    eps = [a for a in afiliaciones if a["tipo"] == "EPS"]
    assert [a["fecha_retiro"] for a in eps] == ["2026-05-31", None]


async def test_alcance_equipo_y_propio(cliente, admin):
    est = await estructura(cliente, admin)
    jefe = await colaborador(cliente, admin, est["empresa"])
    equipo = await colaborador(cliente, admin, est["empresa"])
    otro = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, jefe["id"])
    await contrato(cliente, admin, est, equipo["id"], jefe_inmediato_id=jefe["id"])
    await contrato(cliente, admin, est, otro["id"])

    u = await crear_usuario(
        cliente, admin, "jefe@empresa.com.co", [{"rol": "LIDER_PROCESO"}, {"rol": "COLABORADOR"}]
    )
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": jefe["id"]}, headers=admin)
    token = await iniciar_sesion(cliente, "jefe@empresa.com.co", "ClaveSegura123")

    visibles = (await cliente.get("/api/v1/colaboradores", headers=token)).json()["items"]
    assert {x["id"] for x in visibles} == {jefe["id"], equipo["id"]}
    assert (await cliente.get(f"/api/v1/colaboradores/{otro['id']}", headers=token)).status_code == 404
    # Leer no es gestionar: el líder no edita expedientes.
    r = await cliente.patch(f"/api/v1/colaboradores/{equipo['id']}", json={"nombres": "Otro"}, headers=token)
    assert r.status_code == 403
