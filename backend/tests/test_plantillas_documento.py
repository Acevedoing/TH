import io
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import qn

from app.core import plantilla_word
from app.shared.letras import fecha_en_letras, pesos, pesos_en_letras
from tests.conftest import consulta_cruda, crear_usuario, iniciar_sesion
from tests.sprint1 import colaborador, contrato, estructura, post

P = "/api/v1/plantillas-documento"
G = "/api/v1/documentos-generados"
C = "/api/v1/contratos"
PDF = b"%PDF-1.4\n% convertido\n%%EOF"


def _docx(*parrafos: str, encabezado: str = "", celda: str = "") -> bytes:
    d = Document()
    for p in parrafos:
        d.add_paragraph(p)
    if encabezado:
        d.sections[0].header.paragraphs[0].text = encabezado
    if celda:
        d.add_table(1, 1).cell(0, 0).text = celda
    salida = io.BytesIO()
    d.save(salida)
    return salida.getvalue()


def _texto(docx: bytes) -> str:
    d = Document(io.BytesIO(docx))
    return "\n".join(
        [p.text for p in d.paragraphs]
        + [c.text for t in d.tables for f in t.rows for c in f.cells]
        + [p.text for p in d.sections[0].header.paragraphs]
    )


def _con_parte(docx: bytes, nombre: str, contenido: bytes) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(docx)) as origen, zipfile.ZipFile(salida, "w") as z:
        for e in origen.namelist():
            if e != nombre:
                z.writestr(e, origen.read(e))
        z.writestr(nombre, contenido)
    return salida.getvalue()


# ---------- letras ----------


@pytest.mark.parametrize(
    ("valor", "texto"),
    [
        ("0", "CERO PESOS M/CTE"),
        ("1", "UN PESO M/CTE"),
        ("100", "CIEN PESOS M/CTE"),
        ("1000000", "UN MILLÓN DE PESOS M/CTE"),
        ("1423500", "UN MILLÓN CUATROCIENTOS VEINTITRÉS MIL QUINIENTOS PESOS M/CTE"),
        ("21031116", "VEINTIÚN MILLONES TREINTA Y UN MIL CIENTO DIECISÉIS PESOS M/CTE"),
        ("2500000.50", "DOS MILLONES QUINIENTOS MIL PESOS CON CINCUENTA CENTAVOS M/CTE"),
    ],
)
def test_pesos_en_letras(valor, texto):
    assert pesos_en_letras(Decimal(valor)) == texto


def test_pesos_y_fechas():
    assert pesos(Decimal("2500000.00")) == "$ 2.500.000" and pesos(Decimal("1234.50")) == "$ 1.234,50"
    assert fecha_en_letras(date(2026, 8, 1)) == "1 de agosto de 2026"


# ---------- motor ----------


def test_campo_partido_conserva_formato_y_admite_varias_lineas():
    d = Document()
    p = d.add_paragraph("Señor(a) ")
    p.add_run("{{Nombre ").bold = True
    p.add_run("Comp")
    p.add_run("leto}} y {{cargo}}.").italic = True
    salida = io.BytesIO()
    d.save(salida)
    docx = salida.getvalue()
    assert plantilla_word.campos(docx) == ["nombre_completo", "cargo"]

    # Un valor con llaves se escribe tal cual: no se vuelve a interpretar.
    lleno = Document(
        io.BytesIO(plantilla_word.llenar(docx, {"nombre_completo": "Ana {{cargo}}", "cargo": "Uno\nDos"}))
    )
    parrafo = lleno.paragraphs[0]
    assert parrafo.text == "Señor(a) Ana {{cargo}} y Uno\nDos."
    assert parrafo.runs[1].bold and parrafo.runs[1].text == "Ana {{cargo}}"


def test_campos_en_encabezado_tabla_y_notas_al_pie():
    docx = _docx("{{cargo}}", encabezado="{{empresa_nombre}}", celda="{{salario}}")
    assert set(plantilla_word.campos(docx)) == {"cargo", "empresa_nombre", "salario"}
    texto = _texto(plantilla_word.llenar(docx, {"cargo": "A", "empresa_nombre": "B", "salario": "C"}))
    assert texto.split() == ["A", "C", "B"]

    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    notas = f'<w:footnotes {w}><w:footnote w:id="1"><w:p><w:r><w:t>{{{{sede}}}}</w:t></w:r></w:p></w:footnote></w:footnotes>'
    tipos = zipfile.ZipFile(io.BytesIO(docx)).read("[Content_Types].xml")
    rels = zipfile.ZipFile(io.BytesIO(docx)).read("word/_rels/document.xml.rels")
    docx = _con_parte(docx, "word/footnotes.xml", notas.encode())
    docx = _con_parte(
        docx,
        "[Content_Types].xml",
        tipos.replace(
            b"</Types>",
            b'<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>',
        ),
    )
    docx = _con_parte(
        docx,
        "word/_rels/document.xml.rels",
        rels.replace(
            b"</Relationships>",
            b'<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/></Relationships>',
        ),
    )
    assert "sede" in plantilla_word.campos(docx)
    lleno = plantilla_word.llenar(
        docx, {"cargo": "A", "empresa_nombre": "B", "salario": "C", "sede": "Bogotá"}
    )
    raiz = parse_xml(zipfile.ZipFile(io.BytesIO(lleno)).read("word/footnotes.xml"))
    assert [t.text for t in raiz.iter(qn("w:t"))] == ["Bogotá"]


def test_rechaza_documentos_peligrosos_o_mal_escritos():
    bueno = _docx("{{cargo}}")
    rels = zipfile.ZipFile(io.BytesIO(bueno)).read("word/_rels/document.xml.rels")
    externo = rels.replace(
        b"</Relationships>",
        b'<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="http://malo/x.png" TargetMode="External"/></Relationships>',
    )
    for malo in (
        b"%PDF-1.4",
        b"PK\x03\x04roto",
        _con_parte(bueno, "word/vbaProject.bin", b"x"),
        _con_parte(bueno, "word/_rels/document.xml.rels", externo),
        _docx("{{cargo"),
        _docx("{{}}"),
    ):
        with pytest.raises(plantilla_word.PlantillaInvalida):
            plantilla_word.campos(malo)


@pytest.mark.skipif(plantilla_word.ruta_libreoffice() is None, reason="Requiere LibreOffice")
def test_conversion_real_a_pdf():
    assert plantilla_word.a_pdf(_docx("Contrato de prueba")).startswith(b"%PDF-")


# ---------- API ----------


async def _subir(cliente, headers, empresa, docx, esperado=201, **campos):
    r = await cliente.post(
        P,
        files={"archivo": ("contrato.docx", docx, plantilla_word.MIME_DOCX)},
        data={"empresa_id": empresa, "nombre": "Contrato indefinido", "clase": "contrato", **campos},
        headers=headers,
    )
    assert r.status_code == esperado, r.text
    return r.json()


async def _word(cliente, headers, id_) -> str:
    r = await cliente.get(f"{G}/{id_}/word", headers=headers)
    assert r.status_code == 200, r.text
    return _texto(r.content)


async def test_plantilla_avisa_campos_errados_y_versiona(cliente, admin):
    est = await estructura(cliente, admin)
    e = est["empresa"]
    r = await _subir(cliente, admin, e, _docx("{{nombre_complet}} {{color_favorito}} {{otrosi_fecha}}"), 422)
    detalle = r["error"]["detalle"]
    assert "¿quiso decir {{nombre_completo}}?" in detalle[0]
    assert "{{otro_color_favorito}}" in detalle[1] and "otrosí" in detalle[2]
    await _subir(cliente, admin, e, _docx("Sin campos"), 422)

    v1 = await _subir(cliente, admin, e, _docx("{{cargo}} {{otro_representante}}"))
    r = await cliente.put(f"{P}/{v1['id']}/valores", json={"valores": {"cargo": "x"}}, headers=admin)
    assert r.status_code == 422
    r = await cliente.put(
        f"{P}/{v1['id']}/valores", json={"valores": {"otro_representante": "Rosa Gil"}}, headers=admin
    )
    assert r.status_code == 200
    v2 = await _subir(cliente, admin, e, _docx("{{cargo}} {{area}} {{otro_representante}}"))
    assert v2["numero_version"] == 2 and v2["valores_defecto"] == {"otro_representante": "Rosa Gil"}
    lista = (await cliente.get(P, params={"empresa_id": e}, headers=admin)).json()
    assert [p["id"] for p in lista] == [v2["id"]]


@pytest.mark.parametrize("clase", ["contrato", "otrosi"])
async def test_plantilla_de_ejemplo_es_valida(cliente, admin, clase):
    est = await estructura(cliente, admin)
    r = await cliente.get(f"{P}/ejemplo", params={"clase": clase}, headers=admin)
    p = await _subir(cliente, admin, est["empresa"], r.content, clase=clase)
    assert "otro_representante_legal" in p["campos"]


async def test_genera_contrato_archiva_y_envia_a_firma(cliente, admin, base_datos, monkeypatch):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])
    p = await _subir(
        cliente,
        admin,
        est["empresa"],
        _docx(
            "{{nombre_completo}} CC {{documento}} vive en {{direccion}}",
            "{{salario}} ({{salario_en_letras}}) desde {{fecha_inicio_en_letras}}",
            "{{otro_testigo}}",
        ),  # fmt: skip
        tipo_contrato="indefinido",
    )
    base = {"plantilla_id": p["id"], "contrato_id": k["id"]}
    campos = {v["campo"]: v for v in await post(cliente, f"{G}/preparar", base, admin, 200)}
    assert campos["direccion"]["editable"] and campos["otro_testigo"]["editable"]
    assert not campos["documento"]["editable"]

    r = await post(cliente, G, base, admin, 422)
    assert r["error"]["codigo"] == "datos_faltantes" and "Testigo" in r["error"]["detalle"]
    valores = {"direccion": "Calle 1", "otro_testigo": "Luis"}
    r = await post(cliente, G, {**base, "valores": {**valores, "salario": "$ 1"}}, admin, 422)
    assert r["error"]["codigo"] == "dato_registrado"
    d = await post(cliente, G, {**base, "valores": valores}, admin)
    texto = await _word(cliente, admin, d["id"])
    assert c["numero_documento"] in texto and "vive en Calle 1" in texto and "Luis" in texto
    assert "$ 2.500.000 (DOS MILLONES QUINIENTOS MIL PESOS M/CTE) desde 1 de agosto de 2026" in texto
    async with base_datos.engine.connect() as con:
        crudo = await con.scalar(consulta_cruda(con, "documento.documento_generado", "valores"))
    assert b"Calle 1" not in bytes(crudo)

    # Sin LibreOffice se explica qué hacer y se acepta el PDF hecho a mano.
    monkeypatch.setattr(plantilla_word, "ruta_libreoffice", lambda: None)
    r = await cliente.post(f"{G}/{d['id']}/archivar", headers=admin)
    assert r.status_code == 422 and r.json()["error"]["codigo"] == "sin_conversion_pdf"
    r = await cliente.post(f"{G}/{d['id']}/archivar", files={"pdf": ("x.pdf", b"PKno")}, headers=admin)
    assert r.status_code == 422
    r = await cliente.post(
        f"{G}/{d['id']}/archivar",
        files={"pdf": ("x.pdf", PDF)},
        data={"enviar_a_firma": "true"},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    assert r.json()["aviso"] is None and r.json()["documento"]["estado_firma"] == "pendiente"
    docs = (await cliente.get("/api/v1/documentos", params={"colaborador_id": c["id"]}, headers=admin)).json()
    assert docs[0]["tipo"]["codigo"] == "CTR" and docs[0]["entidad_id"] == k["id"]
    assert (await cliente.delete(f"{G}/{d['id']}", headers=admin)).status_code == 422

    # Con conversión automática; la plantilla nueva no altera lo generado.
    monkeypatch.setattr(plantilla_word, "a_pdf", lambda _: PDF)
    d2 = await post(cliente, G, {**base, "valores": valores}, admin)
    await _subir(cliente, admin, est["empresa"], _docx("{{cargo}}"))
    assert (await cliente.get(f"{G}/{d2['id']}/pdf", headers=admin)).content == PDF
    lista = (await cliente.get(G, params={"contrato_id": k["id"]}, headers=admin)).json()
    assert {x["plantilla"] for x in lista} == {"Contrato indefinido (versión 1)"}
    assert (await cliente.delete(f"{G}/{d2['id']}", headers=admin)).status_code == 204


async def test_contrato_usa_condiciones_originales_y_otrosi_las_nuevas(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(cliente, admin, est, c["id"])
    otrosies = []
    for salario in ("2800000", "3000000"):
        otrosies.append(
            await post(
                cliente,
                f"{C}/{k['id']}/otrosies",
                {"vigente_desde": "2026-09-01", "descripcion": "Ajuste", "salario": salario},
                admin,
            )
        )
    p = await _subir(cliente, admin, est["empresa"], _docx("{{salario}}"))
    d = await post(cliente, G, {"plantilla_id": p["id"], "contrato_id": k["id"]}, admin)
    assert "$ 2.500.000" in await _word(cliente, admin, d["id"])

    po = await _subir(
        cliente,
        admin,
        est["empresa"],
        _docx("{{otrosi_cambios}} / {{salario}}"),
        nombre="Otrosí",
        clase="otrosi",
    )
    base = {"plantilla_id": po["id"], "contrato_id": k["id"]}
    await post(cliente, G, base, admin, 422)  # falta elegir el otrosí
    d = await post(cliente, G, {**base, "otrosi_id": otrosies[0]["id"]}, admin)
    assert "Salario: de $ 2.500.000 a $ 2.800.000 / $ 2.800.000" in await _word(cliente, admin, d["id"])


async def test_conversion_a_indefinido_conserva_el_tipo_original(cliente, admin):
    est = await estructura(cliente, admin)
    c = await colaborador(cliente, admin, est["empresa"])
    k = await contrato(
        cliente, admin, est, c["id"], tipo="fijo", fecha_fin_pactada="2029-07-31", periodo_prueba_dias=60
    )
    await post(cliente, f"{C}/{k['id']}/procesar-vencimiento?hoy=2029-08-01", {}, admin, 200)
    otrosi = (await cliente.get(f"{C}/{k['id']}/otrosies", headers=admin)).json()[0]
    p = await _subir(
        cliente, admin, est["empresa"], _docx("{{tipo_contrato}} {{fecha_fin}}"), tipo_contrato="fijo"
    )
    d = await post(cliente, G, {"plantilla_id": p["id"], "contrato_id": k["id"]}, admin)
    assert "término fijo 31/07/2029" in await _word(cliente, admin, d["id"])
    po = await _subir(
        cliente, admin, est["empresa"], _docx("{{otrosi_cambios}}"), nombre="Otrosí", clase="otrosi"
    )
    d = await post(
        cliente, G, {"plantilla_id": po["id"], "contrato_id": k["id"], "otrosi_id": otrosi["id"]}, admin
    )
    texto = await _word(cliente, admin, d["id"])
    assert "Tipo de contrato: de término fijo a término indefinido" in texto
    assert "Fecha de terminación: de 31 de julio de 2029 a sin fecha" in texto


async def test_lote_permisos_y_zip(cliente, admin):
    est = await estructura(cliente, admin)
    contratos = []
    for extra in ({"direccion": "Calle 1"}, {}):
        c = await colaborador(cliente, admin, est["empresa"], **extra)
        contratos.append((await contrato(cliente, admin, est, c["id"]))["id"])
    p = await _subir(cliente, admin, est["empresa"], _docx("{{direccion}} {{nombres}}"))
    r = await post(cliente, f"{G}/lote", {"plantilla_id": p["id"], "contrato_ids": contratos}, admin, 200)
    assert r[0]["documento_id"] and not r[0]["error"]
    assert not r[1]["documento_id"] and "Dirección" in r[1]["error"]
    z = await cliente.get(f"{G}/zip", params={"ids": [r[0]["documento_id"]]}, headers=admin)
    assert len(zipfile.ZipFile(io.BytesIO(z.content)).namelist()) == 1

    await crear_usuario(cliente, admin, "laura@empresa.com.co", [{"rol": "COLABORADOR"}])
    ajeno = await iniciar_sesion(cliente, "laura@empresa.com.co", "ClaveSegura123")
    for url in (f"{P}?empresa_id={est['empresa']}", f"{G}?contrato_id={contratos[0]}", f"{G}/{r[0]['documento_id']}/word"):  # fmt: skip
        assert (await cliente.get(url, headers=ajeno)).status_code == 403
