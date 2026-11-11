from datetime import date
from decimal import Decimal

from app.modules.ciclo_vida.analitica import Vinculo, indice_rotacion, resumen_anual
from app.reglas_legales.festivos import sumar_dias_habiles
from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

CV = "/api/v1/ciclo-vida"
C = "/api/v1/contratos"
E = "/api/v1/encuestas"


# ---------- funciones puras ----------


def test_sumar_dias_habiles():
    festivos = {date(2026, 12, 8)}
    # Martes 1-dic + 5 hábiles, saltando el fin de semana y el festivo del 8-dic.
    assert sumar_dias_habiles(date(2026, 12, 1), 5, festivos) == date(2026, 12, 9)
    assert sumar_dias_habiles(date(2026, 12, 1), 0, festivos) == date(2026, 12, 1)
    assert sumar_dias_habiles(date(2026, 12, 4), 1, set(), sabado_habil=True) == date(2026, 12, 5)


def test_indice_de_rotacion():
    assert indice_rotacion(1, 5, 4) == Decimal("22.22")
    assert indice_rotacion(0, 0, 0) is None
    vinculos = [Vinculo(i, date(2026, 1, 1), None, area="A") for i in range(4)] + [
        Vinculo(10, date(2026, 1, 1), date(2026, 3, 10), "voluntaria", "renuncia", "A"),
        # Recontratado al día siguiente: no cuenta como retiro.
        Vinculo(11, date(2026, 1, 1), date(2026, 3, 31), "involuntaria", "vencimiento_plazo", "B"),
        Vinculo(11, date(2026, 4, 1), None, area="B"),
    ]
    r = resumen_anual(vinculos, 2026, hasta=date(2026, 4, 30))
    assert len(r.meses) == 4
    marzo = r.meses[2]
    assert (marzo.planta_inicio, marzo.planta_fin, marzo.retiros, marzo.voluntarios) == (6, 5, 1, 1)
    assert marzo.ir == Decimal("18.18")
    assert r.anual.retiros == 1 and r.por_causal == {"renuncia": 1}
    assert r.por_antiguedad == {"menos de 1 año": 1} and r.retiro_temprano_pct == Decimal("100.00")
    assert {a.etiqueta: a.retiros for a in r.por_area} == {"A": 1, "B": 0}


# ---------- integración ----------


async def _procesos(cliente, admin, empresa, **filtros):
    r = await cliente.get(f"{CV}/procesos", params={"empresa_id": empresa, **filtros}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


async def test_onboarding_automatico_con_encuestas(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])

    [p] = await _procesos(cliente, admin, est["empresa"])
    assert p["tipo"] == "onboarding" and p["contrato_numero"] == k["numero"] and p["avance"] == 0
    d = (await cliente.get(f"{CV}/procesos/{p['id']}", headers=admin)).json()
    assert len(d["tareas"]) == 9 and d["paz_salvos"] == []
    assert [e["nombre"] for e in d["encuestas"]] == ["Onboarding — 30 días", "Onboarding — 90 días"]
    assert d["encuestas"][0]["desde"] == "2026-08-31"

    # Cerrar exige las tareas obligatorias; una obligatoria "no aplica" exige justificación.
    r = await cliente.post(f"{CV}/procesos/{p['id']}/cerrar", headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "proceso_con_pendientes"
    obligatoria = next(t for t in d["tareas"] if t["obligatoria"])
    r = await cliente.patch(f"{CV}/tareas/{obligatoria['id']}", json={"estado": "no_aplica"}, headers=admin)
    assert r.status_code == 422
    for t in d["tareas"]:
        r = await cliente.patch(f"{CV}/tareas/{t['id']}", json={"estado": "completada"}, headers=admin)
        assert r.status_code == 204, r.text
    cerrado = await post(cliente, f"{CV}/procesos/{p['id']}/cerrar", {}, admin, 200)
    assert cerrado["estado"] == "cerrado" and cerrado["avance"] == 100
    assert cerrado["tareas"][0]["completada_por_nombre"]


async def test_plantilla_por_cargo(cliente, admin):
    est = await estructura(cliente, admin)
    await post(
        cliente,
        f"{CV}/plantillas",
        {
            "empresa_id": est["empresa"],
            "tipo": "onboarding",
            "cargo_id": est["cargo"],
            "nombre": "Ingreso de técnicos",
            "tareas": [
                {"nombre": "Curso de alturas", "area_responsable": "HSEQ", "dias_desde_evento": 2},
                {"nombre": "Entrega de herramientas", "area_responsable": "ALMACEN"},
            ],
        },
        admin,
    )
    r = await cliente.post(
        f"{CV}/plantillas",
        json={
            "empresa_id": est["empresa"],
            "tipo": "onboarding",
            "cargo_id": est["cargo"],
            "nombre": "Duplicada",
            "tareas": [{"nombre": "Algo", "area_responsable": "TH"}],
        },
        headers=admin,
    )
    assert r.status_code == 409
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"], fecha_inicio="2026-09-04")  # viernes
    [p] = await _procesos(cliente, admin, est["empresa"])
    d = (await cliente.get(f"{CV}/procesos/{p['id']}", headers=admin)).json()
    assert [(t["nombre"], t["vence_el"]) for t in d["tareas"]] == [
        ("Curso de alturas", "2026-09-08"),  # 2 días hábiles: lunes 7 y martes 8
        ("Entrega de herramientas", "2026-09-04"),
    ]


async def test_offboarding_paz_y_salvo_y_entrevista(cliente, admin):
    est = await estructura(cliente, admin)
    jefe = await colaborador(cliente, admin, est["empresa"])
    c = await colaborador(cliente, admin, est["empresa"])
    otro = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, jefe["id"])
    k = await contrato(cliente, admin, est, c["id"], jefe_inmediato_id=jefe["id"])
    await contrato(cliente, admin, est, otro["id"])

    activo = await post(
        cliente,
        f"{CV}/activos",
        {
            "colaborador_id": c["id"],
            "tipo": "TI",
            "descripcion": "Portátil",
            "serial": "SN-1",
            "entregado_el": "2026-08-01",
        },
        admin,
    )
    acceso = await post(
        cliente,
        f"{CV}/accesos",
        {"colaborador_id": c["id"], "sistema": "ERP", "usuario": "cpruebas", "otorgado_el": "2026-08-01"},
        admin,
    )

    await post(cliente, f"{C}/{k['id']}/terminar", {"fecha": "2026-09-01", "causal": "renuncia"}, admin, 200)
    onb = await _procesos(cliente, admin, est["empresa"], tipo="onboarding", estado="cancelado")
    assert [p["colaborador_id"] for p in onb] == [c["id"]]
    [off] = await _procesos(cliente, admin, est["empresa"], tipo="offboarding")
    d = (await cliente.get(f"{CV}/procesos/{off['id']}", headers=admin)).json()
    assert d["causal_retiro"] == "renuncia"
    assert {p["area"] for p in d["paz_salvos"]} == {"JEFE", "TI", "ALMACEN", "CONTABILIDAD"}
    egreso = next(t for t in d["tareas"] if "egreso" in t["nombre"])
    assert egreso["vence_el"] == "2026-09-08"  # 5 días hábiles
    assert [e["nombre"] for e in d["encuestas"]] == ["Entrevista de retiro"]
    assert "Activo sin devolver: Portátil" in d["bloqueos"] and "Acceso sin bloquear: ERP" in d["bloqueos"]

    # El líder solo firma el paz y salvo de jefe inmediato de su propio equipo.
    for email, persona in (("jefe@empresa.com.co", jefe), ("otro@empresa.com.co", otro)):
        u = await crear_usuario(cliente, admin, email, [{"rol": "LIDER_PROCESO"}])
        await cliente.patch(
            f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": persona["id"]}, headers=admin
        )
    token_jefe = await iniciar_sesion(cliente, "jefe@empresa.com.co", "ClaveSegura123")
    token_otro = await iniciar_sesion(cliente, "otro@empresa.com.co", "ClaveSegura123")
    pendientes_jefe = (await cliente.get(f"{CV}/paz-salvo/pendientes", headers=token_jefe)).json()
    assert [p["area"] for p in pendientes_jefe] == ["JEFE"]
    assert (await cliente.get(f"{CV}/paz-salvo/pendientes", headers=token_otro)).json() == []
    paz = {p["area"]: p for p in d["paz_salvos"]}
    r = await cliente.post(
        f"{CV}/paz-salvo/{paz['JEFE']['id']}/firmar", json={"estado": "aprobado"}, headers=token_otro
    )
    assert r.status_code == 403
    r = await cliente.post(
        f"{CV}/paz-salvo/{paz['TI']['id']}/firmar", json={"estado": "aprobado"}, headers=token_jefe
    )
    assert r.status_code == 403
    await post(cliente, f"{CV}/paz-salvo/{paz['JEFE']['id']}/firmar", {"estado": "aprobado"}, token_jefe, 200)
    r = await cliente.post(
        f"{CV}/paz-salvo/{paz['ALMACEN']['id']}/firmar", json={"estado": "con_pendientes"}, headers=admin
    )
    assert r.status_code == 422  # con pendientes exige describirlos
    con = await post(
        cliente,
        f"{CV}/paz-salvo/{paz['ALMACEN']['id']}/firmar",
        {"estado": "con_pendientes", "pendientes": ["Falta el carné"], "valor_descuento": "20000"},
        admin,
        200,
    )
    assert con["pendientes"] == ["Falta el carné"]

    # La entrevista de retiro llega a quien se va y alimenta la analítica.
    u = await crear_usuario(cliente, admin, "sale@empresa.com.co", [{"rol": "COLABORADOR"}])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    token_sale = await iniciar_sesion(cliente, "sale@empresa.com.co", "ClaveSegura123")
    apl = d["encuestas"][0]["aplicacion_id"]
    r = await cliente.post(
        f"{E}/aplicaciones/{apl}/responder",
        json={"respuestas": {"motivo": "Mejor oferta salarial", "r1": 4, "r2": 3}},
        headers=token_sale,
    )
    assert r.status_code == 204, r.text

    # Cierre: todo lo pendiente lo impide.
    r = await cliente.post(f"{CV}/procesos/{off['id']}/cerrar", headers=admin)
    assert r.status_code == 422
    for t in d["tareas"]:
        await cliente.patch(f"{CV}/tareas/{t['id']}", json={"estado": "completada"}, headers=admin)
    await post(cliente, f"{CV}/activos/{activo['id']}/devolucion", {"devuelto_el": "2026-09-01"}, admin, 200)
    await post(cliente, f"{CV}/accesos/{acceso['id']}/bloqueo", {"bloqueado_el": "2026-09-01"}, admin, 200)
    for area in ("TI", "ALMACEN", "CONTABILIDAD"):
        await post(cliente, f"{CV}/paz-salvo/{paz[area]['id']}/firmar", {"estado": "aprobado"}, admin, 200)
    cerrado = await post(cliente, f"{CV}/procesos/{off['id']}/cerrar", {}, admin, 200)
    assert cerrado["estado"] == "cerrado" and cerrado["bloqueos"] == []
    r = await cliente.patch(f"{CV}/tareas/{t['id']}", json={"estado": "pendiente"}, headers=admin)
    assert r.status_code == 422  # proceso cerrado

    rot = (
        await cliente.get(
            "/api/v1/analitica/rotacion", params={"empresa_id": est["empresa"], "anio": 2026}, headers=admin
        )
    ).json()
    septiembre = next(m for m in rot["meses"] if m["etiqueta"] == "2026-09")
    assert (septiembre["planta_inicio"], septiembre["planta_fin"], septiembre["retiros"]) == (3, 2, 1)
    assert septiembre["ir"] == "40.00" and septiembre["ir_voluntaria"] == "40.00"
    assert rot["por_causal"] == {"renuncia": 1}
    assert rot["motivos_entrevista"] == {"Mejor oferta salarial": 1}
    assert (rot["entrevistas_enviadas"], rot["entrevistas_respondidas"]) == (1, 1)
    # Gerencia ve la analítica; un colaborador no.
    r = await cliente.get(
        "/api/v1/analitica/rotacion", params={"empresa_id": est["empresa"], "anio": 2026}, headers=token_sale
    )
    assert r.status_code == 403
