from datetime import date, timedelta

from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, post
from tests.test_encuestas import _encuesta, _respuesta_clima
from tests.test_encuestas import _equipo as _equipo_encuesta
from tests.test_inicio import _equipo

C = "/api/v1/cultura"
D = "/api/v1/desempeno"
E = "/api/v1/encuestas"
HOY = date.today()


async def _con_usuario(cliente, admin, persona, email, roles=("COLABORADOR",)):
    u = await crear_usuario(cliente, admin, email, [{"rol": r} for r in roles])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": persona["id"]}, headers=admin)
    return await iniciar_sesion(cliente, email, "ClaveSegura123")


async def _pendientes(cliente, token):
    return (await cliente.get("/api/v1/inicio/pendientes", headers=token)).json()


async def test_reconocimientos_comunicados_y_aniversarios(cliente, admin):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    e = est["empresa"]

    # Valores y reconocimientos entre compañeros.
    valor = await post(
        cliente, f"{C}/valores", {"empresa_id": e, "nombre": "Servicio", "descripcion": "x"}, admin
    )
    valores = (await cliente.get(f"{C}/valores", headers=trabajador)).json()
    assert [v["nombre"] for v in valores] == ["Servicio"]
    r = await post(cliente, f"{C}/reconocimientos", {"para_id": jefe["id"], "valor_id": valor["id"], "mensaje": "Gracias por el apoyo en el cierre"}, trabajador)  # fmt: skip
    assert (r["de_id"], r["para_id"], r["valor"], r["aplausos"]) == (c["id"], jefe["id"], "Servicio", 0)
    a = await post(cliente, f"{C}/reconocimientos/{r['id']}/aplauso", {}, lider, 200)
    assert a == {"aplausos": 1, "aplaudido": True}
    a = await post(cliente, f"{C}/reconocimientos/{r['id']}/aplauso", {}, lider, 200)
    assert a == {"aplausos": 0, "aplaudido": False}
    await post(
        cliente,
        f"{C}/reconocimientos",
        {"para_id": c["id"], "mensaje": "Me reconozco a mí mismo"},
        trabajador,
        422,
    )
    muro = (await cliente.get(f"{C}/reconocimientos", headers=lider)).json()
    assert [x["id"] for x in muro] == [r["id"]]

    # Moderación: oculto para todos menos para quien gestiona.
    r2 = await post(
        cliente, f"{C}/reconocimientos", {"para_id": c["id"], "mensaje": "Mensaje para moderar aquí"}, lider
    )
    oculto = await cliente.post(
        f"{C}/reconocimientos/{r2['id']}/ocultar", json={"motivo": "Contenido inadecuado"}, headers=admin
    )
    assert oculto.status_code == 204
    assert [x["id"] for x in (await cliente.get(f"{C}/reconocimientos", headers=trabajador)).json()] == [
        r["id"]
    ]
    gestion = (await cliente.get(f"{C}/reconocimientos", params={"empresa_id": e}, headers=admin)).json()
    assert {x["id"]: x["oculto"] for x in gestion} == {r["id"]: False, r2["id"]: True}
    resumen = (await cliente.get(f"{C}/reconocimientos/resumen", params={"empresa_id": e, "desde": HOY.isoformat(), "hasta": HOY.isoformat()}, headers=admin)).json()  # fmt: skip
    assert resumen == {
        "total": 1,
        "personas_reconocidas": 1,
        "personas_que_reconocen": 1,
        "por_valor": {"Servicio": 1},
    }

    # Comunicados segmentados por área, con confirmación de lectura.
    otra_area = await post(
        cliente, "/api/v1/organizacion/areas", {"empresa_id": e, "nombre": "Ventas"}, admin
    )
    vendedor = await colaborador(cliente, admin, e)
    await contrato(cliente, admin, est, vendedor["id"], area_id=otra_area["id"])
    token_vendedor = await _con_usuario(cliente, admin, vendedor, "ventas@empresa.com.co")
    com = await post(
        cliente,
        f"{C}/comunicados",
        {"empresa_id": e, "titulo": "Nueva política de teletrabajo", "cuerpo": "Lea la política adjunta, por favor.",
         "categoria": "politica", "area_id": est["area"], "requiere_confirmacion": True},
        admin,
    )  # fmt: skip
    assert [x["id"] for x in (await cliente.get(f"{C}/comunicados/mios", headers=trabajador)).json()] == [
        com["id"]
    ]
    assert (await cliente.get(f"{C}/comunicados/mios", headers=token_vendedor)).json() == []
    await post(cliente, f"{C}/comunicados/{com['id']}/confirmar", {}, token_vendedor, 404)
    assert any(p["tipo"] == "comunicado" for p in await _pendientes(cliente, trabajador))

    leido = await post(cliente, f"{C}/comunicados/{com['id']}/leer", {}, trabajador, 200)
    assert leido["leido_at"] and leido["confirmado_at"] is None
    stats = (await cliente.get(f"{C}/comunicados", params={"empresa_id": e}, headers=admin)).json()[0]
    assert (stats["audiencia"], stats["leidos"], stats["confirmados"]) == (2, 1, 0)
    faltan = (await cliente.get(f"{C}/comunicados/{com['id']}/pendientes", headers=admin)).json()
    assert {(p["colaborador_id"], p["leido"]) for p in faltan} == {(c["id"], True), (jefe["id"], False)}

    await post(cliente, f"{C}/comunicados/{com['id']}/confirmar", {}, trabajador, 200)
    assert not any(p["tipo"] == "comunicado" for p in await _pendientes(cliente, trabajador))
    stats = (await cliente.get(f"{C}/comunicados", params={"empresa_id": e}, headers=admin)).json()[0]
    assert stats["confirmados"] == 1
    await post(cliente, f"{C}/comunicados", {"empresa_id": e, "titulo": "Hola a todos", "cuerpo": "Bienvenidos al portal"}, trabajador, 403)  # fmt: skip

    # Aniversarios laborales (los cumpleaños no se publican).
    # El año se resta del aniversario, no de hoy: a fin de diciembre los próximos caen en el año siguiente.
    aniversario = HOY + timedelta(days=10)
    veterano = await colaborador(cliente, admin, e)
    inicio = aniversario.replace(year=aniversario.year - 1, day=min(aniversario.day, 28))
    await contrato(cliente, admin, est, veterano["id"], fecha_inicio=inicio.isoformat(), horas_semanales="42")
    fiestas = (await cliente.get(f"{C}/celebraciones", headers=trabajador)).json()
    assert [(f["colaborador_id"], f["anios"]) for f in fiestas] == [(veterano["id"], 1)]


async def test_uno_a_uno_y_retroalimentacion(cliente, admin):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    par = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, par["id"], jefe_inmediato_id=jefe["id"])
    token_par = await _con_usuario(cliente, admin, par, "par@empresa.com.co")

    # Solo el jefe inmediato agenda el 1:1.
    await post(
        cliente, f"{D}/uno-a-uno", {"colaborador_id": jefe["id"], "fecha": HOY.isoformat()}, trabajador, 403
    )
    r = await post(cliente, f"{D}/uno-a-uno", {"colaborador_id": c["id"], "fecha": HOY.isoformat()}, lider)
    assert r["soy_jefe"] and r["acuerdos"] == []
    # El colaborador edita la agenda pero no las notas.
    url = f"{D}/uno-a-uno/{r['id']}"
    assert (
        await cliente.patch(url, json={"temas": "Plan de carrera"}, headers=trabajador)
    ).status_code == 200
    assert (await cliente.patch(url, json={"notas_compartidas": "x"}, headers=trabajador)).status_code == 403
    r = (await cliente.patch(url, json={"notas_compartidas": "Acordamos curso", "notas_privadas": "Observar puntualidad"}, headers=lider)).json()  # fmt: skip
    assert r["notas_privadas"] == "Observar puntualidad"
    vista = (await cliente.get(f"{D}/uno-a-uno", headers=trabajador)).json()[0]
    assert (vista["temas"], vista["notas_compartidas"], vista["notas_privadas"], vista["soy_jefe"]) == (
        "Plan de carrera",
        "Acordamos curso",
        None,
        False,
    )
    assert (await cliente.get(f"{D}/uno-a-uno", headers=token_par)).json() == []

    # Acuerdo vencido a cargo del colaborador: aparece en su bandeja hasta cumplirlo.
    r = await post(cliente, f"{url}/acuerdos", {"descripcion": "Inscribirse al curso", "responsable": "colaborador",
                                                 "fecha_limite": (HOY - timedelta(days=1)).isoformat()}, lider)  # fmt: skip
    acuerdo = r["acuerdos"][0]
    assert acuerdo["responsable_id"] == c["id"]
    assert any(p["tipo"] == "acuerdo_1a1" for p in await _pendientes(cliente, trabajador))
    await post(cliente, f"{D}/acuerdos/{acuerdo['id']}/cumplir", {}, trabajador, 200)
    assert not any(p["tipo"] == "acuerdo_1a1" for p in await _pendientes(cliente, trabajador))

    # Retroalimentación solicitada: llega a la bandeja de quien debe darla.
    sol = await post(cliente, f"{D}/feedback/solicitudes", {"evaluador_ids": [par["id"]], "pregunta": "¿Cómo me fue en la presentación?"}, trabajador)  # fmt: skip
    assert any(p["tipo"] == "solicitud_feedback" for p in await _pendientes(cliente, token_par))
    await post(cliente, f"{D}/feedback", {"para_id": c["id"], "tipo": "reconocer", "mensaje": "Muy clara y bien preparada",
                                          "solicitud_id": sol[0]["id"], "compartir_con_jefe": True}, token_par)  # fmt: skip
    await post(cliente, f"{D}/feedback", {"para_id": c["id"], "tipo": "mejorar", "mensaje": "Podrías llegar más puntual"}, token_par)  # fmt: skip
    assert not any(p["tipo"] == "solicitud_feedback" for p in await _pendientes(cliente, token_par))
    recibido = (await cliente.get(f"{D}/feedback/recibido", headers=trabajador)).json()
    assert len(recibido) == 2 and any(f["pregunta"] == "¿Cómo me fue en la presentación?" for f in recibido)
    # El jefe solo ve lo que se autorizó compartirle; el par no puede consultarlo.
    del_jefe = (await cliente.get(f"{D}/feedback/equipo/{c['id']}", headers=lider)).json()
    assert [f["mensaje"] for f in del_jefe] == ["Muy clara y bien preparada"]
    assert (await cliente.get(f"{D}/feedback/equipo/{c['id']}", headers=token_par)).status_code == 403
    await post(cliente, f"{D}/feedback", {"para_id": par["id"], "tipo": "reconocer", "mensaje": "Gracias por tu ayuda"}, token_par, 422)  # fmt: skip


async def test_planes_de_accion_de_encuestas(cliente, admin):
    est, personas = await _equipo_encuesta(cliente, admin, 6)
    encuesta = await _encuesta(cliente, admin, est, "clima")
    apl = await post(cliente, f"{E}/{encuesta['id']}/aplicaciones",
                     {"desde": HOY.isoformat(), "hasta": (HOY + timedelta(days=7)).isoformat()}, admin)  # fmt: skip
    url = f"{E}/aplicaciones/{apl['id']}"

    # Sin 5 respuestas no hay dimensiones ni plan posible.
    for i, (_, token) in enumerate(personas[:4]):
        await cliente.post(f"{url}/responder", json={"respuestas": _respuesta_clima(i)}, headers=token)
    assert (await cliente.get(f"{url}/dimensiones", headers=admin)).json() == []
    responsable = personas[0][0]
    plan = {"dimension": "Comunicación", "objetivo": "Mejorar la información a tiempo", "responsable_id": responsable["id"],
            "fecha_limite": (HOY + timedelta(days=60)).isoformat()}  # fmt: skip
    await post(cliente, f"{url}/planes", plan, admin, 422)

    await cliente.post(f"{url}/responder", json={"respuestas": _respuesta_clima(4)}, headers=personas[4][1])
    dims = (await cliente.get(f"{url}/dimensiones", headers=admin)).json()
    assert (dims[0]["dimension"], dims[0]["favorable"], dims[0]["bajo"]) == ("Comunicación", "0.00", True)
    assert {d["dimension"]: d["bajo"] for d in dims}["Liderazgo"] is False

    # Un segmento inexistente o suprimido no sirve de base.
    await post(cliente, f"{url}/planes", {**plan, "segmentar_por": "area", "segmento": "Ventas"}, admin, 422)
    p = await post(cliente, f"{url}/planes", {**plan, "segmentar_por": "area", "segmento": "Operaciones", "acciones": [
        {"descripcion": "Boletín semanal", "responsable_id": responsable["id"], "fecha_limite": (HOY - timedelta(days=1)).isoformat()}
    ]}, admin)  # fmt: skip
    assert (p["segmento"], p["favorable_inicial"], p["n_respuestas"], p["avance"]) == (
        "area: Operaciones",
        "0.00",
        5,
        0,
    )

    # El responsable lo ve en sus planes y la acción vencida en su bandeja.
    token = personas[0][1]
    assert [x["id"] for x in (await cliente.get(f"{E}/planes/mios", headers=token)).json()] == [p["id"]]
    assert any(x["tipo"] == "accion_plan" for x in await _pendientes(cliente, token))
    await post(
        cliente, f"{E}/planes/{p['id']}/cerrar", {"cierre": "Se cumplió el objetivo propuesto"}, token, 422
    )
    await post(cliente, f"{E}/planes/{p['id']}/acciones", {"descripcion": "Otra acción", "responsable_id": responsable["id"],
                                                          "fecha_limite": HOY.isoformat()}, personas[1][1], 403)  # fmt: skip
    p = await post(cliente, f"{E}/acciones/{p['acciones'][0]['id']}/completar", {"evidencia": "Se enviaron 4 boletines"}, token, 200)  # fmt: skip
    assert p["avance"] == 100
    assert not any(x["tipo"] == "accion_plan" for x in await _pendientes(cliente, token))
    p = await post(
        cliente, f"{E}/planes/{p['id']}/cerrar", {"cierre": "Se cumplió el objetivo propuesto"}, token, 200
    )
    assert p["estado"] == "cerrado"
    listado = (await cliente.get(f"{E}/planes", params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert [x["id"] for x in listado] == [p["id"]]
