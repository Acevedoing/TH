from datetime import date, timedelta

import pytest
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select

from app.core.audit import Cambio
from app.modules.encuestas import analitica
from app.modules.encuestas.models import ItemRespuestaAnonima, RespuestaAnonima, RespuestaPendiente
from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

E = "/api/v1/encuestas"
HOY = date.today()


# ---------- lógica pura ----------


def test_enps_y_rangos():
    assert analitica.enps([10, 9, 8, 7, 6, 0]) == pytest.approx(0)
    assert analitica.enps([10, 10, 10, 2]) == 50
    assert analitica.enps([]) is None
    assert analitica.rango_antiguedad(HOY - timedelta(days=200), HOY) == "menos de 1 año"
    assert analitica.rango_antiguedad(HOY - timedelta(days=800), HOY) == "1 a 3 años"


def test_validar_respuestas():
    preguntas = [
        {"id": "a", "texto": "A", "tipo": "likert5"},
        {"id": "b", "texto": "B", "tipo": "seleccion_unica", "opciones": ["x", "y"]},
        {"id": "c", "texto": "C", "tipo": "abierta", "obligatoria": False},
    ]
    assert analitica.validar_respuestas(preguntas, {"a": 4, "b": "y"}) == {"a": 4, "b": "y"}
    for malas in ({"a": 6, "b": "y"}, {"a": 4, "b": "z"}, {"b": "y"}):
        with pytest.raises(analitica.RespuestaInvalida):
            analitica.validar_respuestas(preguntas, malas)


# ---------- integración ----------


async def _equipo(cliente, admin, n: int):
    """n colaboradores activos en la misma área, cada uno con su usuario vinculado."""
    est = await estructura(cliente, admin)
    personas = []
    for i in range(n):
        c = await colaborador(cliente, admin, est["empresa"])
        await contrato(cliente, admin, est, c["id"])
        email = f"persona{i}@empresa.com.co"
        u = await crear_usuario(cliente, admin, email, [{"rol": "COLABORADOR"}])
        await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
        personas.append((c, await iniciar_sesion(cliente, email, "ClaveSegura123")))
    return est, personas


async def _encuesta(cliente, admin, est, plantilla: str):
    p = (await cliente.get(f"{E}/plantillas", headers=admin)).json()[plantilla]
    return await post(
        cliente,
        E,
        {
            "empresa_id": est["empresa"],
            "nombre": p["nombre"],
            "tipo": plantilla,
            "anonima": p["anonima"],
            "preguntas": p["preguntas"],
        },
        admin,
    )


def _respuesta_clima(i: int) -> dict:
    return {
        "lid1": 4,
        "lid2": 5,
        "com1": 3,
        "rec1": 2 + i % 3,
        "des1": 4,
        "bie1": 4,
        "seg1": 5,
        "equ1": 4,
        "enps": 10 - i,
        "mejora": f"comentario {i}",
    }


async def test_anonimato_por_lotes_y_supresion(cliente, admin, base_datos):
    est, personas = await _equipo(cliente, admin, 6)
    encuesta = await _encuesta(cliente, admin, est, "clima")
    apl = await post(
        cliente,
        f"{E}/{encuesta['id']}/aplicaciones",
        {"desde": HOY.isoformat(), "hasta": (HOY + timedelta(days=7)).isoformat()},
        admin,
    )
    assert apl["invitados"] == 6

    for i, (_, token) in enumerate(personas[:4]):
        pendientes = (await cliente.get(f"{E}/mias", headers=token)).json()
        mia = next(x for x in pendientes if x["aplicacion_id"] == apl["id"])
        assert mia["anonima"]
        r = await cliente.post(
            f"{E}/aplicaciones/{apl['id']}/responder", json={"respuestas": _respuesta_clima(i)}, headers=token
        )
        assert r.status_code == 204

    # 4 respuestas: siguen cifradas en espera; nada publicado ni visible.
    res = (await cliente.get(f"{E}/aplicaciones/{apl['id']}/resultados", headers=admin)).json()
    assert (res["publicadas"], res["en_espera"], res["tasa_respuesta"]) == (0, 4, "66.67")
    assert res["aviso"] and res["grupos"] == []
    async with base_datos.engine.connect() as conn:
        crudo = (
            (await conn.execute(consulta_cruda(conn, "encuesta_anon.respuesta_pendiente", "contenido")))
            .scalars()
            .all()
        )
    assert len(crudo) == 4 and all(b"comentario" not in fila for fila in crudo)

    # La quinta respuesta completa el lote: se publican las 5 en orden aleatorio.
    await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={"respuestas": _respuesta_clima(4)},
        headers=personas[4][1],
    )
    res = (await cliente.get(f"{E}/aplicaciones/{apl['id']}/resultados", headers=admin)).json()
    assert (res["publicadas"], res["en_espera"]) == (5, 0)
    total = {p["pregunta_id"]: p for p in res["grupos"][0]["preguntas"]}
    assert total["lid2"]["promedio"] == "5.00" and total["lid2"]["favorable"] == "100.00"
    assert total["enps"]["enps"] == "20.00"  # notas 10,9,8,7,6: (2 promotores - 1 detractor) / 5
    assert total["mejora"]["textos"] == sorted(f"comentario {i}" for i in range(5))

    # Por segmento: se agregan los números, pero los textos abiertos nunca se muestran.
    por_area = (
        await cliente.get(
            f"{E}/aplicaciones/{apl['id']}/resultados", params={"segmentar_por": "area"}, headers=admin
        )
    ).json()
    grupo = por_area["grupos"][0]
    assert grupo["segmento"] == "Operaciones" and not grupo["suprimido"]
    assert next(p for p in grupo["preguntas"] if p["pregunta_id"] == "mejora")["textos"] is None

    # Sin rastro: el esquema anónimo no tiene columnas de personas ni marcas de tiempo,
    # y la auditoría no registra contenido anónimo ni la hora en que alguien respondió.
    for modelo in (RespuestaAnonima, ItemRespuestaAnonima, RespuestaPendiente):
        columnas = {c.key for c in sa_inspect(modelo).columns}
        assert not columnas & {"colaborador_id", "usuario_id", "created_at", "created_by", "updated_at"}
    async with base_datos.sessionmaker() as s:
        tablas = set(await s.scalars(select(Cambio.tabla)))
        assert not any(t.startswith("encuesta_anon") for t in tablas)
        cambios_participacion = list(
            await s.scalars(select(Cambio.operacion).where(Cambio.tabla == "encuesta.participacion"))
        )
        assert set(cambios_participacion) == {"INSERT"}  # creada al lanzar; responder no deja huella

    # Respuesta duplicada y cierre: al cerrar se publica lo que quede en espera.
    r = await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={"respuestas": _respuesta_clima(0)},
        headers=personas[0][1],
    )
    assert r.status_code == 409
    await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={"respuestas": _respuesta_clima(5)},
        headers=personas[5][1],
    )
    await post(cliente, f"{E}/aplicaciones/{apl['id']}/cerrar", {}, admin, 200)
    res = (await cliente.get(f"{E}/aplicaciones/{apl['id']}/resultados", headers=admin)).json()
    assert (res["publicadas"], res["en_espera"], res["tasa_respuesta"]) == (6, 0, "100.00")
    r = await cliente.get(f"{E}/aplicaciones/{apl['id']}/respuestas", headers=admin)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "encuesta_anonima"


async def test_poblacion_insuficiente_para_anonimato(cliente, admin):
    est, _ = await _equipo(cliente, admin, 3)
    encuesta = await _encuesta(cliente, admin, est, "pulso")
    r = await cliente.post(
        f"{E}/{encuesta['id']}/aplicaciones",
        json={"desde": HOY.isoformat(), "hasta": HOY.isoformat()},
        headers=admin,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "poblacion_insuficiente"


async def test_entrevista_de_retiro_identificada(cliente, admin):
    est, personas = await _equipo(cliente, admin, 2)
    encuesta = await _encuesta(cliente, admin, est, "retiro")
    c, token = personas[0]
    apl = await post(
        cliente,
        f"{E}/{encuesta['id']}/aplicaciones",
        {"desde": HOY.isoformat(), "hasta": HOY.isoformat(), "colaborador_ids": [c["id"]]},
        admin,
    )
    assert apl["invitados"] == 1
    otras = (await cliente.get(f"{E}/mias", headers=personas[1][1])).json()
    assert apl["id"] not in {x["aplicacion_id"] for x in otras}
    r = await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={"respuestas": {"motivo": "Inventado", "r1": 4, "r2": 4}},
        headers=token,
    )
    assert r.status_code == 422
    r = await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={
            "respuestas": {
                "motivo": "Mejor oferta salarial",
                "otros": ["Desarrollo profesional"],
                "r1": 4,
                "r2": 5,
            }
        },
        headers=token,
    )
    assert r.status_code == 204
    respuestas = (await cliente.get(f"{E}/aplicaciones/{apl['id']}/respuestas", headers=admin)).json()
    assert (
        respuestas[0]["colaborador_nombre"].startswith(c["nombres"])
        and respuestas[0]["respuestas"]["motivo"] == "Mejor oferta salarial"
    )
    res = (await cliente.get(f"{E}/aplicaciones/{apl['id']}/resultados", headers=admin)).json()
    motivo = next(p for p in res["grupos"][0]["preguntas"] if p["pregunta_id"] == "motivo")
    assert motivo["distribucion"] == {"Mejor oferta salarial": 1}
    # Un no invitado no puede responder.
    r = await cliente.post(
        f"{E}/aplicaciones/{apl['id']}/responder",
        json={"respuestas": {"motivo": "Otro", "r1": 3, "r2": 3}},
        headers=personas[1][1],
    )
    assert r.status_code == 404
