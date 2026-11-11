from datetime import UTC, date, datetime, timedelta

from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

D = "/api/v1/desempeno"


async def _persona(cliente, admin, est, email, jefe=None, roles=("COLABORADOR",), **extra):
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"], jefe_inmediato_id=jefe["id"] if jefe else None, **extra)
    u = await crear_usuario(cliente, admin, email, [{"rol": r} for r in roles])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    return c, k, await iniciar_sesion(cliente, email, "ClaveSegura123")


async def _competencias(cliente, admin, est):
    ids = []
    for nombre in ("Orientación a resultados", "Trabajo en equipo"):
        comp = await post(
            cliente, f"{D}/competencias", {"empresa_id": est["empresa"], "nombre": nombre}, admin
        )
        r = await cliente.post(
            f"{D}/competencias-cargo",
            json={"cargo_id": est["cargo"], "competencia_id": comp["id"], "nivel_esperado": 4},
            headers=admin,
        )
        assert r.status_code == 204, r.text
        ids.append(comp["id"])
    return ids


async def _calificar(cliente, token, evaluado_nombre, notas):
    mias = (await cliente.get(f"{D}/mis-evaluaciones", headers=token)).json()
    fila = next(m for m in mias if m["evaluado_nombre"].startswith(evaluado_nombre))
    cuerpo = {
        "calificaciones": [
            {"competencia_id": c["id"], "puntaje": n}
            for c, n in zip(fila["competencias"], notas, strict=False)
        ]
    }
    return await cliente.post(f"{D}/calificar/{fila['fila_id']}", json=cuerpo, headers=token)


async def test_evaluacion_360_objetivos_brechas_y_formacion(cliente, admin):
    est = await estructura(cliente, admin)
    j, _, tj = await _persona(
        cliente, admin, est, "jefe@empresa.com.co", roles=("LIDER_PROCESO", "COLABORADOR")
    )
    a, _, ta = await _persona(cliente, admin, est, "a@empresa.com.co", jefe=j)
    b, _, tb = await _persona(cliente, admin, est, "b@empresa.com.co", jefe=j)
    await _persona(cliente, admin, est, "c@empresa.com.co", jefe=j)
    await _persona(cliente, admin, est, "d@empresa.com.co", jefe=j)
    e, _, _ = await _persona(cliente, admin, est, "e@empresa.com.co", jefe=a)
    comp = await _competencias(cliente, admin, est)

    r = await cliente.post(
        f"{D}/ciclos",
        json={"empresa_id": est["empresa"], "nombre": "Evaluación 2026", "tipo": "anual", "metodologia": "360",
              "desde": "2026-01-01", "hasta": "2026-12-31", "peso_objetivos": 50, "peso_competencias": 60},
        headers=admin,
    )  # fmt: skip
    assert r.status_code == 422  # los pesos deben sumar 100
    ciclo = await post(
        cliente,
        f"{D}/ciclos",
        {"empresa_id": est["empresa"], "nombre": "Evaluación 2026", "tipo": "anual", "metodologia": "360",
         "desde": "2026-01-01", "hasta": "2026-12-31"},
        admin,
    )  # fmt: skip
    lanzado = await post(cliente, f"{D}/ciclos/{ciclo['id']}/lanzar", {}, admin, 200)
    assert lanzado["evaluaciones"] == 5
    assert [o["motivo"] for o in lanzado["omitidos"]] == ["Sin jefe inmediato activo en el contrato"]

    evaluaciones = (await cliente.get(f"{D}/ciclos/{ciclo['id']}/evaluaciones", headers=admin)).json()
    ev_a = next(x for x in evaluaciones if x["evaluado_id"] == a["id"])
    assert ev_a["evaluadores_total"] == 6  # jefe, auto, 3 pares y su colaborador

    # El jefe define objetivos (pesos = 100) y registra el cumplimiento.
    r = await cliente.put(
        f"{D}/evaluaciones/{ev_a['id']}/objetivos",
        json={
            "objetivos": [
                {
                    "descripcion": "Reducir reprocesos",
                    "indicador": "% reprocesos",
                    "meta": "< 5 %",
                    "peso": 50,
                }
            ]
        },
        headers=tj,
    )
    assert r.status_code == 422
    r = await cliente.put(f"{D}/evaluaciones/{ev_a['id']}/objetivos", json={"objetivos": []}, headers=tb)
    assert r.status_code == 403  # un par no gestiona la evaluación
    det = (
        await cliente.put(
            f"{D}/evaluaciones/{ev_a['id']}/objetivos",
            json={"objetivos": [
                {"descripcion": "Reducir reprocesos", "indicador": "% reprocesos", "meta": "< 5 %", "peso": 60},
                {"descripcion": "Cerrar órdenes a tiempo", "indicador": "% a tiempo", "meta": "95 %", "peso": 40},
            ]},
            headers=tj,
        )
    ).json()  # fmt: skip
    obj = det["objetivos"]
    assert [o["peso"] for o in obj] == ["60.00", "40.00"]

    # Calificaciones: deben cubrir todas las competencias del cargo.
    mias = (await cliente.get(f"{D}/mis-evaluaciones", headers=tj)).json()
    assert len(mias) == 4 and {m["relacion"] for m in mias} == {"jefe"}
    fila = next(m for m in mias if m["evaluacion_id"] == ev_a["id"])
    r = await cliente.post(
        f"{D}/calificar/{fila['fila_id']}",
        json={"calificaciones": [{"competencia_id": comp[0], "puntaje": 3}]},
        headers=tj,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "competencias_incompletas"
    r = await cliente.post(
        f"{D}/calificar/{fila['fila_id']}",
        json={"calificaciones": [{"competencia_id": c, "puntaje": 3} for c in comp]},
        headers=tb,
    )
    assert r.status_code == 403  # la fila es del jefe
    notas = {comp[0]: 3, comp[1]: 5}
    r = await cliente.post(
        f"{D}/calificar/{fila['fila_id']}",
        json={"calificaciones": [{"competencia_id": c, "puntaje": n} for c, n in notas.items()]},
        headers=tj,
    )
    assert r.status_code == 204
    auto = next(
        m for m in (await cliente.get(f"{D}/mis-evaluaciones", headers=ta)).json() if m["relacion"] == "auto"
    )
    await cliente.post(
        f"{D}/calificar/{auto['fila_id']}",
        json={"calificaciones": [{"competencia_id": c, "puntaje": 5} for c in comp]},
        headers=ta,
    )

    # Consolidar: faltan pares y colaborador; el jefe no puede forzar, Talento Humano sí.
    r = await cliente.post(f"{D}/evaluaciones/{ev_a['id']}/consolidar", json={"forzar": True}, headers=tj)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "evaluadores_pendientes"
    r = await cliente.post(f"{D}/evaluaciones/{ev_a['id']}/consolidar", json={"forzar": True}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "objetivos_sin_resultado"
    for o, pct in zip(obj, ("100", "50"), strict=False):
        r = await cliente.patch(
            f"{D}/objetivos/{o['id']}", json={"resultado": "Medido", "cumplimiento_pct": pct}, headers=tj
        )
        assert r.status_code == 204
    det = await post(
        cliente,
        f"{D}/evaluaciones/{ev_a['id']}/consolidar",
        {"forzar": True, "retroalimentacion": "Buen año"},
        admin,
        200,
    )
    assert det["estado"] == "completada"
    niveles = {c["competencia_id"]: c for c in det["competencias"]}
    assert niveles[comp[0]]["nivel"] == "3.57" and niveles[comp[0]]["brecha"]  # (3×50 + 5×20) / 70
    assert (det["puntaje_competencias"], det["puntaje_objetivos"], det["puntaje_final"]) == (
        "85.70",
        "80.00",
        "83.42",
    )
    assert [b["competencia_id"] for b in det["brechas"]] == [comp[0]]
    pares = [x for x in det["evaluadores"] if x["relacion"] == "par"]
    assert len(pares) == 3 and all(x["evaluador_nombre"] is None for x in pares)

    # El evaluado ve su resultado consolidado; un compañero no.
    assert [x["id"] for x in (await cliente.get(f"{D}/mis-resultados", headers=ta)).json()] == [ev_a["id"]]
    assert (await cliente.get(f"{D}/evaluaciones/{ev_a['id']}", headers=ta)).status_code == 200
    assert (await cliente.get(f"{D}/evaluaciones/{ev_a['id']}", headers=tb)).status_code == 403

    # Brecha → curso → convocatoria en una sesión programada.
    curso = await post(
        cliente,
        "/api/v1/formacion/cursos",
        {"empresa_id": est["empresa"], "codigo": "OR-01", "nombre": "Gestión por resultados",
         "categoria": "blanda", "horas": "4"},
        admin,
    )  # fmt: skip
    inicio = datetime.now(UTC) + timedelta(days=10)
    sesion = await post(
        cliente,
        "/api/v1/formacion/sesiones",
        {"curso_id": curso["id"], "inicio": inicio.isoformat(), "fin": (inicio + timedelta(hours=4)).isoformat(),
         "lugar": "Sala 2", "facilitador": "Consultor"},
        admin,
    )  # fmt: skip
    brecha = det["brechas"][0]
    r = await cliente.post(
        f"{D}/brechas/{brecha['id']}/convocar", json={"sesion_id": sesion["id"]}, headers=admin
    )
    assert r.status_code == 422  # sin curso asignado
    r = await cliente.patch(
        f"{D}/brechas/{brecha['id']}",
        json={"curso_sugerido_id": curso["id"], "plan_accion": "Mentoría"},
        headers=admin,
    )
    assert r.status_code == 204
    r = await cliente.post(
        f"{D}/brechas/{brecha['id']}/convocar", json={"sesion_id": sesion["id"]}, headers=admin
    )
    assert r.status_code == 204
    mis_sesiones = (await cliente.get("/api/v1/formacion/mis-sesiones", headers=ta)).json()
    assert sesion["id"] in {x["sesion"]["id"] for x in mis_sesiones}

    # Calibración y cierre del ciclo (con evaluaciones pendientes no se cierra).
    cal = await post(
        cliente,
        f"{D}/evaluaciones/{ev_a['id']}/calibrar",
        {"puntaje_final": "80", "comentario": "Comité de calibración"},
        admin,
        200,
    )
    assert (
        cal["estado"] == "calibrada"
        and cal["puntaje_final"] == "80.00"
        and cal["puntaje_calculado"] == "83.42"
    )
    r = await cliente.post(f"{D}/ciclos/{ciclo['id']}/cerrar", headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "evaluaciones_pendientes"
    # Un colaborador sin permiso de gestión no ve los ciclos.
    assert (
        await cliente.get(f"{D}/ciclos", params={"empresa_id": est["empresa"]}, headers=ta)
    ).status_code == 403
    assert e["id"]


async def test_periodo_de_prueba(cliente, admin):
    est = await estructura(cliente, admin)
    hoy = date.today()
    j, _, tj = await _persona(
        cliente, admin, est, "jefe@empresa.com.co", roles=("LIDER_PROCESO", "COLABORADOR")
    )
    n, k, _ = await _persona(
        cliente,
        admin,
        est,
        "nuevo@empresa.com.co",
        jefe=j,
        fecha_inicio=(hoy - timedelta(days=50)).isoformat(),
    )
    await _competencias(cliente, admin, est)
    q = {"empresa_id": est["empresa"]}
    alertas = (await cliente.get(f"{D}/periodo-prueba/alertas", params=q, headers=admin)).json()
    assert [a["contrato_id"] for a in alertas] == [k["id"]]
    assert (
        alertas[0]["dias_restantes"] == 9 and alertas[0]["evaluacion_id"] is None
    )  # 60 días: termina el día 59

    ev = await post(cliente, f"{D}/periodo-prueba/{k['id']}", {}, admin)
    assert ev["tipo"] == "periodo_prueba" and ev["evaluadores_total"] == 1
    r = await cliente.post(f"{D}/periodo-prueba/{k['id']}", headers=admin)
    assert r.status_code == 409
    assert (await _calificar(cliente, tj, n["nombres"], [4, 4])).status_code == 204
    r = await cliente.post(f"{D}/evaluaciones/{ev['id']}/consolidar", json={}, headers=tj)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "falta_decision"
    det = await post(cliente, f"{D}/evaluaciones/{ev['id']}/consolidar", {"decision": "continuar"}, tj, 200)
    assert det["puntaje_final"] == "80.00" and det["brechas"] == []
    lista = (await cliente.get(f"{D}/periodo-prueba", params=q, headers=admin)).json()
    assert lista[0]["decision"] == "continuar" and lista[0]["estado"] == "completada"
    assert (await cliente.get(f"{D}/periodo-prueba/alertas", params=q, headers=admin)).json() == []
