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
