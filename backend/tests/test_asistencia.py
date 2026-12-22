from datetime import date, timedelta

import pytest

from app.reglas_legales.festivos import festivos_colombia
from tests.sprint1 import post
from tests.test_inicio import T, _equipo

HOY = date.today()


def _dia_ordinario(hoy: date) -> date | None:
    """Día de la última semana (lo que mira la bandeja) seguido de otros dos, los tres sin domingos ni festivos."""
    for atras in (3, 4, 5, 6, 7, 2):
        dias = [hoy - timedelta(days=atras - n) for n in range(3)]
        if all(d.weekday() != 6 and d not in {f.fecha for f in festivos_colombia(d.year)} for d in dias):
            return dias[0]
    return None


_ORDINARIO = _dia_ordinario(HOY)
DIA = _ORDINARIO or HOY - timedelta(days=3)
SIGUIENTE = DIA + timedelta(days=1)


async def _manual(cliente, token, colaborador_id, tipo, instante):
    return await post(cliente, f"{T}/marcaciones/manual",
                      {"colaborador_id": colaborador_id, "tipo": tipo, "instante": instante, "motivo": "Olvidó marcar"}, token)  # fmt: skip


async def test_marcacion_qr_y_geocerca(cliente, admin):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    punto = await post(cliente, f"{T}/puntos-marcacion", {"empresa_id": est["empresa"], "nombre": "Portería principal",
                                                          "latitud": "4.600000", "longitud": "-74.080000", "radio_m": 100}, admin)  # fmt: skip
    await post(cliente, f"{T}/puntos-marcacion", {"empresa_id": est["empresa"], "nombre": "Sin radio", "latitud": "4.6"}, admin, 422)  # fmt: skip
    await post(
        cliente, f"{T}/puntos-marcacion", {"empresa_id": est["empresa"], "nombre": "Otro"}, trabajador, 403
    )

    # QR rotativo: el token vigente sirve; uno inventado no.
    qr = (await cliente.get(f"{T}/puntos-marcacion/{punto['id']}/qr", headers=admin)).json()
    assert (
        qr["url"].endswith(f"/marcar?p={punto['id']}&t={qr['token']}") and 0 < qr["expira_en_segundos"] <= 120
    )
    r = await post(
        cliente,
        f"{T}/marcaciones",
        {"metodo": "qr", "punto_id": punto["id"], "token": "falso"},
        trabajador,
        422,
    )
    assert r["error"]["codigo"] == "qr_vencido"
    entrada = await post(
        cliente,
        f"{T}/marcaciones",
        {"metodo": "qr", "punto_id": punto["id"], "token": qr["token"]},
        trabajador,
    )
    assert (entrada["tipo"], entrada["metodo"], entrada["punto"]) == ("entrada", "qr", "Portería principal")
    estado = (await cliente.get(f"{T}/marcaciones/mias", params={"desde": HOY.isoformat(), "hasta": HOY.isoformat()}, headers=trabajador)).json()  # fmt: skip
    assert estado["dentro"] and estado["siguiente"] == "salida" and len(estado["marcas"]) == 1

    # Geocerca: lejos se rechaza; cerca se acepta y no se guardan coordenadas, solo la distancia.
    r = await post(
        cliente, f"{T}/marcaciones", {"metodo": "gps", "latitud": 4.61, "longitud": -74.08}, trabajador, 422
    )
    assert r["error"]["codigo"] == "fuera_de_geocerca"
    salida = await post(
        cliente, f"{T}/marcaciones", {"metodo": "gps", "latitud": 4.6003, "longitud": -74.08}, trabajador
    )
    assert (salida["tipo"], salida["metodo"]) == ("salida", "gps") and 25 < salida["distancia_m"] < 40
    assert "latitud" not in salida
    # Dos salidas seguidas en el mismo minuto: duplicado.
    await post(cliente, f"{T}/marcaciones", {"metodo": "gps", "latitud": 4.6003, "longitud": -74.08, "tipo": "salida"}, trabajador, 409)  # fmt: skip
    assert jefe["id"] and lider


@pytest.mark.skipif(
    _ORDINARIO is None,
    reason="Semana con festivos: no hay tres días ordinarios seguidos sin recargo dominical",
)
async def test_jornadas_aprobacion_y_tablero(cliente, admin):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    m = DIA.isoformat()
    # 07:00–17:00 = 10 h; jornada pactada 42 h / 5 días = 8,4 h → 1,6 h por encima.
    await _manual(cliente, lider, c["id"], "entrada", f"{m}T07:00:00")
    await _manual(cliente, lider, c["id"], "salida", f"{m}T17:00:00")
    # Turno nocturno del día siguiente, de 22:00 a 06:00: 8 h ordinarias con recargo nocturno.
    await _manual(cliente, lider, c["id"], "entrada", f"{SIGUIENTE.isoformat()}T22:00:00")
    await _manual(
        cliente, lider, c["id"], "salida", f"{(SIGUIENTE + timedelta(days=1)).isoformat()}T06:00:00"
    )
    r = await cliente.post(f"{T}/marcaciones/manual", json={"colaborador_id": c["id"], "tipo": "entrada", "instante": f"{m}T08:00:00", "motivo": "Yo mismo"}, headers=trabajador)  # fmt: skip
    assert r.status_code == 403  # el colaborador no corrige sus propias marcas

    q = {"desde": DIA.isoformat(), "hasta": SIGUIENTE.isoformat()}
    jornadas = {j["fecha"]: j for j in (await cliente.get(f"{T}/jornadas", params=q, headers=lider)).json()}
    dia, noche = jornadas[m], jornadas[SIGUIENTE.isoformat()]
    assert (dia["horas"], dia["ordinarias"], dia["extra"], dia["incompleta"]) == (
        "10.00",
        "8.40",
        "1.60",
        False,
    )
    assert (noche["intervalos"], noche["horas"], noche["extra"]) == ([["22:00", "06:00"]], "8.00", "0")

    # La jornada con horas de más llega a la bandeja del jefe.
    pendientes = (await cliente.get("/api/v1/inicio/pendientes", headers=lider)).json()
    assert any(p["tipo"] == "jornada" and p["fecha"] == m for p in pendientes)
    await post(cliente, f"{T}/jornadas/aprobar", {"colaborador_id": c["id"], "fecha": m}, trabajador, 403)

    aprobada = await post(
        cliente, f"{T}/jornadas/aprobar", {"colaborador_id": c["id"], "fecha": m}, lider, 200
    )
    assert aprobada["aprobada"] and aprobada["extra_autorizada"]
    await post(cliente, f"{T}/jornadas/aprobar", {"colaborador_id": c["id"], "fecha": m}, lider, 409)
    await post(cliente, f"{T}/jornadas/aprobar", {"colaborador_id": c["id"], "fecha": SIGUIENTE.isoformat(), "incluir_extra": False}, lider, 200)  # fmt: skip
    assert not any(
        p["tipo"] == "jornada" for p in (await cliente.get("/api/v1/inicio/pendientes", headers=lider)).json()
    )

    # Registros generados: la hora ordinaria diurna no es novedad; la extra y el recargo nocturno sí.
    horas = (await cliente.get(f"{T}/horas", params={"colaborador_id": c["id"]}, headers=admin)).json()
    conceptos = sorted(
        (h["es_extra"], tuple(sorted(k for k, v in h["calculo"]["horas"].items() if v != "0"))) for h in horas
    )
    assert conceptos == [(False, ("RN",)), (True, ("HED",))]
    extra = next(h for h in horas if h["es_extra"])
    assert (extra["hora_inicio"], extra["hora_fin"], extra["calculo"]["total_horas"]) == (
        "15:24:00",
        "17:00:00",
        "1.60",
    )

    # Una marca de un día aprobado ya no se anula.
    marcas = (await cliente.get(f"{T}/marcaciones/mias", params=q, headers=trabajador)).json()["marcas"]
    r = await post(
        cliente, f"{T}/marcaciones/{marcas[-1]['id']}/anular", {"motivo": "Marca equivocada"}, lider, 422
    )
    assert "aprobada" in r["error"]["mensaje"]

    # Tablero: planta, asistencia y ausentismo con una incapacidad.
    eps = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS"}, admin
    )
    await post(cliente, f"{T}/incapacidades", {"colaborador_id": c["id"], "origen": "comun", "tipo": "enfermedad_general",
                                               "fecha_inicio": DIA.isoformat(), "fecha_fin": DIA.isoformat(),
                                               "entidad_id": eps["id"]}, admin)  # fmt: skip
    q = {
        "empresa_id": est["empresa"],
        "desde": (HOY - timedelta(days=60)).isoformat(),
        "hasta": HOY.isoformat(),
    }
    t = (await cliente.get("/api/v1/analitica/tablero", params=q, headers=admin)).json()
    assert (t["planta"]["activos"], t["planta"]["por_area"], t["planta"]["por_sexo"]) == (
        2,
        {"Operaciones": 2},
        {"Mujeres": 2},
    )
    assert (t["asistencia"]["jornadas_aprobadas"], t["asistencia"]["horas_extra_aprobadas"], t["asistencia"]["marcas_manuales"]) == (2, "1.60", 4)  # fmt: skip
    assert t["ausentismo"]["por_causa"] == {"Incapacidad": "8.40"} and t["ausentismo"]["eventos"] == 1
    assert t["ausentismo"]["ia"] is not None and float(t["ausentismo"]["ia"]) > 0
    assert t["rotacion"]["retiros"] == 0 and len(t["tendencia"]) == 12
    assert t["clima"]["aviso"] and t["clima"]["enps"] is None
    otra = await post(
        cliente, "/api/v1/organizacion/areas", {"empresa_id": est["empresa"], "nombre": "Ventas"}, admin
    )
    vacio = (
        await cliente.get("/api/v1/analitica/tablero", params={**q, "area_id": otra["id"]}, headers=admin)
    ).json()
    assert (vacio["area"], vacio["planta"]["activos"], vacio["ausentismo"]["ia"]) == ("Ventas", 0, None)
    assert (await cliente.get("/api/v1/analitica/tablero", params=q, headers=lider)).status_code == 403
    assert jefe["id"]
