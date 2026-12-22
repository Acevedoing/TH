from sqlalchemy import select

from app.core.audit import AccesoSensible
from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

S = "/api/v1/sst"


async def test_examenes_resultado_restriccion_y_datos_de_salud(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    orden = await post(
        cliente,
        f"{S}/examenes",
        {
            "colaborador_id": c["id"],
            "momento": "periodico",
            "examenes": ["Examen ocupacional", "Audiometría"],
            "ips": "IPS Salud Laboral",
            "fecha_orden": "2026-09-01",
        },
        admin,
    )
    assert orden["estado"] == "ordenada" and orden["cargo_nombre"] == "Técnico"

    cuerpo = {
        "fecha_realizacion": "2026-09-03",
        "concepto": "apto_con_restricciones",
        "proximo_examen": "2027-09-03",
    }
    r = await cliente.post(f"{S}/examenes/{orden['id']}/resultado", json=cuerpo, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "falta_restriccion"
    cuerpo |= {
        "recomendaciones": "Pausas activas cada dos horas",
        "restriccion": {"descripcion": "No levantar cargas de más de 15 kg", "hasta": "2045-03-03"},
    }
    hecho = await post(cliente, f"{S}/examenes/{orden['id']}/resultado", cuerpo, admin, 200)
    assert hecho["estado"] == "realizada" and hecho["resultado"]["concepto"] == "apto_con_restricciones"
    assert hecho["resultado"]["tiene_recomendaciones"] and "recomendaciones" not in hecho["resultado"]

    # Los datos de salud quedan cifrados en la base de datos.
    async with base_datos.engine.connect() as conn:
        crudo = (
            await conn.execute(consulta_cruda(conn, "sst.resultado_examen", "recomendaciones"))
        ).scalar_one()
    assert b"Pausas" not in (crudo if isinstance(crudo, bytes) else crudo.encode())

    [restr] = (
        await cliente.get(f"{S}/restricciones", params={"empresa_id": est["empresa"]}, headers=admin)
    ).json()
    assert restr["origen"] == "examen" and restr["vigente"] and "descripcion" not in restr
    r = await cliente.post(f"{S}/restricciones/{restr['id']}/leer", json={"finalidad": "x"}, headers=admin)
    assert r.status_code == 422  # la finalidad es obligatoria y concreta
    detalle = await post(
        cliente,
        f"{S}/restricciones/{restr['id']}/leer",
        {"finalidad": "Asignar tareas compatibles"},
        admin,
        200,
    )
    assert detalle["descripcion"] == "No levantar cargas de más de 15 kg"
    rec = await post(
        cliente,
        f"{S}/examenes/{orden['id']}/recomendaciones",
        {"finalidad": "Plan de pausas activas"},
        admin,
        200,
    )
    assert rec["recomendaciones"] == "Pausas activas cada dos horas"
    async with base_datos.sessionmaker() as sesion:
        accesos = (await sesion.scalars(select(AccesoSensible.recurso))).all()
    assert {"sst.restriccion_medica", "sst.resultado_examen"} <= set(accesos)

    # Un resultado no se registra dos veces; un líder no gestiona exámenes.
    r = await cliente.post(f"{S}/examenes/{orden['id']}/resultado", json=cuerpo, headers=admin)
    assert r.status_code == 422
    await crear_usuario(cliente, admin, "lider@empresa.com.co", [{"rol": "LIDER_PROCESO"}])
    lider = await iniciar_sesion(cliente, "lider@empresa.com.co", "ClaveSegura123")
    r = await cliente.get(f"{S}/examenes", params={"empresa_id": est["empresa"]}, headers=lider)
    assert r.status_code == 403


async def test_egreso_se_ordena_al_terminar_el_contrato(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])
    await post(
        cliente,
        f"/api/v1/contratos/{k['id']}/terminar",
        {"fecha": "2026-09-01", "causal": "renuncia"},
        admin,
        200,
    )
    [orden] = (
        await cliente.get(
            f"{S}/examenes", params={"empresa_id": est["empresa"], "momento": "egreso"}, headers=admin
        )
    ).json()
    assert orden["colaborador_id"] == c["id"] and orden["fecha_limite"] == "2026-09-08"  # 5 días hábiles
    alertas = (await cliente.get(f"{S}/alertas", params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert [o["id"] for o in alertas["ordenes_vencidas"]] == [orden["id"]]
    anulada = await post(
        cliente,
        f"{S}/examenes/{orden['id']}/anular",
        {"observacion": "No asistió dentro del plazo"},
        admin,
        200,
    )
    assert anulada["estado"] == "anulada" and not anulada["vencida"]


async def test_dotacion_de_ley_y_epp(cliente, admin):
    est = await estructura(cliente, admin)  # SMLMV 2026 de prueba: 1.500.000 → tope 3.000.000
    a = await colaborador(cliente, admin, est["empresa"])
    b = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, a["id"])  # ingreso 1-ago-2026, salario 2.500.000
    await contrato(cliente, admin, est, b["id"], salario="3500000")
    camisa = await post(
        cliente,
        f"{S}/elementos",
        {
            "empresa_id": est["empresa"],
            "tipo": "dotacion",
            "nombre": "Camisa de dotación",
            "requiere_talla": True,
        },
        admin,
    )
    guantes = await post(
        cliente,
        f"{S}/elementos",
        {"empresa_id": est["empresa"], "tipo": "epp", "nombre": "Guantes de nitrilo", "vida_util_dias": 30},
        admin,
    )
    r = await cliente.post(
        f"{S}/matriz",
        json={"cargo_id": est["cargo"], "elemento_id": camisa["id"], "cantidad": 2},
        headers=admin,
    )
    assert r.status_code == 204, r.text
    r = await cliente.post(
        f"{S}/matriz", json={"cargo_id": est["cargo"], "elemento_id": camisa["id"]}, headers=admin
    )
    assert r.status_code == 409

    q = {"empresa_id": est["empresa"], "anio": 2026}
    agosto = (await cliente.get(f"{S}/dotacion", params=q | {"numero": 2}, headers=admin)).json()
    assert agosto["fecha_limite"] == "2026-08-31" and agosto["elegibles"] == 0
    filas = {f["colaborador_id"]: f for f in agosto["filas"]}
    assert "antigüedad" in filas[a["id"]]["motivo"] and "Devenga más de 2" in filas[b["id"]]["motivo"]

    diciembre = (await cliente.get(f"{S}/dotacion", params=q | {"numero": 3}, headers=admin)).json()
    filas = {f["colaborador_id"]: f for f in diciembre["filas"]}
    assert filas[a["id"]]["elegible"] and not filas[b["id"]]["elegible"]
    assert filas[a["id"]]["elementos"] == [
        {"elemento_id": camisa["id"], "nombre": "Camisa de dotación", "cantidad": 2, "requiere_talla": True}
    ]

    base = {
        "elemento_id": camisa["id"],
        "cantidad": 2,
        "fecha": "2026-11-10",
        "motivo": "dotacion_ley",
        "dotacion_anio": 2026,
        "dotacion_numero": 3,
    }
    r = await cliente.post(f"{S}/entregas", json=base | {"colaborador_id": a["id"]}, headers=admin)
    assert r.status_code == 422  # falta la talla
    await post(cliente, f"{S}/entregas", base | {"colaborador_id": a["id"], "talla": "M"}, admin)
    r = await cliente.post(
        f"{S}/entregas", json=base | {"colaborador_id": b["id"], "talla": "L"}, headers=admin
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "no_elegible_dotacion"
    diciembre = (await cliente.get(f"{S}/dotacion", params=q | {"numero": 3}, headers=admin)).json()
    assert (diciembre["elegibles"], diciembre["entregados"]) == (1, 1)

    epp = await post(
        cliente,
        f"{S}/entregas",
        {
            "colaborador_id": b["id"],
            "elemento_id": guantes["id"],
            "cantidad": 1,
            "fecha": "2026-11-01",
            "motivo": "epp_inicial",
        },
        admin,
    )
    assert epp["proxima_reposicion"] == "2026-12-01" and epp["dotacion_anio"] is None
    r = await cliente.post(
        f"{S}/entregas",
        json={
            "colaborador_id": b["id"],
            "elemento_id": guantes["id"],
            "cantidad": 1,
            "fecha": "2026-11-01",
            "motivo": "dotacion_ley",
            "dotacion_anio": 2026,
            "dotacion_numero": 3,
        },
        headers=admin,
    )
    assert r.status_code == 422  # un EPP no es dotación de ley


async def test_bateria_psicosocial(cliente, admin):
    est = await estructura(cliente, admin)
    datos = {
        "empresa_id": est["empresa"],
        "anio": 2026,
        "proveedor": "Psicología Laboral S.A.S.",
        "psicologo": "Ana Ruiz",
        "licencia_sst": "LIC-12345",
        "fecha_aplicacion": "2026-03-15",
        "poblacion_objetivo": 50,
        "evaluados": 45,
        "nivel_riesgo_general": "alto",
    }
    r = await cliente.post(f"{S}/psicosocial", json=datos | {"evaluados": 60}, headers=admin)
    assert r.status_code == 422
    a = await post(cliente, f"{S}/psicosocial", datos, admin)
    assert a["proxima_aplicacion"] == "2027-03-15" and a["cobertura_pct"] == "90.00"
    medio = await post(cliente, f"{S}/psicosocial", datos | {"nivel_riesgo_general": "medio"}, admin)
    assert medio["proxima_aplicacion"] == "2028-03-15"

    r = await cliente.post(
        f"{S}/psicosocial/{a['id']}/resultados",
        json={"dominio": "Demandas del trabajo", "area_id": est["area"], "nivel_riesgo": "alto", "n": 3},
        headers=admin,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "grupo_insuficiente"
    a = await post(
        cliente,
        f"{S}/psicosocial/{a['id']}/resultados",
        {"dominio": "Demandas del trabajo", "area_id": est["area"], "nivel_riesgo": "alto", "n": 12},
        admin,
        200,
    )
    assert a["resultados"][0]["area_nombre"] == "Operaciones"
    a = await post(
        cliente,
        f"{S}/psicosocial/{a['id']}/actividades",
        {"descripcion": "Taller de manejo del tiempo", "responsable": "HSEQ", "fecha": "2026-05-10"},
        admin,
        200,
    )
    act = a["actividades"][0]
    r = await cliente.patch(f"{S}/actividades/{act['id']}", json={"estado": "cumplida"}, headers=admin)
    assert r.status_code == 422  # sin evidencia
    r = await cliente.patch(
        f"{S}/actividades/{act['id']}",
        json={"estado": "cumplida", "evidencia": "Acta y lista de asistencia"},
        headers=admin,
    )
    assert r.status_code == 204
    alertas = (await cliente.get(f"{S}/alertas", params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert alertas["proxima_bateria"] == "2028-03-15"
