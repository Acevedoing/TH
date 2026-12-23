import io

from openpyxl import Workbook, load_workbook

from tests.conftest import crear_usuario, iniciar_sesion
from tests.sprint1 import estructura, post
from tests.test_inicio import T, _equipo

P = "/api/v1/personas"
I = "/api/v1/importacion/colaboradores"  # noqa: E741


async def test_directorio_busqueda_resumen_y_linea_de_tiempo(cliente, admin):
    est, jefe, c, trabajador, lider, tipos = await _equipo(cliente, admin)

    # Directorio: datos corporativos de la propia empresa, sin documento ni datos personales.
    directorio = (await cliente.get(f"{P}/directorio", headers=trabajador)).json()
    assert {p["id"] for p in directorio} == {jefe["id"], c["id"]}
    persona = next(p for p in directorio if p["id"] == c["id"])
    assert (persona["cargo"], persona["area"], persona["sede"], persona["jefe_id"]) == (
        "Técnico",
        "Operaciones",
        "Bogotá",
        jefe["id"],
    )
    assert "numero_documento" not in persona and "celular" not in persona
    filtrado = (
        await cliente.get(f"{P}/directorio", params={"buscar": c["nombres"]}, headers=trabajador)
    ).json()
    assert [p["id"] for p in filtrado] == [c["id"]]

    # Búsqueda global: la ficha si está en su alcance; si no, la tarjeta del directorio.
    resultados = (await cliente.get(f"{P}/buscar", params={"q": "pruebas"}, headers=trabajador)).json()
    por_id = {r["id"]: r for r in resultados}
    assert (
        por_id[c["id"]]["tipo"] == "colaborador" and por_id[c["id"]]["enlace"] == f"/colaboradores/{c['id']}"
    )
    assert por_id[jefe["id"]]["tipo"] == "persona" and por_id[jefe["id"]]["enlace"].startswith("/directorio")
    por_documento = (
        await cliente.get(f"{P}/buscar", params={"q": c["numero_documento"]}, headers=admin)
    ).json()
    assert [r["id"] for r in por_documento] == [c["id"]]
    # El documento solo encuentra a quien está en el alcance.
    assert (
        await cliente.get(f"{P}/buscar", params={"q": jefe["numero_documento"]}, headers=trabajador)
    ).json() == []

    # Resumen: el titular ve su salario; el líder (sin contratos:leer) no.
    propio = (await cliente.get(f"{P}/{c['id']}/resumen", headers=trabajador)).json()
    assert (propio["cargo"], propio["jefe_id"], propio["salario"]) == ("Técnico", jefe["id"], "2500000.00")
    assert propio["tipo_contrato"] == "Término indefinido"
    del_lider = (await cliente.get(f"{P}/{c['id']}/resumen", headers=lider)).json()
    assert del_lider["cargo"] == "Técnico" and del_lider["salario"] is None
    assert (await cliente.get(f"{P}/{jefe['id']}/resumen", headers=trabajador)).status_code == 404

    # Avance del expediente: lo ven el titular y quien gestiona; el líder no.
    assert del_lider["expediente"] == []
    avance = {p["codigo"]: p["completo"] for p in propio["expediente"]}
    assert avance["contrato"] and not avance["emergencia"] and not avance["eps"]
    await post(
        cliente,
        f"/api/v1/colaboradores/{c['id']}/contactos",
        {"nombre": "Ana Ruiz", "parentesco": "madre", "telefono": "3001112233", "principal": True},
        trabajador,
    )
    gestion = (await cliente.get(f"{P}/{c['id']}/resumen", headers=admin)).json()
    assert {p["codigo"]: p["completo"] for p in gestion["expediente"]}["emergencia"]
    assert "Ana Ruiz" not in str(gestion)

    # Línea de tiempo: contrato, novedades aprobadas e incapacidades sin diagnóstico.
    s = await post(
        cliente,
        f"{T}/novedades",
        {"colaborador_id": c["id"], "tipo_novedad_id": tipos["LCM"], "fecha_inicio": "2026-11-17",
         "fecha_fin": "2026-11-17", "horas": "3"},
        trabajador,
    )  # fmt: skip
    await post(cliente, f"{T}/novedades/{s['id']}/decision", {"aprobar": True}, lider, 200)
    eps = await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS"}, admin
    )
    await post(
        cliente,
        f"{T}/incapacidades",
        {"colaborador_id": c["id"], "origen": "comun", "tipo": "enfermedad_general", "diagnostico_cie10": "J06.9",
         "fecha_inicio": "2026-11-18", "fecha_fin": "2026-11-20", "entidad_id": eps["id"]},
        admin,
    )  # fmt: skip
    eventos = (await cliente.get(f"{P}/{c['id']}/linea-tiempo", headers=admin)).json()
    titulos = [e["titulo"] for e in eventos]
    assert titulos[-1] == "Ingreso como Técnico"  # el más antiguo al final
    assert "Incapacidad" in titulos and "J06" not in str(eventos)
    assert any(e["categoria"] == "tiempo" and e["fecha"] == "2026-11-17" for e in eventos)
    # El líder no tiene contratos:leer: ve los tiempos de su equipo pero no los contratos.
    del_lider = (await cliente.get(f"{P}/{c['id']}/linea-tiempo", headers=lider)).json()
    assert del_lider and all(e["categoria"] != "contrato" for e in del_lider)


ENCABEZADOS = ["Tipo de documento", "Número de documento", "Nombres", "Apellidos", "Fecha de nacimiento", "Sexo",
               "Cargo", "Tipo de contrato", "Área", "Sede", "Documento del jefe inmediato", "Fecha de inicio",
               "Fecha de terminación pactada", "Salario mensual", "Horas semanales", "NIT de la EPS",
               "NIT de la ARL"]  # fmt: skip


def _excel(filas: list[list]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Colaboradores"
    hoja.append([f"{e} *" if i < 6 else e for i, e in enumerate(ENCABEZADOS)])
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _archivo(contenido: bytes) -> dict:
    return {"archivo": ("colaboradores.xlsx", contenido, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}  # fmt: skip


JEFE = ["CC", 80000001, "Ana", "Jefa", "15/03/1985", "F", "Técnico", "", "Operaciones", "Bogotá", "", "01/08/2026", "", 4000000, 42, "", ""]  # fmt: skip
SUBORDINADO = ["CC", "80000002", "Luis", "Equipo", "1992-07-20", "M", "técnico", "indefinido", "", "", "80000001", "01/08/2026", "", "2500000", "42", "900000001", "900000002"]  # fmt: skip
SOLO_PERSONA = ["CE", "AB1234", "Marta", "Sin Contrato", "01/01/1990", "F", "", "", "", "", "", "", "", "", "", "", ""]  # fmt: skip
CON_ERRORES = ["XX", "80000003", "Pedro", "Errores", "31/02/1990", "M", "Gerente", "", "", "", "", "01/08/2026", "", "2500000", "42", "", ""]  # fmt: skip
FIJO_SIN_FIN = ["CC", "80000004", "Rosa", "Fija", "01/01/1990", "F", "Técnico", "fijo", "", "", "", "01/08/2026", "", "2500000", "42", "", ""]  # fmt: skip


async def test_carga_masiva_desde_excel(cliente, admin):
    est = await estructura(cliente, admin)
    e = est["empresa"]
    await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "EPS", "nit": "900000001", "nombre": "EPS Uno"}, admin
    )
    await post(
        cliente, "/api/v1/entidades-ss", {"tipo": "ARL", "nit": "900000002", "nombre": "ARL Uno"}, admin
    )

    # Plantilla con las listas de la empresa.
    r = await cliente.get(f"{I}/plantilla", params={"empresa_id": e}, headers=admin)
    assert r.status_code == 200
    libro = load_workbook(io.BytesIO(r.content))
    assert libro.sheetnames == ["Colaboradores", "Instrucciones", "Listas"]
    assert libro["Colaboradores"]["A1"].value == "Tipo de documento *"
    assert [c.value for c in libro["Listas"]["A"]][1] == "Técnico"

    # Vista previa: errores por fila y nada guardado.
    contenido = _excel([JEFE, SUBORDINADO, SOLO_PERSONA, CON_ERRORES, FIJO_SIN_FIN])
    r = await cliente.post(
        f"{I}/vista-previa", data={"empresa_id": e}, files=_archivo(contenido), headers=admin
    )
    assert r.status_code == 200, r.text
    previa = r.json()
    assert (previa["total"], previa["validas"], previa["con_errores"]) == (5, 3, 2)
    errores = {f["fila"]: f["errores"] for f in previa["filas"]}
    assert errores[2] == errores[3] == errores[4] == []
    assert any(x.startswith("Tipo de documento") for x in errores[5])
    assert any("no es una fecha válida" in x for x in errores[5])
    assert any("«Gerente» no existe" in x for x in errores[5])
    assert errores[6]  # término fijo sin fecha de terminación: validación normativa
    assert next(f for f in previa["filas"] if f["fila"] == 3)["afiliaciones"] == 2

    def contar():
        return cliente.get("/api/v1/colaboradores", params={"empresa_id": e}, headers=admin)

    assert (await contar()).json()["total"] == 0

    # Todo o nada: con errores no se guarda ninguna fila.
    r = await cliente.post(I, data={"empresa_id": e}, files=_archivo(contenido), headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "importacion_con_errores"
    assert (await contar()).json()["total"] == 0

    # Sin las filas con errores se importa todo en una transacción.
    contenido = _excel([JEFE, SUBORDINADO, SOLO_PERSONA])
    r = await cliente.post(I, data={"empresa_id": e}, files=_archivo(contenido), headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["importadas"] == 3
    personas = {p["numero_documento"]: p for p in (await contar()).json()["items"]}
    assert set(personas) == {"80000001", "80000002", "AB1234"}
    assert personas["AB1234"]["estado"] == "aspirante" and personas["80000002"]["estado"] == "activo"
    subordinado = personas["80000002"]["id"]
    contrato = (
        await cliente.get("/api/v1/contratos", params={"colaborador_id": subordinado}, headers=admin)
    ).json()
    assert contrato[0]["jefe_inmediato_id"] == personas["80000001"]["id"]
    afiliaciones = (
        await cliente.get(f"/api/v1/colaboradores/{subordinado}/afiliaciones", headers=admin)
    ).json()
    assert {(a["tipo"], a["nivel_riesgo_arl"]) for a in afiliaciones} == {("EPS", None), ("ARL", 3)}

    # Volver a cargar el mismo archivo: todos ya existen.
    r = await cliente.post(
        f"{I}/vista-previa", data={"empresa_id": e}, files=_archivo(contenido), headers=admin
    )
    assert r.json()["con_errores"] == 3

    # Archivo que no es Excel y usuario sin permiso.
    r = await cliente.post(
        f"{I}/vista-previa", data={"empresa_id": e}, files=_archivo(b"a,b,c"), headers=admin
    )
    assert r.status_code == 422
    await crear_usuario(cliente, admin, "colab@empresa.com.co", [{"rol": "COLABORADOR"}])
    colab = await iniciar_sesion(cliente, "colab@empresa.com.co", "ClaveSegura123")
    r = await cliente.post(
        f"{I}/vista-previa", data={"empresa_id": e}, files=_archivo(contenido), headers=colab
    )
    assert r.status_code == 403
