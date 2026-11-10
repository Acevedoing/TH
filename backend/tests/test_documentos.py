import uuid
from pathlib import Path

from sqlalchemy import select

from app.core.audit import AccesoSensible
from app.core.config import get_settings
from app.core.crypto import cifrar_bytes
from app.modules.documentos.models import Archivo
from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

D = "/api/v1/documentos"
F = "/api/v1/firmas"
PDF = b"%PDF-1.4\n% documento de prueba MARCA-SECRETA\n%%EOF"
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg=="


async def _tipos(cliente, headers):
    return {t["codigo"]: t["id"] for t in (await cliente.get(f"{D}/tipos", headers=headers)).json()}


async def _subir(cliente, headers, tipo, contenido=PDF, nombre="doc.pdf", esperado=201, **campos):
    r = await cliente.post(
        D,
        files={"archivo": (nombre, contenido, "application/pdf")},
        data={"tipo_documento_id": tipo, **{k: str(v) for k, v in campos.items()}},
        headers=headers,
    )
    assert r.status_code == esperado, r.text
    return r.json()


async def _titular(cliente, admin, c, email):
    u = await crear_usuario(cliente, admin, email, [{"rol": "COLABORADOR"}])
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"colaborador_id": c["id"]}, headers=admin)
    return await iniciar_sesion(cliente, email, "ClaveSegura123")


async def test_archivo_cifrado_en_disco_y_formatos(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    tipos = await _tipos(cliente, admin)
    a = await _subir(cliente, admin, tipos["CTR"], colaborador_id=c["id"])
    assert a["mime"] == "application/pdf" and a["tamano"] == len(PDF)

    r = await cliente.get(f"{D}/{a['id']}/contenido", headers=admin)
    assert r.content == PDF and r.headers["cache-control"] == "no-store"
    en_disco = list(Path(get_settings().almacenamiento_dir).rglob("*.bin"))
    assert en_disco and all(b"MARCA-SECRETA" not in p.read_bytes() for p in en_disco)

    r = await cliente.post(
        D,
        files={"archivo": ("x.pdf", b"MZ\x90\x00ejecutable", "application/pdf")},
        data={"tipo_documento_id": tipos["CTR"], "colaborador_id": c["id"]},
        headers=admin,
    )
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "archivo_invalido"


async def test_vencimientos(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    tipos = await _tipos(cliente, admin)
    await _subir(cliente, admin, tipos["LCO"], colaborador_id=c["id"], esperado=422)
    await _subir(cliente, admin, tipos["LCO"], colaborador_id=c["id"], vence_el="2026-12-01")
    r = (
        await cliente.get(
            f"{D}/por-vencer",
            params={"empresa_id": est["empresa"], "dias": 30, "hoy": "2026-11-15"},
            headers=admin,
        )
    ).json()
    assert len(r) == 1 and r[0]["dias_para_vencer"] == 16 and r[0]["colaborador_nombre"]


async def test_documento_sensible_exige_finalidad_y_permiso(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    tipos = await _tipos(cliente, admin)
    emo = await _subir(cliente, admin, tipos["EMO"], colaborador_id=c["id"], vence_el="2027-11-01")
    await _subir(cliente, admin, tipos["HV"], colaborador_id=c["id"])

    r = await cliente.get(f"{D}/{emo['id']}/contenido", headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "finalidad_requerida"
    assert (
        await cliente.get(
            f"{D}/{emo['id']}/contenido", params={"finalidad": "Seguimiento de restricciones"}, headers=admin
        )
    ).status_code == 200
    async with base_datos.sessionmaker() as sesion:
        assert (await sesion.scalar(select(AccesoSensible.recurso))) == "documento:EMO"

    await crear_usuario(cliente, admin, "gerente@empresa.com.co", [{"rol": "GERENCIA"}])
    gerente = await iniciar_sesion(cliente, "gerente@empresa.com.co", "ClaveSegura123")
    visibles = (await cliente.get(D, params={"colaborador_id": c["id"]}, headers=gerente)).json()
    assert [d["tipo"]["codigo"] for d in visibles] == ["HV"]
    assert (
        await cliente.get(f"{D}/{emo['id']}/contenido", params={"finalidad": "xxxxx"}, headers=gerente)
    ).status_code == 404


async def test_titular_carga_sus_soportes(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    tipos = await _tipos(cliente, admin)
    titular = await _titular(cliente, admin, c, "titular@empresa.com.co")
    await _subir(cliente, titular, tipos["TIT"], colaborador_id=c["id"])
    await _subir(cliente, titular, tipos["CTR"], colaborador_id=c["id"], esperado=403)


async def test_flujo_de_firma_con_evidencias(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    otro = await colaborador(cliente, admin, est["empresa"])  # aspirante: no puede firmar
    await contrato(cliente, admin, est, c["id"])
    tipos = await _tipos(cliente, admin)
    politica = await _subir(cliente, admin, tipos["POL"], empresa_id=est["empresa"])

    r = await post(
        cliente,
        f"{D}/{politica['id']}/firmas",
        {"colaborador_ids": [c["id"], otro["id"]], "mensaje": "Lea la política"},
        admin,
    )
    assert len(r["creadas"]) == 1 and r["omitidos"][0]["motivo"] == "No está activo"
    r = await post(cliente, f"{D}/{politica['id']}/firmas", {"colaborador_ids": [c["id"]]}, admin)
    assert r["creadas"] == [] and "Ya tiene" in r["omitidos"][0]["motivo"]

    titular = await _titular(cliente, admin, c, "firmante@empresa.com.co")
    pendientes = (await cliente.get(f"{F}/mias", headers=titular)).json()
    firma_id = pendientes[0]["id"]
    nombre = f"{c['nombres']} {c['apellidos']}"
    cuerpo = {"nombre_declarado": nombre, "firma_imagen": PNG, "acepto": True}

    r = await cliente.post(f"{F}/{firma_id}/firmar", json=cuerpo, headers=titular)
    assert r.json()["error"]["codigo"] == "documento_no_leido"
    assert (await cliente.get(f"{D}/{politica['id']}/contenido", headers=titular)).status_code == 200
    r = await cliente.post(
        f"{F}/{firma_id}/firmar", json={**cuerpo, "nombre_declarado": "Otra Persona"}, headers=titular
    )
    assert r.json()["error"]["codigo"] == "nombre_no_coincide"

    firmada = await post(
        cliente, f"{F}/{firma_id}/firmar", {**cuerpo, "nombre_declarado": nombre.upper()}, titular, 200
    )
    assert firmada["estado"] == "firmada" and firmada["visto_at"]

    constancia = (await cliente.get(f"{F}/{firma_id}/constancia", headers=titular)).json()
    assert constancia["integro"] and constancia["hash_al_solicitar"] == politica["sha256"]
    assert constancia["firma_imagen"] == PNG and "Ley 527" in constancia["marco_legal"]

    assert (await cliente.delete(f"{D}/{politica['id']}", headers=admin)).status_code == 422
    assert (await cliente.post(f"{F}/{firma_id}/anular", headers=admin)).status_code == 422
    cambios = (
        await cliente.get("/api/v1/auditoria", params={"tabla": "documento.solicitud_firma"}, headers=admin)
    ).json()["items"]
    assert all(c["despues"].get("firma_imagen") in (None, "***") for c in cambios)


async def test_documento_alterado_no_se_puede_firmar(cliente, admin, base_datos):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    await contrato(cliente, admin, est, c["id"])
    tipos = await _tipos(cliente, admin)
    doc = await _subir(cliente, admin, tipos["OSI"], colaborador_id=c["id"])
    await post(cliente, f"{D}/{doc['id']}/firmas", {"colaborador_ids": [c["id"]]}, admin)
    titular = await _titular(cliente, admin, c, "alterado@empresa.com.co")
    firma_id = (await cliente.get(f"{F}/mias", headers=titular)).json()[0]["id"]
    await cliente.get(f"{D}/{doc['id']}/contenido", headers=titular)

    async with base_datos.sessionmaker() as sesion:
        clave = await sesion.scalar(
            select(Archivo.clave_almacenamiento).where(Archivo.id == uuid.UUID(doc["id"]))
        )
    (Path(get_settings().almacenamiento_dir) / clave).write_bytes(
        cifrar_bytes(b"%PDF-1.4 contenido cambiado")
    )

    r = await cliente.post(
        f"{F}/{firma_id}/firmar",
        json={"nombre_declarado": f"{c['nombres']} {c['apellidos']}", "firma_imagen": PNG, "acepto": True},
        headers=titular,
    )
    assert r.status_code == 409 and r.json()["error"]["codigo"] == "documento_alterado"
