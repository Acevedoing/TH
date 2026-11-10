from tests.sprint1 import colaborador, contrato, estructura, post

C = "/api/v1/contratos"


async def test_crear_indefinido_por_defecto_activa_colaborador(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])
    assert k["tipo"] == "indefinido" and k["numero"] == "CT-2026-00001" and k["estado"] == "vigente"
    assert k["colaborador_nombre"] == f"{c['nombres']} {c['apellidos']}"
    col = (await cliente.get(f"/api/v1/colaboradores/{c['id']}", headers=admin)).json()
    assert col["estado"] == "activo" and col["fecha_ingreso_empresa"] == "2026-08-01"
    # Un solo contrato vigente por colaborador.
    await contrato(cliente, admin, est, c["id"], esperado=409)


async def test_validaciones_normativas(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    r = await contrato(cliente, admin, est, c["id"], esperado=422, salario="1000000", periodo_prueba_dias=90)
    assert r["error"]["codigo"] == "contrato_invalido"
    assert len(r["error"]["detalle"]) == 2


async def test_sin_smlmv_del_anio_no_se_contrata(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    r = await contrato(cliente, admin, est, c["id"], esperado=422, fecha_inicio="2027-01-10")
    assert r["error"]["codigo"] == "smlmv_no_registrado"


async def test_fijo_preaviso_alertas_y_terminacion(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente, admin, est, c["id"], tipo="fijo", fecha_fin_pactada="2026-12-31", periodo_prueba_dias=30
    )

    alertas = (
        await cliente.get(f"{C}/alertas", params={"hoy": "2026-11-20", "dias": 45}, headers=admin)
    ).json()
    assert len(alertas) == 1
    assert alertas[0]["fecha_limite_preaviso"] == "2026-12-01"
    assert alertas[0]["accion_sugerida"].startswith("Decidir y notificar preaviso")

    # Sin preaviso no se puede terminar por vencimiento.
    r = await cliente.post(
        f"{C}/{k['id']}/terminar", json={"fecha": "2026-12-31", "causal": "vencimiento_plazo"}, headers=admin
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "sin_preaviso"

    await post(cliente, f"{C}/{k['id']}/preaviso", {"fecha_notificacion": "2026-11-25"}, admin, 200)
    terminado = await post(
        cliente, f"{C}/{k['id']}/terminar", {"fecha": "2026-12-31", "causal": "vencimiento_plazo"}, admin, 200
    )
    assert terminado["estado"] == "terminado"
    assert terminado["terminacion"]["clasificacion"] == "involuntaria"
    col = (await cliente.get(f"/api/v1/colaboradores/{c['id']}", headers=admin)).json()
    assert col["estado"] == "retirado" and col["fecha_retiro_empresa"] == "2026-12-31"


async def test_prorroga_pactada_y_automatica(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente, admin, est, c["id"], tipo="fijo", fecha_fin_pactada="2026-10-31", periodo_prueba_dias=18
    )  # 3 meses
    await post(
        cliente, f"{C}/{k['id']}/prorrogas", {"fecha_fin": "2027-03-31"}, admin, 422
    )  # > término inicial
    k = await post(cliente, f"{C}/{k['id']}/prorrogas", {"fecha_fin": "2027-01-31"}, admin, 200)
    assert k["fecha_fin_vigente"] == "2027-01-31" and k["prorrogas"][0]["origen"] == "pactada"

    # Vence sin preaviso: prórroga automática por un periodo igual (3 meses).
    k = await post(cliente, f"{C}/{k['id']}/procesar-vencimiento?hoy=2027-02-01", {}, admin, 200)
    assert k["prorrogas"][-1] == {
        "numero": 2,
        "fecha_inicio": "2027-02-01",
        "fecha_fin": "2027-04-30",
        "origen": "automatica",
    }


async def test_fijo_que_supera_tope_pasa_a_indefinido(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente, admin, est, c["id"], tipo="fijo", fecha_fin_pactada="2029-07-31", periodo_prueba_dias=60
    )
    k = await post(cliente, f"{C}/{k['id']}/procesar-vencimiento?hoy=2029-08-01", {}, admin, 200)
    assert k["tipo"] == "indefinido" and k["fecha_fin_vigente"] is None
    otrosies = (await cliente.get(f"{C}/{k['id']}/otrosies", headers=admin)).json()
    assert "indefinido" in otrosies[0]["descripcion"]


async def test_otrosi_valida_y_registra_cambios(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])
    url = f"{C}/{k['id']}/otrosies"
    await post(
        cliente,
        url,
        {"vigente_desde": "2026-09-01", "descripcion": "Reducción", "salario": "1000"},
        admin,
        422,
    )
    o = await post(
        cliente,
        url,
        {
            "vigente_desde": "2026-09-01",
            "descripcion": "Ajuste salarial",
            "salario": "2800000",
            "modalidad": "hibrido",
        },
        admin,
    )
    assert o["valor_anterior"] == {"salario": "2500000.00", "modalidad": "presencial"}
    actual = (await cliente.get(f"{C}/{k['id']}", headers=admin)).json()
    assert actual["salario"] == "2800000.00" and actual["modalidad"] == "hibrido"


async def test_obra_labor_y_causales_por_tipo(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"], esperado=422, tipo="obra_labor", descripcion_obra="Obra")
    k = await contrato(
        cliente,
        admin,
        est,
        c["id"],
        tipo="obra_labor",
        descripcion_obra="Montaje eléctrico de la planta de tratamiento sur",
    )
    r = await cliente.post(
        f"{C}/{k['id']}/terminar", json={"fecha": "2026-09-01", "causal": "vencimiento_plazo"}, headers=admin
    )
    assert r.status_code == 422
    r = await cliente.post(
        f"{C}/{k['id']}/terminar", json={"fecha": "2026-11-30", "causal": "periodo_prueba"}, headers=admin
    )
    assert r.status_code == 422  # fuera del periodo de prueba
    k = await post(
        cliente, f"{C}/{k['id']}/terminar", {"fecha": "2026-11-30", "causal": "fin_obra"}, admin, 200
    )
    assert k["terminacion"]["causal"] == "fin_obra"


async def test_cuota_sena(cliente, admin):
    est = await estructura(cliente, admin)
    for _ in range(16):
        c = await colaborador(cliente, admin, est["empresa"])
        await contrato(cliente, admin, est, c["id"])
    r = (
        await cliente.get(
            f"{C}/cuota-sena", params={"empresa_id": est["empresa"], "fecha": "2026-09-01"}, headers=admin
        )
    ).json()
    assert r["trabajadores_base"] == 16 and r["aprendices_requeridos"] == 1 and r["faltantes"] == 1


async def test_fijo_anterior_a_ley_2466_no_rompe_alertas(cliente, admin):
    """El tope de 4 años rige desde 25-jun-2025: un contrato anterior no tiene ese parámetro."""
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente, admin, est, c["id"], tipo="fijo", fecha_inicio="2025-03-01",
        fecha_fin_pactada="2025-12-31", periodo_prueba_dias=30, salario="2000000",
    )  # fmt: skip
    alertas = (
        await cliente.get(f"{C}/alertas", params={"hoy": "2025-12-01", "dias": 45}, headers=admin)
    ).json()
    assert alertas[0]["sin_preaviso_pasaria_a_indefinido"] is False
    assert "régimen de transición" in alertas[0]["accion_sugerida"]
    r = await cliente.post(f"{C}/{k['id']}/prorrogas", json={"fecha_fin": "2026-09-30"}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "regimen_transicion_sin_definir"
