from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

T = "/api/v1/tiempos"


async def _equipo(cliente, admin):
    est = await estructura(cliente, admin)
    jefe = await colaborador(cliente, admin, est["empresa"])
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, jefe["id"])
    await contrato(cliente, admin, est, c["id"], jefe_inmediato_id=jefe["id"])
    tokens = {}
    for email, persona, roles in (
        ("trabajador@empresa.com.co", c, ["COLABORADOR"]),
        ("lider@empresa.com.co", jefe, ["LIDER_PROCESO", "COLABORADOR"]),
    ):
        u = await crear_usuario(cliente, admin, email, [{"rol": r} for r in roles])
        await cliente.patch(
            f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": persona["id"]}, headers=admin
        )
        tokens[email.split("@")[0]] = await iniciar_sesion(cliente, email, "ClaveSegura123")
    tipos = {t["codigo"]: t["id"] for t in (await cliente.get(f"{T}/tipos-novedad", headers=admin)).json()}
    return est, jefe, c, tokens["trabajador"], tokens["lider"], tipos


async def test_bandeja_de_pendientes_y_calendario(cliente, admin):
    est, jefe, c, trabajador, lider, tipos = await _equipo(cliente, admin)
    s = await post(
        cliente,
        f"{T}/novedades",
        {
            "colaborador_id": c["id"],
            "tipo_novedad_id": tipos["LCM"],
            "fecha_inicio": "2026-11-17",
            "fecha_fin": "2026-11-17",
            "horas": "3",
        },
        trabajador,
    )

    # El líder ve la aprobación con acciones en línea; el trabajador no.
    del_lider = (await cliente.get("/api/v1/inicio/pendientes", headers=lider)).json()
    aprobar = [p for p in del_lider if p["tipo"] == "aprobar_novedad"]
    assert [p["id"] for p in aprobar] == [s["id"]] and aprobar[0]["acciones"] == ["aprobar", "rechazar"]
    assert aprobar[0]["grupo"] == "Aprobaciones" and aprobar[0]["enlace"] == "/novedades"
    del_trabajador = (await cliente.get("/api/v1/inicio/pendientes", headers=trabajador)).json()
    assert not any(p["tipo"] == "aprobar_novedad" for p in del_trabajador)
    # Las encuestas de ingreso programadas por el contrato también llegan a la bandeja.
    assert all(p["grupo"] == "Para mí" for p in del_trabajador)

    await post(cliente, f"{T}/novedades/{s['id']}/decision", {"aprobar": True}, lider, 200)
    assert not any(
        p["tipo"] == "aprobar_novedad"
        for p in (await cliente.get("/api/v1/inicio/pendientes", headers=lider)).json()
    )

    # Calendario: el líder ve a su equipo; la incapacidad no revela el motivo.
    eps = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS Uno"}, admin
    )
    await post(
        cliente,
        f"{T}/incapacidades",
        {"colaborador_id": c["id"], "origen": "comun", "tipo": "enfermedad_general", "diagnostico_cie10": "J06.9",
         "fecha_inicio": "2026-11-18", "fecha_fin": "2026-11-20", "entidad_id": eps["id"]},
        admin,
    )  # fmt: skip
    q = {"desde": "2026-11-16", "hasta": "2026-11-22"}
    ausencias = (await cliente.get(f"{T}/ausencias", params=q, headers=lider)).json()
    permiso, incapacidad = ausencias  # ordenadas por fecha de inicio
    assert (permiso["clase"], permiso["pendiente"], permiso["desde"]) == ("permiso", False, "2026-11-17")
    assert (incapacidad["clase"], incapacidad["nombre"], incapacidad["desde"]) == (
        "no_disponible",
        "No disponible",
        "2026-11-18",
    )
    assert all("J06" not in str(a) for a in ausencias)
    # El trabajador solo se ve a sí mismo (alcance propio).
    propias = (await cliente.get(f"{T}/ausencias", params=q, headers=trabajador)).json()
    assert {a["colaborador_id"] for a in propias} == {c["id"]}
    r = await cliente.get(
        f"{T}/ausencias", params={"desde": "2026-01-01", "hasta": "2026-12-31"}, headers=lider
    )
    assert r.status_code == 422  # rango máximo de dos meses
    # Festivos del calendario: los ve quien ve ausencias, sin permiso sobre los parámetros legales.
    diciembre = {"desde": "2026-12-01", "hasta": "2026-12-31"}
    festivos = (await cliente.get(f"{T}/festivos", params=diciembre, headers=trabajador)).json()
    assert [f["fecha"] for f in festivos] == ["2026-12-08", "2026-12-25"] and festivos[1]["nombre"]
    assert (await cliente.get("/api/v1/parametros/festivos?anio=2026", headers=trabajador)).status_code == 403
    assert jefe["id"]


async def test_certificado_laboral_autoservicio(cliente, admin):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    cert = await post(
        cliente,
        f"/api/v1/colaboradores/{c['id']}/certificados-laborales",
        {"dirigido_a": "Banco Ejemplo"},
        trabajador,
    )
    assert cert["incluye_salario"] and len(cert["codigo"]) == 14
    pdf = await cliente.get(
        f"/api/v1/colaboradores/certificados-laborales/{cert['id']}/pdf", headers=trabajador
    )
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    # Verificación pública: sin sesión, documento enmascarado, salario para que la entidad lo confirme.
    v = (await cliente.get(f"/api/v1/publico/certificados-laborales/{cert['codigo'].lower()}")).json()
    assert v["valido"] and v["documento"].startswith("CC ****") and v["salario"] == "2500000.00"
    assert v["cargo"] == "Técnico" and v["vinculado_hasta"] is None
    assert (await cliente.get("/api/v1/publico/certificados-laborales/NOEX-ISTE-0000")).json() == {
        "valido": False, "titular": None, "documento": None, "empresa": None, "cargo": None,
        "vinculado_desde": None, "vinculado_hasta": None, "salario": None, "emitido_el": None,
    }  # fmt: skip

    # Sin salario, a petición; nadie expide el certificado de otro sin permiso de gestión.
    sin = await post(
        cliente,
        f"/api/v1/colaboradores/{c['id']}/certificados-laborales",
        {"incluye_salario": False},
        trabajador,
    )
    assert (await cliente.get(f"/api/v1/publico/certificados-laborales/{sin['codigo']}")).json()[
        "salario"
    ] is None
    r = await cliente.post(
        f"/api/v1/colaboradores/{jefe['id']}/certificados-laborales", json={}, headers=trabajador
    )
    assert r.status_code == 403
    r = await cliente.get(f"/api/v1/colaboradores/certificados-laborales/{cert['id']}/pdf", headers=lider)
    assert r.status_code == 403
    assert (
        len(
            (
                await cliente.get(f"/api/v1/colaboradores/{c['id']}/certificados-laborales", headers=admin)
            ).json()
        )
        == 2
    )

    # Retirado: certifica el tiempo laborado hasta la terminación.
    otro = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, otro["id"])
    await post(
        cliente,
        f"/api/v1/contratos/{k['id']}/terminar",
        {"fecha": "2026-09-30", "causal": "renuncia"},
        admin,
        200,
    )
    r = await post(cliente, f"/api/v1/colaboradores/{otro['id']}/certificados-laborales", {}, admin)
    v = (await cliente.get(f"/api/v1/publico/certificados-laborales/{r['codigo']}")).json()
    assert v["vinculado_hasta"] == "2026-09-30"


async def test_configuracion_guiada(cliente, admin):
    est = await estructura(cliente, admin)
    estado = (
        await cliente.get(
            "/api/v1/inicio/configuracion", params={"empresa_id": est["empresa"]}, headers=admin
        )
    ).json()
    pasos = {p["clave"]: p["hecho"] for p in estado["pasos"]}
    assert pasos["estructura"] and pasos["smlmv"]  # la estructura de prueba registra el SMLMV del año
    assert not pasos["colaboradores"] and not pasos["comites"]
    assert estado["total"] == 7 and estado["completos"] == sum(pasos.values())
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    estado = (
        await cliente.get(
            "/api/v1/inicio/configuracion", params={"empresa_id": est["empresa"]}, headers=admin
        )
    ).json()
    assert {p["clave"]: p["hecho"] for p in estado["pasos"]}["colaboradores"]
