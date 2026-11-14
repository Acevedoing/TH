from datetime import date, timedelta

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select

from app.core.audit import Cambio
from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

K = "/api/v1/comites"


async def _empresa(cliente, admin, n):
    est = await estructura(cliente, admin)
    personas = []
    for _ in range(n):
        c = await colaborador(cliente, admin, est["empresa"])
        await contrato(cliente, admin, est, c["id"])
        personas.append(c)
    return est, personas


async def _usuario(cliente, admin, email, persona, roles=("COLABORADOR",)):
    u = await crear_usuario(cliente, admin, email, [{"rol": r} for r in roles])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": persona["id"]}, headers=admin)
    return await iniciar_sesion(cliente, email, "ClaveSegura123")


async def test_copasst_conformacion_eleccion_secreta_y_reunion(cliente, admin, base_datos):
    hoy = date.today()
    est, p = await _empresa(cliente, admin, 10)
    r = await cliente.post(
        K,
        json={"empresa_id": est["empresa"], "tipo": "vigia_sst", "periodo_desde": "2026-01-15"},
        headers=admin,
    )
    assert r.status_code == 422  # con 10 trabajadores corresponde COPASST
    copasst = await post(
        cliente, K, {"empresa_id": est["empresa"], "tipo": "copasst", "periodo_desde": "2026-01-15"}, admin
    )
    assert copasst["periodo_hasta"] == "2028-01-14" and copasst["conformacion"]["por_parte"] == 1
    assert len(copasst["conformacion"]["faltantes"]) == 4
    r = await cliente.post(
        K,
        json={"empresa_id": est["empresa"], "tipo": "copasst", "periodo_desde": "2026-06-01"},
        headers=admin,
    )
    assert r.status_code == 409  # traslapa con el vigente

    for persona, calidad in ((p[0], "principal"), (p[1], "suplente")):
        await post(
            cliente,
            f"{K}/{copasst['id']}/miembros",
            {
                "colaborador_id": persona["id"],
                "representacion": "empleador",
                "calidad": calidad,
                "desde": "2026-01-15",
            },
            admin,
            200,
        )
    r = await cliente.post(
        f"{K}/{copasst['id']}/miembros",
        json={
            "colaborador_id": p[2]["id"],
            "representacion": "empleador",
            "calidad": "principal",
            "desde": "2026-01-15",
        },
        headers=admin,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "cupo_completo"

    # Elección de los representantes de los trabajadores.
    eleccion = await post(
        cliente,
        f"{K}/{copasst['id']}/elecciones",
        {
            "fecha_convocatoria": (hoy - timedelta(days=10)).isoformat(),
            "votacion_desde": (hoy - timedelta(days=2)).isoformat(),
            "votacion_hasta": hoy.isoformat(),
        },
        admin,
    )
    for persona in p[3:6]:
        eleccion = await post(
            cliente,
            f"{K}/elecciones/{eleccion['id']}/candidatos",
            {"colaborador_id": persona["id"]},
            admin,
            200,
        )
    a, b, _ = (
        c["id"]
        for c in sorted(eleccion["candidatos"], key=lambda c: [x["id"] for x in p].index(c["colaborador_id"]))
    )
    votantes = [await _usuario(cliente, admin, f"v{i}@empresa.com.co", p[6 + i]) for i in range(4)]
    r = await cliente.post(
        f"{K}/elecciones/{eleccion['id']}/votar", json={"candidato_id": a}, headers=votantes[0]
    )
    assert r.status_code == 422  # aún no se abre la votación
    await post(cliente, f"{K}/elecciones/{eleccion['id']}/abrir", {}, admin, 200)
    for token, voto in zip(votantes, (a, a, b, None), strict=True):
        r = await cliente.post(
            f"{K}/elecciones/{eleccion['id']}/votar", json={"candidato_id": voto}, headers=token
        )
        assert r.status_code == 204, r.text
    r = await cliente.post(
        f"{K}/elecciones/{eleccion['id']}/votar", json={"candidato_id": b}, headers=votantes[0]
    )
    assert r.status_code == 409  # no se vota dos veces
    [mia] = (await cliente.get(f"{K}/votaciones/mias", headers=votantes[0])).json()
    assert mia["ya_voto"] and all(c["votos"] is None for c in mia["candidatos"])  # sin parciales

    # Secreto del voto: ninguna tabla une a la persona con su voto, y el conteo no se audita.
    async with base_datos.engine.connect() as conn:
        columnas = await conn.run_sync(
            lambda c: {
                x["name"]
                for x in sa_inspect(c).get_columns(
                    "votante", schema="comites" if c.dialect.name == "postgresql" else None
                )
            }
        )
        assert columnas == {"id", "eleccion_id", "colaborador_id", "fecha"}
    async with base_datos.sessionmaker() as sesion:
        cambios = (await sesion.execute(select(Cambio.tabla, Cambio.operacion))).all()
        assert ("comites.candidato", "UPDATE") not in cambios and not any(
            t == "comites.votante" for t, _ in cambios
        )
    escrutada = await post(cliente, f"{K}/elecciones/{eleccion['id']}/escrutar", {}, admin, 200)
    assert escrutada["resultado"]["votantes"] == 4 and escrutada["resultado"]["en_blanco"] == 1
    assert [c["votos"] for c in escrutada["candidatos"]] == [2, 1, 0]
    r = await cliente.post(
        f"{K}/elecciones/{eleccion['id']}/votar", json={"candidato_id": a}, headers=votantes[1]
    )
    assert r.status_code == 422  # el escrutinio cierra la votación
    assert [(e["votos"], e["calidad"]) for e in escrutada["resultado"]["elegidos"]] == [
        (2, "principal"),
        (1, "suplente"),
    ]

    [comite] = (await cliente.get(K, params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert comite["conformacion"]["completo"] and comite["reunion_atrasada"]  # sin reuniones desde enero
    miembros = {m["colaborador_id"]: m["id"] for m in comite["miembros"]}

    reunion = await post(
        cliente,
        f"{K}/{copasst['id']}/reuniones",
        {
            "fecha": hoy.isoformat(),
            "asistentes": [miembros[p[0]["id"]], miembros[p[3]["id"]]],
            "acta": "Revisión de la matriz de peligros y de los accidentes del mes.",
            "compromisos": [
                {
                    "descripcion": "Inspección de extintores",
                    "responsable_id": p[3]["id"],
                    "fecha_compromiso": hoy.isoformat(),
                }
            ],
        },
        admin,
    )
    assert reunion["quorum"] and reunion["acta"].startswith("Revisión")
    r = await cliente.post(
        f"{K}/compromisos/{reunion['compromisos'][0]['id']}/cumplir",
        json={"cumplido_el": hoy.isoformat(), "evidencia": "Informe de inspección"},
        headers=admin,
    )
    assert r.status_code == 204
    [comite] = (await cliente.get(K, params={"empresa_id": est["empresa"]}, headers=admin)).json()
    assert not comite["reunion_atrasada"]


async def test_convivencia_confidencial(cliente, admin, base_datos):
    hoy = date.today()
    est, p = await _empresa(cliente, admin, 3)
    comite = await post(
        cliente,
        K,
        {"empresa_id": est["empresa"], "tipo": "convivencia", "periodo_desde": "2026-02-01"},
        admin,
    )
    assert comite["conformacion"]["por_parte"] == 1  # menos de 20 trabajadores
    miembro = (
        await post(
            cliente,
            f"{K}/{comite['id']}/miembros",
            {
                "colaborador_id": p[0]["id"],
                "representacion": "trabajadores",
                "calidad": "principal",
                "desde": "2026-02-01",
            },
            admin,
            200,
        )
    )["miembros"][0]
    token_comite = await _usuario(cliente, admin, "ccl@empresa.com.co", p[0], roles=("COMITE_CONVIVENCIA",))

    # Ni siquiera Talento Humano ve las actas ni los casos.
    assert (await cliente.get(f"{K}/{comite['id']}/reuniones", headers=admin)).status_code == 403
    assert (
        await cliente.get(f"{K}/convivencia/casos", params={"empresa_id": est["empresa"]}, headers=admin)
    ).status_code == 403
    reunion = await post(
        cliente,
        f"{K}/{comite['id']}/reuniones",
        {
            "fecha": hoy.isoformat(),
            "asistentes": [miembro["id"]],
            "acta": "Sesión ordinaria: seguimiento de casos.",
        },
        token_comite,
    )
    assert reunion["acta"].startswith("Sesión")

    caso = await post(
        cliente,
        f"{K}/convivencia/casos",
        {
            "comite_id": comite["id"],
            "fecha_recepcion": hoy.isoformat(),
            "descripcion": "Queja por trato irrespetuoso reiterado.",
            "partes": "Quejoso y queja anónimos en el ejemplo",
        },
        token_comite,
    )
    assert caso["radicado"] == f"CCL-{hoy.year}-001" and caso["estado"] == "recibido"
    caso = await post(
        cliente,
        f"{K}/convivencia/casos/{caso['id']}/actuaciones",
        {
            "estado": "conciliado",
            "actuacion": "Acuerdo de convivencia firmado por las partes.",
            "fecha": hoy.isoformat(),
        },
        token_comite,
        200,
    )
    assert caso["fecha_cierre"] == hoy.isoformat()
    r = await cliente.post(
        f"{K}/convivencia/casos/{caso['id']}/actuaciones",
        json={"estado": "en_tramite", "actuacion": "Reapertura", "fecha": hoy.isoformat()},
        headers=token_comite,
    )
    assert r.status_code == 422  # cerrado

    async with base_datos.engine.connect() as conn:
        fila = (
            await conn.execute(
                consulta_cruda(conn, "comites.caso_convivencia", "descripcion", "partes", "actuaciones")
            )
        ).one()
        acta = (await conn.execute(consulta_cruda(conn, "comites.reunion_comite", "acta"))).scalar_one()
    for valor in (*fila, acta):
        crudo = valor if isinstance(valor, bytes) else valor.encode()
        assert b"irrespetuoso" not in crudo and b"Acuerdo" not in crudo and b"Sesi" not in crudo
