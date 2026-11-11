from tests.sprint1 import colaborador, contrato, estructura, post

B = "/api/v1/bienestar"


async def _equipo(cliente, admin, n=6):
    est = await estructura(cliente, admin)
    personas = []
    for i in range(n):
        c = await colaborador(cliente, admin, est["empresa"])
        extra = {"modalidad": "trabajo_en_casa"} if i == 0 else {}
        await contrato(cliente, admin, est, c["id"], **extra)
        personas.append(c)
    return est, personas


async def test_plan_actividades_asistencia_y_satisfaccion(cliente, admin):
    est, personas = await _equipo(cliente, admin)
    plan = await post(
        cliente,
        f"{B}/planes",
        {"empresa_id": est["empresa"], "anio": 2026, "presupuesto_total": "5000000"},
        admin,
    )
    r = await cliente.post(
        f"{B}/planes",
        json={"empresa_id": est["empresa"], "anio": 2026, "presupuesto_total": "1"},
        headers=admin,
    )
    assert r.status_code == 409

    base = {"plan_id": plan["id"], "tipo": "integracion_familiar", "presupuesto": "1000000"}
    r = await cliente.post(
        f"{B}/actividades",
        json=base | {"nombre": "Día de la familia", "fecha_programada": "2027-01-10"},
        headers=admin,
    )
    assert r.status_code == 422  # fuera del año del plan
    fiesta = await post(
        cliente,
        f"{B}/actividades",
        base
        | {
            "nombre": "Día de la familia",
            "fecha_programada": "2026-09-12",
            "incluye_familia": True,
            "aliado": "Caja",
        },
        admin,
    )
    pausa = await post(
        cliente,
        f"{B}/actividades",
        base
        | {
            "nombre": "Pausa saludable",
            "tipo": "salud",
            "fecha_programada": "2026-09-20",
            "presupuesto": "200000",
        },
        admin,
    )

    ids = [p["id"] for p in personas]
    asist = await post(
        cliente,
        f"{B}/actividades/{fiesta['id']}/asistentes",
        {"colaborador_ids": ids, "acompanantes": 2},
        admin,
        200,
    )
    assert len(asist) == 6
    r = await cliente.post(
        f"{B}/actividades/{pausa['id']}/asistentes",
        json={"colaborador_ids": ids[:3], "acompanantes": 1},
        headers=admin,
    )
    assert r.status_code == 422  # sin familia no admite acompañantes
    await post(cliente, f"{B}/actividades/{pausa['id']}/asistentes", {"colaborador_ids": ids[:3]}, admin, 200)

    r = await cliente.patch(f"{B}/actividades/{fiesta['id']}", json={"estado": "realizada"}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "falta_costo"
    hecha = await cliente.patch(
        f"{B}/actividades/{fiesta['id']}", json={"estado": "realizada", "costo_real": "850000"}, headers=admin
    )
    assert hecha.json()["asistentes"] == 6 and hecha.json()["acompanantes"] == 12
    await cliente.patch(
        f"{B}/actividades/{pausa['id']}", json={"estado": "realizada", "costo_real": "150000"}, headers=admin
    )

    [p] = (await cliente.get(f"{B}/planes", params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert (p["presupuesto_programado"], p["costo_ejecutado"]) == ("1200000.00", "1000000.00")
    assert (p["realizadas"], p["participaciones"], p["cobertura_pct"]) == (2, 9, "100.00")

    # Satisfacción anónima: necesita al menos 5 asistentes.
    r = await cliente.post(f"{B}/actividades/{pausa['id']}/satisfaccion", json={}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "poblacion_insuficiente"
    con = await post(cliente, f"{B}/actividades/{fiesta['id']}/satisfaccion", {"dias": 5}, admin, 200)
    assert con["aplicacion_encuesta_id"]
    r = await cliente.post(f"{B}/actividades/{fiesta['id']}/satisfaccion", json={}, headers=admin)
    assert r.status_code == 409
    apl = (
        await cliente.get(
            "/api/v1/encuestas/aplicaciones", params={"empresa_id": est["empresa"]}, headers=admin
        )
    ).json()
    assert any(a["id"] == con["aplicacion_encuesta_id"] and a["anonima"] and a["invitados"] == 6 for a in apl)


async def test_beneficios_y_prenomina(cliente, admin):
    est, personas = await _equipo(cliente, admin, 2)
    en_casa, presencial = personas
    r = await cliente.post(
        f"{B}/beneficios",
        json={
            "empresa_id": est["empresa"],
            "nombre": "Conectividad",
            "tipo": "auxilio_conectividad",
            "constituye_salario": True,
        },
        headers=admin,
    )
    assert r.status_code == 422  # el auxilio de conectividad no es salario
    conectividad = await post(
        cliente,
        f"{B}/beneficios",
        {
            "empresa_id": est["empresa"],
            "nombre": "Auxilio de conectividad",
            "tipo": "auxilio_conectividad",
            "valor": "100000",
        },
        admin,
    )
    bono = await post(
        cliente,
        f"{B}/beneficios",
        {
            "empresa_id": est["empresa"],
            "nombre": "Bono por resultados",
            "tipo": "auxilio_extralegal",
            "constituye_salario": True,
        },
        admin,
    )
    dia = await post(
        cliente,
        f"{B}/beneficios",
        {"empresa_id": est["empresa"], "nombre": "Día de cumpleaños", "tipo": "dia_libre"},
        admin,
    )

    base = {"fecha": "2026-09-15", "motivo": "Septiembre", "genera_novedad_prenomina": True}
    r = await cliente.post(
        f"{B}/otorgados",
        json=base | {"beneficio_id": conectividad["id"], "colaborador_id": presencial["id"]},
        headers=admin,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "modalidad_no_aplica"
    aux = await post(
        cliente,
        f"{B}/otorgados",
        base | {"beneficio_id": conectividad["id"], "colaborador_id": en_casa["id"]},
        admin,
    )
    assert aux["valor"] == "100000.00" and not aux["constituye_salario"]
    r = await cliente.post(
        f"{B}/otorgados",
        json=base | {"beneficio_id": bono["id"], "colaborador_id": presencial["id"]},
        headers=admin,
    )
    assert r.status_code == 422  # a prenómina solo con valor
    await post(
        cliente,
        f"{B}/otorgados",
        base | {"beneficio_id": bono["id"], "colaborador_id": presencial["id"], "valor": "300000"},
        admin,
    )
    anulado = await post(
        cliente,
        f"{B}/otorgados",
        base | {"beneficio_id": bono["id"], "colaborador_id": presencial["id"], "valor": "999"},
        admin,
    )
    await cliente.post(f"{B}/otorgados/{anulado['id']}/anular", headers=admin)
    await post(
        cliente,
        f"{B}/otorgados",
        {
            "beneficio_id": dia["id"],
            "colaborador_id": en_casa["id"],
            "fecha": "2026-09-20",
            "motivo": "Cumpleaños",
        },
        admin,
    )

    corte = await post(
        cliente,
        "/api/v1/tiempos/prenomina/cortes",
        {"empresa_id": est["empresa"], "periodo_desde": "2026-09-01", "periodo_hasta": "2026-09-30"},
        admin,
    )
    items = (await cliente.get(f"/api/v1/tiempos/prenomina/cortes/{corte['id']}/items", headers=admin)).json()
    beneficios = sorted(
        (i["concepto"], i["cantidad"]) for i in items if i["concepto"].startswith(("AUX_", "BENEF_"))
    )
    assert beneficios == [("AUX_CONECTIVIDAD", "100000.00"), ("BENEF_SALARIAL", "300000.00")]
    otorgados = (
        await cliente.get(
            f"{B}/otorgados", params={"empresa_id": est["empresa"], "anio": 2026}, headers=admin
        )
    ).json()
    assert len(otorgados) == 4 and sum(o["anulado"] for o in otorgados) == 1
