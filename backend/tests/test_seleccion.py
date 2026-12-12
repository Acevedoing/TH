from datetime import date, timedelta

from sqlalchemy import select

from app.modules.seleccion import service as seleccion
from app.modules.seleccion.models import Candidato
from tests.sprint1 import post
from tests.test_inicio import _equipo

S = "/api/v1/seleccion"
PUB = "/api/v1/publico/empleos"
HOY = date.today()
PDF = b"%PDF-1.4\n% hoja de vida de prueba\n%%EOF"
POLITICA = "Política de tratamiento de datos personales de la empresa de pruebas. " * 2


def _formulario(documento: str, **extra) -> dict:
    return {"tipo_documento": "CC", "numero_documento": documento, "nombres": "Sara", "apellidos": "Candidata",
            "email": "sara@correo.com", "celular": "3001234567", "ciudad": "Bogotá", "acepta_politica": "true", **extra}  # fmt: skip


def _hv(contenido: bytes = PDF) -> dict:
    return {"hoja_vida": ("hv.pdf", contenido, "application/pdf")}


async def test_vacante_portal_embudo_y_contratacion(cliente, admin, base_datos):
    est, jefe, c, trabajador, lider, _ = await _equipo(cliente, admin)
    e = est["empresa"]
    vacante = await post(cliente, f"{S}/vacantes", {
        "empresa_id": e, "cargo_id": est["cargo"], "area_id": est["area"], "sede_id": est["sede"], "responsable_id": jefe["id"],
        "titulo": "Técnico de mantenimiento", "descripcion": "Mantenimiento preventivo y correctivo de equipos industriales.",
        "salario_min": "2200000", "salario_max": "2600000", "mostrar_salario": True,
    }, admin)  # fmt: skip
    assert vacante["estado"] == "borrador" and len(vacante["codigo"]) == 8
    await post(
        cliente,
        f"{S}/vacantes",
        {"empresa_id": e, "cargo_id": est["cargo"], "titulo": "X", "descripcion": "y"},
        lider,
        403,
    )

    # En borrador no aparece en el portal; publicada sí, sin datos internos.
    assert (await cliente.get(PUB)).json() == []
    await post(cliente, f"{S}/vacantes/{vacante['id']}/publicar", {}, admin, 200)
    publicas = (await cliente.get(PUB)).json()
    assert [p["codigo"] for p in publicas] == [vacante["codigo"]]
    assert publicas[0]["salario"] == "$2.200.000 a $2.600.000" and publicas[0]["ciudad"] == "Bogotá"
    assert "responsable_id" not in publicas[0] and "id" not in publicas[0]

    # Sin política publicada no se puede postular.
    url = f"{PUB}/{vacante['codigo']}/postular"
    r = await cliente.post(url, data=_formulario("52000001"), files=_hv())
    assert r.status_code == 422 and "política" in r.json()["error"]["mensaje"]
    await post(cliente, "/api/v1/habeas-data/politicas", {"numero_version": "1.0", "texto": POLITICA, "vigente_desde": HOY.isoformat()}, admin)  # fmt: skip
    assert (await cliente.get(f"{PUB}/politica-datos")).json()["numero_version"] == "1.0"

    # Validaciones del formulario público.
    r = await cliente.post(url, data=_formulario("52000001", acepta_politica="false"), files=_hv())
    assert r.status_code == 422
    r = await cliente.post(url, data=_formulario("52000001"), files=_hv(b"\x89PNG\r\n\x1a\nimagen"))
    assert r.status_code == 422 and "PDF" in r.json()["error"]["mensaje"]
    r = await cliente.post(url, data=_formulario("52000001", sitio_web="http://spam"), files=_hv())
    assert r.status_code == 201  # el robot cree que funcionó, pero no se guarda nada

    r = await cliente.post(
        url, data=_formulario("52000001", presentacion="Tengo 5 años de experiencia"), files=_hv()
    )
    assert r.status_code == 201, r.text
    assert (await cliente.post(url, data=_formulario("52000001"), files=_hv())).status_code == 409
    await cliente.post(
        url, data=_formulario("52000002", nombres="Pedro", email="pedro@correo.com"), files=_hv()
    )

    # Los datos de contacto y el documento quedan cifrados en la base de datos.
    async with base_datos.sessionmaker() as session:
        crudo = (await session.execute(select(Candidato.numero_documento_hash))).scalars().all()
    assert len(crudo) == 2 and all("52000001" not in h for h in crudo)

    lista = (await cliente.get(f"{S}/vacantes/{vacante['id']}/postulaciones", headers=admin)).json()
    assert len(lista) == 2 and {p["estado"] for p in lista} == {"recibida"}
    sara = next(p for p in lista if p["documento"] == "CC 52000001")
    pedro = next(p for p in lista if p["documento"] == "CC 52000002")
    assert sara["email"] == "sara@correo.com" and sara["tiene_hoja_vida"] and sara["presentacion"]
    assert (await cliente.get(f"{S}/vacantes", params={"empresa_id": e}, headers=admin)).json()[0][
        "embudo"
    ] == {"recibida": 2}

    # Bandeja de Talento Humano: postulaciones nuevas.
    bandeja = (await cliente.get("/api/v1/inicio/pendientes", params={"empresa_id": e}, headers=admin)).json()
    assert any(p["tipo"] == "seleccion" and "2 postulaciones nuevas" in p["titulo"] for p in bandeja)

    # Embudo: el descarte exige motivo; contratar solo con «convertir».
    await post(cliente, f"{S}/postulaciones/{pedro['id']}/estado", {"estado": "descartada"}, admin, 422)
    await post(cliente, f"{S}/postulaciones/{pedro['id']}/estado", {"estado": "contratada"}, admin, 422)
    await post(cliente, f"{S}/postulaciones/{pedro['id']}/estado", {"estado": "descartada", "motivo": "No cumple la experiencia"}, admin, 200)  # fmt: skip
    await post(cliente, f"{S}/postulaciones/{sara['id']}/estado", {"estado": "entrevista"}, admin, 200)

    # El responsable de la vacante (líder) ve solo su vacante, entrevista y califica, pero no mueve el embudo.
    assert [
        v["id"] for v in (await cliente.get(f"{S}/vacantes", params={"empresa_id": e}, headers=lider)).json()
    ] == [vacante["id"]]
    assert (await cliente.get(f"{S}/vacantes", params={"empresa_id": e}, headers=trabajador)).json() == []
    assert (await cliente.get(f"{S}/postulaciones/{sara['id']}", headers=trabajador)).status_code == 404
    bandeja = (await cliente.get("/api/v1/inicio/pendientes", headers=lider)).json()
    assert any(p["tipo"] == "seleccion" and "1 candidato para entrevistar" in p["titulo"] for p in bandeja)
    detalle = await post(cliente, f"{S}/postulaciones/{sara['id']}/notas", {"tipo": "entrevista", "texto": "Buena actitud y experiencia", "calificacion": 4}, lider)  # fmt: skip
    assert detalle["puntaje"] == 4 and detalle["notas"][0]["autor_nombre"]
    await post(cliente, f"{S}/postulaciones/{sara['id']}/estado", {"estado": "oferta"}, lider, 403)
    hv = await cliente.get(f"{S}/postulaciones/{sara['id']}/hoja-vida", headers=lider)
    assert hv.status_code == 200 and hv.content == PDF

    # Convertir en colaborador: crea ficha, contrato con onboarding y lleva la hoja de vida al expediente.
    await post(cliente, f"{S}/postulaciones/{sara['id']}/estado", {"estado": "oferta"}, admin, 200)
    convertido = await post(cliente, f"{S}/postulaciones/{sara['id']}/convertir", {
        "fecha_nacimiento": "1994-04-12", "sexo": "F", "fecha_inicio": (HOY + timedelta(days=7)).isoformat(),
        "salario": "2400000", "horas_semanales": "42", "periodo_prueba_dias": 60,
    }, admin)  # fmt: skip
    colaborador = (
        await cliente.get(f"/api/v1/colaboradores/{convertido['colaborador_id']}", headers=admin)
    ).json()
    assert (colaborador["nombres"], colaborador["numero_documento"], colaborador["email_personal"]) == (
        "Sara",
        "52000001",
        "sara@correo.com",
    )
    contrato = (await cliente.get(f"/api/v1/contratos/{convertido['contrato_id']}", headers=admin)).json()
    assert (contrato["jefe_inmediato_id"], contrato["area_id"], contrato["salario"]) == (
        jefe["id"],
        est["area"],
        "2400000.00",
    )
    archivos = (
        await cliente.get(
            "/api/v1/documentos", params={"colaborador_id": convertido["colaborador_id"]}, headers=admin
        )
    ).json()
    assert any(a["nombre_original"].startswith("Hoja de vida") for a in archivos)
    procesos = (
        await cliente.get("/api/v1/ciclo-vida/procesos", params={"empresa_id": e}, headers=admin)
    ).json()
    assert any(p["colaborador_id"] == convertido["colaborador_id"] for p in procesos)
    v = (await cliente.get(f"{S}/vacantes/{vacante['id']}", headers=admin)).json()
    assert v["estado"] == "cubierta" and v["embudo"] == {"contratada": 1, "descartada": 1}
    assert (await cliente.get(PUB)).json() == []  # cubierta: sale del portal

    # Depuración: el descartado sin autorización para futuras vacantes se anonimiza al vencer el plazo.
    async with base_datos.sessionmaker() as session:
        assert await seleccion.depurar(session, HOY) == 0  # aún en plazo
        assert (
            await seleccion.depurar(session, HOY + timedelta(days=400)) == 1
        )  # la contratada nunca se depura
    pedro = (await cliente.get(f"{S}/postulaciones/{pedro['id']}", headers=admin)).json()
    assert (pedro["nombre"], pedro["email"], pedro["documento"], pedro["tiene_hoja_vida"]) == (
        "Candidato depurado",
        None,
        None,
        False,
    )
    assert pedro["estado"] == "descartada"


async def test_supresion_a_solicitud_del_candidato(cliente, admin):
    est, jefe, *_ = await _equipo(cliente, admin)
    await post(cliente, "/api/v1/habeas-data/politicas", {"numero_version": "1.0", "texto": POLITICA, "vigente_desde": HOY.isoformat()}, admin)  # fmt: skip
    vacante = await post(cliente, f"{S}/vacantes", {"empresa_id": est["empresa"], "cargo_id": est["cargo"], "titulo": "Auxiliar de bodega",
                                                    "descripcion": "Recepción, almacenamiento y despacho de mercancía."}, admin)  # fmt: skip
    await post(cliente, f"{S}/vacantes/{vacante['id']}/publicar", {}, admin, 200)
    r = await cliente.post(
        f"{PUB}/{vacante['codigo'].lower()}/postular",
        data=_formulario("52000009", acepta_futuras="true"),
        files=_hv(),
    )
    assert r.status_code == 201
    p = (await cliente.get(f"{S}/vacantes/{vacante['id']}/postulaciones", headers=admin)).json()[0]
    assert p["acepta_futuras"]
    assert (await cliente.post(f"{S}/postulaciones/{p['id']}/suprimir", headers=admin)).status_code == 204
    p = (await cliente.get(f"{S}/postulaciones/{p['id']}", headers=admin)).json()
    assert (p["nombre"], p["estado"], p["tiene_hoja_vida"]) == ("Candidato depurado", "retirada", False)
    # Cerrada, la vacante ya no recibe postulaciones.
    await post(cliente, f"{S}/vacantes/{vacante['id']}/cerrar", {}, admin, 200)
    assert (await cliente.get(f"{PUB}/{vacante['codigo']}")).status_code == 404
    assert jefe["id"]


async def test_limite_de_postulaciones_por_ip(cliente, admin, base_datos, monkeypatch):
    from app.core.config import get_settings
    from app.modules.seleccion.models import Postulacion

    monkeypatch.setattr(get_settings(), "portal_max_postulaciones_ip_hora", 2)
    est, *_ = await _equipo(cliente, admin)
    await post(cliente, "/api/v1/habeas-data/politicas", {"numero_version": "1.0", "texto": POLITICA, "vigente_desde": HOY.isoformat()}, admin)  # fmt: skip
    vacante = await post(cliente, f"{S}/vacantes", {"empresa_id": est["empresa"], "cargo_id": est["cargo"], "titulo": "Auxiliar de bodega",
                                                    "descripcion": "Recepción, almacenamiento y despacho de mercancía."}, admin)  # fmt: skip
    await post(cliente, f"{S}/vacantes/{vacante['id']}/publicar", {}, admin, 200)
    url = f"{PUB}/{vacante['codigo']}/postular"
    for documento in ("52100001", "52100002"):
        assert (await cliente.post(url, data=_formulario(documento), files=_hv())).status_code == 201
    r = await cliente.post(url, data=_formulario("52100003"), files=_hv())
    assert r.status_code == 429 and r.json()["error"]["codigo"] == "demasiadas_solicitudes"
    assert 0 < int(r.headers["Retry-After"]) <= 3600 and "minutos" in r.json()["error"]["mensaje"]
    # Se guarda solo la huella (HMAC) de la IP, nunca la IP en claro.
    async with base_datos.sessionmaker() as session:
        huellas = set((await session.execute(select(Postulacion.ip_hash))).scalars())
    assert len(huellas) == 1 and len(next(iter(huellas))) == 64 and "127.0.0.1" not in huellas
    assert (
        await cliente.get(f"{S}/vacantes/{vacante['id']}/postulaciones", headers=admin)
    ).json().__len__() == 2
