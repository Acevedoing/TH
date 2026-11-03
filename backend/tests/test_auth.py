from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, iniciar_sesion


async def test_login_entrega_token_y_cookie_refresh(cliente):
    r = await cliente.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["token_type"] == "bearer" and cuerpo["expira_en"] == 900
    assert cuerpo["debe_cambiar_password"] is True
    cookie = r.headers["set-cookie"]
    assert "th_refresh=" in cookie and "HttpOnly" in cookie and "Path=/api/v1/auth" in cookie


async def test_me_devuelve_roles_y_permisos(cliente, admin):
    r = await cliente.get("/api/v1/auth/me", headers=admin)
    assert r.status_code == 200
    me = r.json()
    assert me["roles"] == ["ADMIN_TH"]
    assert me["permisos"]["usuarios:gestionar"] == ["empresa"]
    assert "convivencia_caso:gestionar" not in me["permisos"]


async def test_credenciales_invalidas_mensaje_generico(cliente):
    malo = await cliente.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "incorrecta"})
    inexistente = await cliente.post(
        "/api/v1/auth/login", json={"email": "nadie@empresa.com.co", "password": "incorrecta"}
    )
    assert malo.status_code == inexistente.status_code == 401
    assert malo.json() == inexistente.json()


async def test_bloqueo_tras_intentos_fallidos(cliente):
    for _ in range(5):
        await cliente.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "incorrecta"})
    r = await cliente.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 401


async def test_sin_token_o_token_invalido(cliente):
    assert (await cliente.get("/api/v1/auth/me")).status_code == 401
    r = await cliente.get("/api/v1/auth/me", headers={"Authorization": "Bearer xxx"})
    assert r.status_code == 401
    assert r.json()["error"]["codigo"] == "token_invalido"


async def test_refresh_rota_y_detecta_reuso(cliente):
    await iniciar_sesion(cliente, ADMIN_EMAIL, ADMIN_PASSWORD)
    primero = cliente.cookies.get("th_refresh")

    r = await cliente.post("/api/v1/auth/refresh")
    assert r.status_code == 200
    segundo = cliente.cookies.get("th_refresh")
    assert segundo and segundo != primero

    # Reusar el refresh ya rotado revoca toda la familia, incluido el vigente.
    cliente.cookies.set("th_refresh", primero, path="/api/v1/auth")
    r = await cliente.post("/api/v1/auth/refresh")
    assert r.status_code == 401 and r.json()["error"]["codigo"] == "refresh_reusado"

    cliente.cookies.set("th_refresh", segundo, path="/api/v1/auth")
    assert (await cliente.post("/api/v1/auth/refresh")).status_code == 401


async def test_logout_revoca_refresh(cliente):
    await iniciar_sesion(cliente, ADMIN_EMAIL, ADMIN_PASSWORD)
    refresh = cliente.cookies.get("th_refresh")
    assert (await cliente.post("/api/v1/auth/logout")).status_code == 204
    cliente.cookies.set("th_refresh", refresh, path="/api/v1/auth")
    assert (await cliente.post("/api/v1/auth/refresh")).status_code == 401


async def test_cambiar_password_invalida_tokens_anteriores(cliente, admin):
    r = await cliente.post(
        "/api/v1/auth/cambiar-password",
        json={"actual": ADMIN_PASSWORD, "nueva": "OtraClave2026x"},
        headers=admin,
    )
    assert r.status_code == 204
    assert (await cliente.get("/api/v1/auth/me", headers=admin)).status_code == 401

    nuevo = await iniciar_sesion(cliente, ADMIN_EMAIL, "OtraClave2026x")
    me = (await cliente.get("/api/v1/auth/me", headers=nuevo)).json()
    assert me["debe_cambiar_password"] is False


async def test_password_debil_rechazada(cliente, admin):
    r = await cliente.post(
        "/api/v1/auth/cambiar-password", json={"actual": ADMIN_PASSWORD, "nueva": "corta"}, headers=admin
    )
    assert r.status_code == 422
