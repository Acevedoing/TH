import json

from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

T = "/api/v1/tiempos"


async def _tipos(cliente, headers) -> dict[str, str]:
    return {t["codigo"]: t["id"] for t in (await cliente.get(f"{T}/tipos-novedad", headers=headers)).json()}


async def _base(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])  # indefinido desde 2026-08-01
    return est, c, await _tipos(cliente, admin)


def _novedad(c, tipo, inicio, fin, **extra):
    return {
        "colaborador_id": c["id"],
        "tipo_novedad_id": tipo,
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        **extra,
    }


# ---------- vacaciones y aprobación ----------


async def test_vacaciones_dias_habiles_reintegro_y_saldo(cliente, admin):
    _, c, tipos = await _base(cliente, admin)
    saldo = (
        await cliente.get(f"{T}/vacaciones/{c['id']}/saldo", params={"corte": "2027-07-31"}, headers=admin)
    ).json()
    assert saldo["causados"] == "15.00" and saldo["saldo_disponible"] == "15.00"

    # 2 al 13 de agosto de 2027: 10 días hábiles; el lunes 16 es festivo (Asunción), reintegro el 17.
    s = await post(cliente, f"{T}/novedades", _novedad(c, tipos["VAC"], "2027-08-02", "2027-08-13"), admin)
    assert (s["cantidad"], s["fecha_reintegro"], s["estado"]) == ("10.00", "2027-08-17", "pendiente")

    saldo = (
        await cliente.get(f"{T}/vacaciones/{c['id']}/saldo", params={"corte": "2027-08-02"}, headers=admin)
    ).json()
    assert saldo["pendientes"] == "10.00"

    r = await cliente.post(
        f"{T}/novedades", json=_novedad(c, tipos["VAC"], "2027-09-01", "2027-09-30"), headers=admin
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "saldo_insuficiente"


async def test_flujo_aprobacion_por_lider(cliente, admin):
    est = await estructura(cliente, admin)
    jefe = await colaborador(cliente, admin, est["empresa"])
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, jefe["id"])
    await contrato(cliente, admin, est, c["id"], jefe_inmediato_id=jefe["id"])
    tipos = await _tipos(cliente, admin)

    u_col = await crear_usuario(cliente, admin, "trabajador@empresa.com.co", [{"rol": "COLABORADOR"}])
    u_jefe = await crear_usuario(
        cliente, admin, "lider@empresa.com.co", [{"rol": "LIDER_PROCESO"}, {"rol": "COLABORADOR"}]
    )
    await cliente.patch(f"/api/v1/usuarios/{u_col['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    await cliente.patch(
        f"/api/v1/usuarios/{u_jefe['id']}", json={"colaborador_id": jefe["id"]}, headers=admin
    )
    trabajador = await iniciar_sesion(cliente, "trabajador@empresa.com.co", "ClaveSegura123")
    lider = await iniciar_sesion(cliente, "lider@empresa.com.co", "ClaveSegura123")

    s = await post(
        cliente,
        f"{T}/novedades",
        _novedad(c, tipos["LCM"], "2026-11-17", "2026-11-17", horas="3"),
        trabajador,
    )
    # El trabajador no puede pedir por otro.
    r = await cliente.post(
        f"{T}/novedades",
        json=_novedad(jefe, tipos["LCM"], "2026-11-17", "2026-11-17", horas="2"),
        headers=trabajador,
    )
    assert r.status_code == 403

    pendientes = (await cliente.get(f"{T}/novedades", params={"por_aprobar": True}, headers=lider)).json()
    assert [p["id"] for p in pendientes] == [s["id"]]
    assert (
        await cliente.post(f"{T}/novedades/{s['id']}/decision", json={"aprobar": True}, headers=trabajador)
    ).status_code == 403
    d = await post(
        cliente, f"{T}/novedades/{s['id']}/decision", {"aprobar": True, "comentario": "OK"}, lider, 200
    )
    assert d["estado"] == "aprobada"

    # El líder no aprueba lo propio.
    propia = await post(
        cliente, f"{T}/novedades", _novedad(jefe, tipos["LCM"], "2026-11-18", "2026-11-18", horas="2"), lider
    )
    r = await cliente.post(f"{T}/novedades/{propia['id']}/decision", json={"aprobar": True}, headers=lider)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "autoaprobacion"


async def test_topes_legales_y_solapamientos(cliente, admin):
    _, c, tipos = await _base(cliente, admin)
    # Luto: máximo 5 días hábiles (Ley 1280/2009). 17 al 24 de nov de 2026 = 6 hábiles.
    r = await cliente.post(
        f"{T}/novedades", json=_novedad(c, tipos["LLU"], "2026-11-17", "2026-11-24"), headers=admin
    )
    assert r.status_code == 422
    await post(cliente, f"{T}/novedades", _novedad(c, tipos["LLU"], "2026-11-17", "2026-11-23"), admin)
    r = await cliente.post(
        f"{T}/novedades", json=_novedad(c, tipos["LNR"], "2026-11-20", "2026-11-25"), headers=admin
    )
    assert r.status_code == 409
    # Maternidad: 18 semanas = 126 días calendario.
    await post(cliente, f"{T}/novedades", _novedad(c, tipos["LMA"], "2027-01-01", "2027-05-06"), admin)
    r = await cliente.post(
        f"{T}/novedades", json=_novedad(c, tipos["LMA"], "2027-06-01", "2027-10-05"), headers=admin
    )
    assert r.status_code == 422
    # Sin contrato que cubra las fechas.
    r = await cliente.post(
        f"{T}/novedades", json=_novedad(c, tipos["LNR"], "2026-07-01", "2026-07-02"), headers=admin
    )
    assert r.json()["error"]["codigo"] == "sin_contrato"


async def test_licencia_no_remunerada_descuenta_vacaciones(cliente, admin):
    _, c, tipos = await _base(cliente, admin)
    s = await post(cliente, f"{T}/novedades", _novedad(c, tipos["LNR"], "2026-09-01", "2026-09-30"), admin)
    await post(cliente, f"{T}/novedades/{s['id']}/decision", {"aprobar": True}, admin, 200)
    saldo = (
        await cliente.get(f"{T}/vacaciones/{c['id']}/saldo", params={"corte": "2027-07-31"}, headers=admin)
    ).json()
    assert (saldo["dias_no_computables"], saldo["causados"]) == (30, "13.75")


# ---------- incapacidades ----------


async def test_incapacidad_prorroga_y_diagnostico_reservado(cliente, admin):
    est, c, _ = await _base(cliente, admin)
    eps = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS Uno"}, admin
    )
    arl = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "ARL", "nit": "900000002", "nombre": "ARL Uno"}, admin
    )
    base = {
        "colaborador_id": c["id"],
        "origen": "comun",
        "tipo": "enfermedad_general",
        "diagnostico_cie10": "J06.9",
    }

    r = await cliente.post(
        f"{T}/incapacidades",
        json={**base, "fecha_inicio": "2026-11-02", "fecha_fin": "2026-11-11", "entidad_id": arl["id"]},
        headers=admin,
    )
    assert r.status_code == 422  # origen común se tramita ante la EPS

    i1 = await post(
        cliente,
        f"{T}/incapacidades",
        {**base, "fecha_inicio": "2026-11-02", "fecha_fin": "2026-11-11", "entidad_id": eps["id"]},
        admin,
    )
    assert [(t["pagador"], t["dias"]) for t in i1["tramos"]] == [("empleador", 2), ("eps", 8)]
    # Salario 2.500.000 * 66,67 % / 30 = 55.555,58 > SMLMV diario de prueba (50.000).
    assert i1["tramos"][1]["valor_diario"] == "55555.58"
    assert i1["diagnostico_cie10"] == "J06.9"

    i2 = await post(
        cliente,
        f"{T}/incapacidades",
        {**base, "fecha_inicio": "2026-11-12", "fecha_fin": "2026-11-15", "prorroga_de_id": i1["id"]},
        admin,
    )
    assert i2["dias_previos"] == 10 and i2["tramos"][0]["dia_desde"] == 11

    r = await cliente.post(
        f"{T}/incapacidades",
        json={**base, "fecha_inicio": "2026-11-14", "fecha_fin": "2026-11-16"},
        headers=admin,
    )
    assert r.status_code == 409

    # Un líder ve las fechas pero no el diagnóstico.
    u = await crear_usuario(cliente, admin, "lider2@empresa.com.co", [{"rol": "GERENCIA"}])
    gerencia = await iniciar_sesion(cliente, "lider2@empresa.com.co", "ClaveSegura123")
    lista = (await cliente.get(f"{T}/incapacidades", headers=gerencia)).json()
    assert len(lista) == 2 and all(x["diagnostico_cie10"] is None for x in lista)
    assert u


# ---------- horas ----------


async def test_horas_recargos_y_limites(cliente, admin):
    _, c, _ = await _base(cliente, admin)

    def horas(fecha, ini, fin, extra=True):
        return {
            "colaborador_id": c["id"],
            "fecha": fecha,
            "hora_inicio": ini,
            "hora_fin": fin,
            "es_extra": extra,
        }

    domingo = await post(cliente, f"{T}/horas", horas("2026-11-08", "18:00", "22:00", extra=False), admin)
    assert domingo["calculo"]["horas"] == {"RDD": "1.00", "RDN": "3.00"}
    assert domingo["calculo"]["porcentajes"] == {"RDD": "0.900000", "RDN": "1.250000"}

    r = await cliente.post(f"{T}/horas", json=horas("2026-11-09", "17:00", "20:00"), headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "limite_horas_extra"

    for dia in range(9, 15):  # lunes 9 a sábado 14: 2 h diarias = 12 h semanales
        await post(cliente, f"{T}/horas", horas(f"2026-11-{dia:02d}", "17:00", "19:00"), admin)
    r = await cliente.post(f"{T}/horas", json=horas("2026-11-15", "10:00", "11:00"), headers=admin)
    assert "semanales" in r.json()["error"]["detalle"][0]


# ---------- pre-nómina ----------


async def test_prenomina_consolida_cierra_y_exporta(cliente, admin):
    est, c, tipos = await _base(cliente, admin)
    s = await post(cliente, f"{T}/novedades", _novedad(c, tipos["LNR"], "2026-11-23", "2026-11-25"), admin)
    await post(cliente, f"{T}/novedades/{s['id']}/decision", {"aprobar": True}, admin, 200)
    await post(
        cliente,
        f"{T}/incapacidades",
        {
            "colaborador_id": c["id"],
            "origen": "comun",
            "tipo": "enfermedad_general",
            "fecha_inicio": "2026-11-02",
            "fecha_fin": "2026-11-06",
        },
        admin,
    )
    await post(
        cliente,
        f"{T}/horas",
        {
            "colaborador_id": c["id"],
            "fecha": "2026-11-10",
            "hora_inicio": "18:00",
            "hora_fin": "20:00",
            "es_extra": True,
        },
        admin,
    )

    corte = await post(
        cliente,
        f"{T}/prenomina/cortes",
        {"empresa_id": est["empresa"], "periodo_desde": "2026-11-01", "periodo_hasta": "2026-11-30"},
        admin,
    )
    items = (await cliente.get(f"{T}/prenomina/cortes/{corte['id']}/items", headers=admin)).json()
    conceptos = {i["concepto"]: i["cantidad"] for i in items}
    assert conceptos == {"LNR": "3", "INC_EMPLEADOR": "2", "INC_EPS": "3", "HED": "1.00", "HEN": "1.00"}

    r = await cliente.get(
        f"{T}/prenomina/cortes/{corte['id']}/exportar", params={"formato": "csv"}, headers=admin
    )
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert (
        r.content.decode("utf-8-sig").splitlines()[0]
        == "documento;nombre;centro_costo;concepto;cantidad;unidad;detalle"
    )
    r = await cliente.get(
        f"{T}/prenomina/cortes/{corte['id']}/exportar", params={"formato": "json"}, headers=admin
    )
    assert len(json.loads(r.content)["items"]) == 5
    r = await cliente.get(
        f"{T}/prenomina/cortes/{corte['id']}/exportar", params={"formato": "xlsx"}, headers=admin
    )
    assert r.content[:2] == b"PK"

    await post(cliente, f"{T}/prenomina/cortes/{corte['id']}/cerrar", {}, admin, 200)
    # Una novedad aprobada después del cierre no altera la fotografía.
    s2 = await post(cliente, f"{T}/novedades", _novedad(c, tipos["LNR"], "2026-11-27", "2026-11-27"), admin)
    await post(cliente, f"{T}/novedades/{s2['id']}/decision", {"aprobar": True}, admin, 200)
    assert len((await cliente.get(f"{T}/prenomina/cortes/{corte['id']}/items", headers=admin)).json()) == 5
    await post(cliente, f"{T}/prenomina/cortes/{corte['id']}/cerrar", {}, admin, 422)
    await post(
        cliente,
        f"{T}/prenomina/cortes",
        {"empresa_id": est["empresa"], "periodo_desde": "2026-11-15", "periodo_hasta": "2026-12-15"},
        admin,
        409,
    )
