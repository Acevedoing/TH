from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.modules.notificaciones import service
from app.worker import proxima_corrida
from tests.conftest import ADMIN_EMAIL, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

N = "/api/v1/notificaciones"


def test_proxima_corrida():
    bogota = ZoneInfo("America/Bogota")
    hora = time(6, 30)
    antes = datetime(2026, 11, 11, 5, 0, tzinfo=bogota)
    despues = datetime(2026, 11, 11, 7, 0, tzinfo=bogota)
    assert proxima_corrida(antes, hora) == datetime(2026, 11, 11, 6, 30, tzinfo=bogota)
    assert proxima_corrida(despues, hora) == datetime(2026, 11, 12, 6, 30, tzinfo=bogota)


async def test_worker_genera_sin_duplicar_y_por_destinatario(cliente, admin, base_datos):
    hoy = date.today()
    est = await estructura(cliente, admin)
    # Contrato fijo que vence en 35 días: el plazo de preaviso (30 días) cierra en 5.
    fijo = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente,
        admin,
        est,
        fijo["id"],
        tipo="fijo",
        fecha_inicio=(hoy - timedelta(days=200)).isoformat(),
        fecha_fin_pactada=(hoy + timedelta(days=35)).isoformat(),
        periodo_prueba_dias=0,
    )
    # Periodo de prueba que termina en 9 días; su jefe tiene usuario de líder.
    jefe = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, jefe["id"])
    nuevo = await colaborador(cliente, admin, est["empresa"])
    await contrato(
        cliente,
        admin,
        est,
        nuevo["id"],
        jefe_inmediato_id=jefe["id"],
        fecha_inicio=(hoy - timedelta(days=50)).isoformat(),
    )
    u = await crear_usuario(cliente, admin, "jefe@empresa.com.co", [{"rol": "LIDER_PROCESO"}])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": jefe["id"]}, headers=admin)
    token_jefe = await iniciar_sesion(cliente, "jefe@empresa.com.co", "ClaveSegura123")

    assert (await cliente.post(f"{N}/ejecutar", headers=token_jefe)).status_code == 403
    corrida = await post(cliente, f"{N}/ejecutar", {}, admin, 200)
    assert corrida["error"] is None and corrida["creadas"] >= 3
    por_tipo = corrida["detalle"]["por_tipo"]
    assert {"contrato_vence", "contrato_preaviso", "periodo_prueba"} <= set(por_tipo)
    assert corrida["detalle"]["errores"] == {}

    # Idempotente: una segunda corrida no repite nada.
    assert (await post(cliente, f"{N}/ejecutar", {}, admin, 200))["creadas"] == 0

    bandeja = (await cliente.get(N, headers=admin)).json()
    tipos = {n["tipo"] for n in bandeja["items"]}
    assert {"contrato_vence", "contrato_preaviso", "periodo_prueba"} <= tipos
    preaviso = next(n for n in bandeja["items"] if n["tipo"] == "contrato_preaviso")
    assert preaviso["severidad"] == "urgente" and preaviso["enlace"] == f"/contratos/{k['id']}"

    # El líder solo recibe lo suyo: el periodo de prueba de su colaborador, no los contratos.
    del_jefe = (await cliente.get(N, headers=token_jefe)).json()
    assert [n["tipo"] for n in del_jefe["items"]] == ["periodo_prueba"]
    r = await cliente.post(f"{N}/{del_jefe['items'][0]['id']}/leer", headers=admin)
    assert r.status_code == 404  # no se puede tocar la notificación de otra persona
    await cliente.post(f"{N}/{del_jefe['items'][0]['id']}/leer", headers=token_jefe)
    assert (await cliente.get(N, headers=token_jefe)).json()["no_leidas"] == 0

    # Resumen por correo: uno por usuario con avisos y urgentes, una sola vez.
    enviados: list[tuple[str, str, str]] = []

    async def falso(destinatario: str, asunto: str, cuerpo: str) -> None:
        enviados.append((destinatario, asunto, cuerpo))

    async with base_datos.sessionmaker() as sesion:
        assert await service.enviar_correos(sesion, falso) == 1  # el jefe ya leyó la suya
        assert await service.enviar_correos(sesion, falso) == 0
    destinatario, asunto, cuerpo = enviados[0]
    assert destinatario == ADMIN_EMAIL and "urgentes" in asunto and "[URGENTE]" in cuerpo
    assert f"/contratos/{k['id']}" in cuerpo

    assert (await cliente.post(f"{N}/leer-todas", headers=admin)).status_code == 204
    assert (await cliente.get(N, params={"solo_no_leidas": True}, headers=admin)).json() == {
        "no_leidas": 0,
        "items": [],
    }
    ejecuciones = (await cliente.get(f"{N}/ejecuciones", headers=admin)).json()
    assert len(ejecuciones) == 2 and all(e["origen"] == "manual" for e in ejecuciones)


async def test_alertas_de_cultura_asistencia_y_seleccion(cliente, admin, base_datos):
    """Los avisos de las etapas 2C y 2D llegan por el worker a quien corresponde, sin repetirse."""
    from uuid import UUID

    from app.modules.encuestas.models import AccionPlan, Aplicacion, Encuesta, PlanAccion, TipoEncuesta
    from tests.test_asistencia import MIERCOLES, _manual
    from tests.test_inicio import _equipo
    from tests.test_seleccion import _formulario, _hv

    hoy = date.today()
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    e = est["empresa"]

    # 1:1 con un acuerdo vencido a cargo del colaborador.
    r = await post(
        cliente, "/api/v1/desempeno/uno-a-uno", {"colaborador_id": c["id"], "fecha": hoy.isoformat()}, lider
    )
    await post(cliente, f"/api/v1/desempeno/uno-a-uno/{r['id']}/acuerdos", {"descripcion": "Entregar el informe", "responsable": "colaborador",
                                                                            "fecha_limite": (hoy - timedelta(days=2)).isoformat()}, lider)  # fmt: skip
    # Jornada con 1,6 h de más sin aprobar: le llega al jefe inmediato.
    await _manual(cliente, lider, c["id"], "entrada", f"{MIERCOLES.isoformat()}T07:00:00")
    await _manual(cliente, lider, c["id"], "salida", f"{MIERCOLES.isoformat()}T17:00:00")
    # Comunicado obligatorio publicado hace 5 días, sin confirmar.
    await post(cliente, "/api/v1/cultura/comunicados", {"empresa_id": e, "titulo": "Nuevo reglamento interno", "cuerpo": "Léalo y confírmelo, por favor.",
                                                        "requiere_confirmacion": True, "publicado_el": (hoy - timedelta(days=5)).isoformat()}, admin)  # fmt: skip
    # Postulación nueva en una vacante publicada.
    politica = {
        "numero_version": "1.0",
        "texto": "Política de tratamiento de datos de prueba. " * 3,
        "vigente_desde": hoy.isoformat(),
    }
    await post(cliente, "/api/v1/habeas-data/politicas", politica, admin)
    v = await post(cliente, "/api/v1/seleccion/vacantes", {"empresa_id": e, "cargo_id": est["cargo"], "titulo": "Auxiliar de bodega",
                                                           "descripcion": "Recepción y despacho de mercancía en bodega."}, admin)  # fmt: skip
    await post(cliente, f"/api/v1/seleccion/vacantes/{v['id']}/publicar", {}, admin, 200)
    assert (
        await cliente.post(
            f"/api/v1/publico/empleos/{v['codigo']}/postular", data=_formulario("52300001"), files=_hv()
        )
    ).status_code == 201
    # Acción vencida de un plan de clima, a cargo del colaborador.
    async with base_datos.sessionmaker() as s:
        encuesta = Encuesta(
            empresa_id=UUID(e), nombre="Clima", tipo=TipoEncuesta.CLIMA, anonima=True, preguntas=[]
        )
        s.add(encuesta)
        await s.flush()
        apl = Aplicacion(encuesta_id=encuesta.id, desde=hoy - timedelta(days=60), hasta=hoy - timedelta(days=30), anonima=True, preguntas=[], poblacion={})  # fmt: skip
        s.add(apl)
        await s.flush()
        plan = PlanAccion(aplicacion_id=apl.id, dimension="Comunicación", n_respuestas=6, objetivo="Mejorar la información",
                          responsable_id=UUID(jefe["id"]), fecha_limite=hoy + timedelta(days=30))  # fmt: skip
        plan.acciones = [
            AccionPlan(
                descripcion="Boletín semanal",
                responsable_id=UUID(c["id"]),
                fecha_limite=hoy - timedelta(days=1),
            )
        ]
        s.add(plan)
        await s.commit()

    corrida = await post(cliente, f"{N}/ejecutar", {}, admin, 200)
    nuevos = {
        "acuerdo_1a1_vencido",
        "jornada_por_aprobar",
        "comunicado_sin_confirmar",
        "postulaciones_nuevas",
        "accion_plan_vencida",
    }
    assert corrida["detalle"]["errores"] == {} and nuevos <= set(corrida["detalle"]["por_tipo"])
    assert (await post(cliente, f"{N}/ejecutar", {}, admin, 200))["creadas"] == 0  # idempotente

    def tipos(token):
        return cliente.get(N, headers=token)

    del_trabajador = {n["tipo"] for n in (await tipos(trabajador)).json()["items"]}
    del_jefe = {n["tipo"] for n in (await tipos(lider)).json()["items"]}
    del_admin = {n["tipo"] for n in (await tipos(admin)).json()["items"]}
    assert {"acuerdo_1a1_vencido", "comunicado_sin_confirmar", "accion_plan_vencida"} <= del_trabajador
    assert "jornada_por_aprobar" not in del_trabajador and "postulaciones_nuevas" not in del_trabajador
    assert {
        "jornada_por_aprobar",
        "accion_plan_vencida",
        "comunicado_sin_confirmar",
    } <= del_jefe  # lidera el plan
    assert "acuerdo_1a1_vencido" not in del_jefe
    assert (
        "postulaciones_nuevas" in del_admin and "jornada_por_aprobar" not in del_admin
    )  # tiene jefe: no va a TH
