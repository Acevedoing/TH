import uuid

import pytest
from sqlalchemy import select

from app.core.audit import BorradoFisicoProhibido
from app.modules.seguridad.models import Usuario
from tests.conftest import crear_usuario, iniciar_sesion


async def test_colaborador_no_puede_administrar_usuarios(cliente, admin):
    await crear_usuario(cliente, admin, "ana@empresa.com.co", [{"rol": "COLABORADOR"}])
    ana = await iniciar_sesion(cliente, "ana@empresa.com.co", "ClaveSegura123")

    r = await cliente.get("/api/v1/usuarios", headers=ana)
    assert r.status_code == 403 and r.json()["error"]["codigo"] == "sin_permiso"
    me = (await cliente.get("/api/v1/auth/me", headers=ana)).json()
    assert me["permisos"]["novedades:solicitar"] == ["propio"]


async def test_alcance_se_otorga_en_la_asignacion(cliente, admin):
    sede = str(uuid.uuid4())
    await crear_usuario(
        cliente,
        admin,
        "lider@empresa.com.co",
        [{"rol": "LIDER_PROCESO"}, {"rol": "GERENCIA", "alcance": "sede", "alcance_ref_id": sede}],
    )
    lider = await iniciar_sesion(cliente, "lider@empresa.com.co", "ClaveSegura123")
    permisos = (await cliente.get("/api/v1/auth/me", headers=lider)).json()["permisos"]
    assert permisos["novedades:aprobar"] == ["equipo", "sede"]
    assert permisos["analitica:ver"] == ["sede"]
    # parametros:leer solo exige alcance propio, así que GERENCIA@sede basta.
    assert (await cliente.get("/api/v1/parametros", headers=lider)).status_code == 200


async def test_alcance_sede_exige_referencia(cliente, admin):
    r = await cliente.post(
        "/api/v1/usuarios",
        json={
            "email": "x@empresa.com.co",
            "nombre": "X",
            "password": "ClaveSegura123",
            "roles": [{"rol": "GERENCIA", "alcance": "sede"}],
        },
        headers=admin,
    )
    assert r.status_code == 422


async def test_email_duplicado_y_rol_inexistente(cliente, admin):
    await crear_usuario(cliente, admin, "dup@empresa.com.co", [{"rol": "COLABORADOR"}])
    base = {"nombre": "Dup", "password": "ClaveSegura123"}
    r = await cliente.post(
        "/api/v1/usuarios",
        json={**base, "email": "DUP@empresa.com.co", "roles": [{"rol": "COLABORADOR"}]},
        headers=admin,
    )
    assert r.status_code == 409
    r = await cliente.post(
        "/api/v1/usuarios",
        json={**base, "email": "otro@empresa.com.co", "roles": [{"rol": "NO_EXISTE"}]},
        headers=admin,
    )
    assert r.status_code == 422


async def test_desactivar_usuario_cierra_sus_sesiones(cliente, admin):
    u = await crear_usuario(cliente, admin, "temp@empresa.com.co", [{"rol": "COLABORADOR"}])
    token = await iniciar_sesion(cliente, "temp@empresa.com.co", "ClaveSegura123")
    r = await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"activo": False}, headers=admin)
    assert r.status_code == 200 and r.json()["activo"] is False
    assert (await cliente.get("/api/v1/auth/me", headers=token)).status_code == 401


async def test_no_puede_desactivarse_ni_quitar_el_ultimo_admin(cliente, admin):
    yo = (await cliente.get("/api/v1/auth/me", headers=admin)).json()["id"]
    r = await cliente.patch(f"/api/v1/usuarios/{yo}", json={"activo": False}, headers=admin)
    assert r.status_code == 422
    r = await cliente.put(f"/api/v1/usuarios/{yo}/roles", json=[{"rol": "COLABORADOR"}], headers=admin)
    assert r.status_code == 422


async def test_reemplazar_roles_queda_en_auditoria(cliente, admin):
    u = await crear_usuario(cliente, admin, "rot@empresa.com.co", [{"rol": "COLABORADOR"}])
    r = await cliente.put(
        f"/api/v1/usuarios/{u['id']}/roles",
        json=[{"rol": "HSEQ_SST"}, {"rol": "COLABORADOR"}],
        headers=admin,
    )
    assert r.status_code == 200
    assert {a["rol"] for a in r.json()["roles"]} == {"HSEQ_SST", "COLABORADOR"}

    r = await cliente.put(f"/api/v1/usuarios/{u['id']}/roles", json=[{"rol": "HSEQ_SST"}], headers=admin)
    assert [a["rol"] for a in r.json()["roles"]] == ["HSEQ_SST"]

    cambios = (
        await cliente.get("/api/v1/auditoria", params={"tabla": "seguridad.usuario_rol"}, headers=admin)
    ).json()["items"]
    assert {c["operacion"] for c in cambios} == {"INSERT", "DELETE"}


async def test_auditoria_registra_autor_y_enmascara_password(cliente, admin):
    u = await crear_usuario(cliente, admin, "audit@empresa.com.co", [{"rol": "COLABORADOR"}])
    yo = (await cliente.get("/api/v1/auth/me", headers=admin)).json()["id"]
    await cliente.patch(f"/api/v1/usuarios/{u['id']}", json={"nombre": "Nombre Nuevo"}, headers=admin)

    cambios = (await cliente.get("/api/v1/auditoria", params={"registro_id": u["id"]}, headers=admin)).json()[
        "items"
    ]
    por_op = {c["operacion"]: c for c in cambios}
    assert por_op["INSERT"]["despues"]["password_hash"] == "***"
    assert por_op["INSERT"]["usuario_id"] == yo
    assert por_op["UPDATE"]["antes"] == {"nombre": "Usuario audit"}
    assert por_op["UPDATE"]["despues"] == {"nombre": "Nombre Nuevo"}


async def test_borrado_logico_oculta_y_borrado_fisico_prohibido(base_datos):
    async with base_datos.sessionmaker() as session:
        usuario = await session.scalar(select(Usuario))
        usuario.marcar_borrado(None)
        await session.commit()
        assert await session.scalar(select(Usuario).where(Usuario.id == usuario.id)) is None
        visible = await session.scalar(
            select(Usuario).where(Usuario.id == usuario.id).execution_options(incluir_borrados=True)
        )
        assert visible is not None

        await session.delete(visible)
        with pytest.raises(BorradoFisicoProhibido):
            await session.flush()
