from datetime import UTC, datetime, timedelta

from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

F = "/api/v1/formacion"
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg=="
PREGUNTAS = [
    {"texto": "¿Altura mínima para trabajo en alturas?", "opciones": ["1 m", "2 m"], "correcta": 1},
    {"texto": "¿Se inspecciona el arnés antes de usarlo?", "opciones": ["Sí", "No"], "correcta": 0},
]


def _iso(delta_min: int) -> str:
    return (datetime.now(UTC) + timedelta(minutes=delta_min)).isoformat()


async def _escenario(cliente, admin, inicio=-10, fin=50, preguntas=PREGUNTAS):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    curso = await post(
        cliente,
        f"{F}/cursos",
        {"empresa_id": est["empresa"], "codigo": "TSA-01", "nombre": "Trabajo seguro en alturas", "categoria": "certificacion_critica",
         "horas": "8", "vigencia_meses": 12, "puntaje_minimo": 80, "evaluacion": preguntas},
        admin,
    )  # fmt: skip
    await post(
        cliente,
        f"{F}/requisitos",
        {"curso_id": curso["id"], "cargo_id": est["cargo"], "plazo_dias_ingreso": 30},
        admin,
    )
    sesion = await post(
        cliente,
        f"{F}/sesiones",
        {
            "curso_id": curso["id"],
            "inicio": _iso(inicio),
            "fin": _iso(fin),
            "lugar": "Sala 1",
            "facilitador": "Instructor",
        },
        admin,
    )
    u = await crear_usuario(cliente, admin, "aprendiz@empresa.com.co", [{"rol": "COLABORADOR"}])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    titular = await iniciar_sesion(cliente, "aprendiz@empresa.com.co", "ClaveSegura123")
    return est, c, curso, sesion, titular


async def test_curso_valida_preguntas(cliente, admin):
    est = await estructura(cliente, admin)
    r = await cliente.post(
        f"{F}/cursos",
        json={"empresa_id": est["empresa"], "codigo": "X1", "nombre": "Curso", "categoria": "tecnica", "horas": "2",
              "evaluacion": [{"texto": "¿?", "opciones": ["a", "b"], "correcta": 5}]},
        headers=admin,
    )  # fmt: skip
    assert r.status_code == 422


async def test_flujo_completo_qr_evaluacion_certificado(cliente, admin):
    est, c, curso, sesion, titular = await _escenario(cliente, admin)

    cumplimiento = (
        await cliente.get(f"{F}/cumplimiento", params={"empresa_id": est["empresa"]}, headers=admin)
    ).json()
    assert [x["estado"] for x in cumplimiento] == ["atrasado"]  # ingresó el 1-ago-2026 con plazo de 30 días

    s = await post(cliente, f"{F}/sesiones/{sesion['id']}/convocar", {"cargo_id": est["cargo"]}, admin, 200)
    assert s["convocados"] == 1

    # Pre-test: el participante no ve la respuesta correcta.
    ev = (
        await cliente.get(
            f"{F}/sesiones/{sesion['id']}/evaluacion", params={"momento": "pre"}, headers=titular
        )
    ).json()
    assert ev["intentos_restantes"] == 1 and "correcta" not in ev["preguntas"][0]
    pre = await post(
        cliente,
        f"{F}/sesiones/{sesion['id']}/evaluacion",
        {"momento": "pre", "respuestas": [0, 1]},
        titular,
        200,
    )
    assert pre["puntaje"] == "0.00"
    # Sin asistencia no hay post-test.
    r = await cliente.post(
        f"{F}/sesiones/{sesion['id']}/evaluacion",
        json={"momento": "post", "respuestas": [1, 0]},
        headers=titular,
    )
    assert r.status_code == 422

    r = await cliente.post(
        f"{F}/sesiones/{sesion['id']}/asistencia",
        json={"token": "falso", "firma_imagen": PNG},
        headers=titular,
    )
    assert r.json()["error"]["codigo"] == "qr_invalido"
    qr = (await cliente.get(f"{F}/sesiones/{sesion['id']}/qr", headers=admin)).json()
    assert qr["url"].endswith(f"/asistencia/{sesion['id']}?t={qr['token']}")
    mia = await post(
        cliente,
        f"{F}/sesiones/{sesion['id']}/asistencia",
        {"token": qr["token"], "firma_imagen": PNG},
        titular,
        200,
    )
    assert mia["asistio"]
    r = await cliente.post(
        f"{F}/sesiones/{sesion['id']}/asistencia",
        json={"token": qr["token"], "firma_imagen": PNG},
        headers=titular,
    )
    assert r.status_code == 409

    malo = await post(
        cliente,
        f"{F}/sesiones/{sesion['id']}/evaluacion",
        {"momento": "post", "respuestas": [1, 1]},
        titular,
        200,
    )
    assert (malo["puntaje"], malo["aprobado"], malo["certificado"]) == ("50.00", False, None)
    bueno = await post(
        cliente,
        f"{F}/sesiones/{sesion['id']}/evaluacion",
        {"momento": "post", "respuestas": [1, 0]},
        titular,
        200,
    )
    assert bueno["aprobado"] and bueno["certificado"]
    r = await cliente.post(
        f"{F}/sesiones/{sesion['id']}/evaluacion",
        json={"momento": "post", "respuestas": [1, 0]},
        headers=titular,
    )
    assert r.status_code == 422  # ya aprobó: no más intentos

    detalle = (await cliente.get(f"{F}/sesiones/{sesion['id']}/detalle", headers=admin)).json()
    assert detalle["eficacia"] == {
        "convocados": 1, "asistentes": 1, "porcentaje_asistencia": "100.00",
        "promedio_pre": "0.00", "promedio_post": "100.00", "mejora": "100.00", "porcentaje_aprobacion": "100.00",
    }  # fmt: skip
    assert detalle["participantes"][0]["certificado"] == bueno["certificado"]

    cumplimiento = (
        await cliente.get(f"{F}/cumplimiento", params={"empresa_id": est["empresa"]}, headers=admin)
    ).json()
    assert cumplimiento[0]["estado"] == "vigente" and cumplimiento[0]["vence_el"]

    mis = (await cliente.get(f"{F}/certificados", params={"colaborador_id": c["id"]}, headers=titular)).json()
    assert mis[0]["codigo_verificacion"] == bueno["certificado"] and mis[0]["puntaje"] == "100.00"
    r = await cliente.get(f"{F}/certificados/{mis[0]['id']}/pdf", headers=titular)
    assert (
        r.status_code == 200
        and r.content.startswith(b"%PDF")
        and r.headers["content-type"] == "application/pdf"
    )

    # Verificación pública: sin sesión y sin el número de documento completo.
    v = (await cliente.get(f"/api/v1/publico/certificados/{bueno['certificado'].lower()}")).json()
    assert v["valido"] and v["curso"] == "Trabajo seguro en alturas"
    assert v["documento"].startswith("CC ****") and c["numero_documento"] not in v["documento"]
    assert (await cliente.get("/api/v1/publico/certificados/NOEX-ISTE-0000")).json() == {
        "valido": False, "estado": "no_existe", "titular": None, "documento": None, "curso": None,
        "horas": None, "emitido_el": None, "vence_el": None, "empresa": None,
    }  # fmt: skip


async def test_asistencia_fuera_de_horario(cliente, admin):
    _, _, _, sesion, titular = await _escenario(cliente, admin, inicio=-300, fin=-180)
    await post(cliente, f"{F}/sesiones/{sesion['id']}/convocar", {"colaborador_ids": []}, admin, 422)
    qr = (await cliente.get(f"{F}/sesiones/{sesion['id']}/qr", headers=admin)).json()
    r = await cliente.post(
        f"{F}/sesiones/{sesion['id']}/asistencia",
        json={"token": qr["token"], "firma_imagen": PNG},
        headers=titular,
    )
    assert r.status_code == 422 and "30 minutos" in r.json()["error"]["mensaje"]


async def test_curso_sin_evaluacion_certifica_con_asistencia_manual(cliente, admin):
    _, c, _, sesion, titular = await _escenario(cliente, admin, preguntas=[])
    detalle = await post(
        cliente, f"{F}/sesiones/{sesion['id']}/asistencia-manual", {"colaborador_ids": [c["id"]]}, admin, 200
    )
    assert detalle["participantes"][0]["metodo"] == "manual" and detalle["participantes"][0]["certificado"]
    # El colaborador solo ve lo suyo: no la gestión de sesiones.
    assert (await cliente.get(f"{F}/sesiones/{sesion['id']}/detalle", headers=titular)).status_code == 403
    mis = (await cliente.get(f"{F}/mis-sesiones", headers=titular)).json()
    assert mis[0]["asistio"]


async def test_certificado_externo(cliente, admin):
    est, c, curso, _, _ = await _escenario(cliente, admin)
    cert = await post(
        cliente,
        f"{F}/certificados/externos",
        {
            "colaborador_id": c["id"],
            "curso_id": curso["id"],
            "emitido_el": "2026-10-01",
            "emisor_externo": "Centro de entrenamiento autorizado",
        },
        admin,
    )
    assert cert["origen"] == "externo" and cert["vence_el"] == "2027-09-30"
    cumplimiento = (
        await cliente.get(f"{F}/cumplimiento", params={"empresa_id": est["empresa"]}, headers=admin)
    ).json()
    assert cumplimiento[0]["estado"] == "vigente"
