"""Plantillas de Word (.docx) con campos {{campo}} y su conversión a PDF.

El reemplazo es literal: la plantilla no puede ejecutar expresiones ni código. Se conserva el formato
del texto donde empieza el campo, aunque Word lo haya partido en varios fragmentos.
"""

import io
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from collections.abc import Iterator
from pathlib import Path

from docx import Document
from docx.opc.constants import CONTENT_TYPE as CT
from docx.opc.part import PartFactory, XmlPart
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

from app.core.config import get_settings

# python-docx trata las notas al pie y al final como datos opacos: se cargan como XML para llenar sus campos.
for _tipo in (CT.WML_FOOTNOTES, CT.WML_ENDNOTES):
    PartFactory.part_type_for.setdefault(_tipo, XmlPart)

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_DESCOMPRIMIDO = 60 * 1024 * 1024
_CAMPO = re.compile(r"\{\{([^{}]*)\}\}")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
# Campos propios de Word que traen contenido de otros archivos o lanzan programas.
_INSTRUCCIONES = re.compile(r"\b(INCLUDETEXT|INCLUDEPICTURE|DDEAUTO|DDE|LINK|IMPORT)\b", re.IGNORECASE)


class PlantillaInvalida(ValueError):
    pass


class ConversionNoDisponible(RuntimeError):
    pass


def normalizar(campo: str) -> str:
    """{{ Fecha de Inicio }} y {{fecha_de_inicio}} son el mismo campo."""
    sin_tildes = unicodedata.normalize("NFKD", campo).encode("ascii", "ignore").decode()
    return "_".join(sin_tildes.lower().replace("_", " ").split())


# ---------- validación ----------


def _validar_paquete(contenido: bytes) -> None:
    try:
        paquete = zipfile.ZipFile(io.BytesIO(contenido))
        entradas = paquete.infolist()
        nombres = {e.filename for e in entradas}
    except zipfile.BadZipFile as exc:
        raise PlantillaInvalida("El archivo no es un documento de Word (.docx)") from exc
    if "word/document.xml" not in nombres:
        raise PlantillaInvalida("El archivo no es un documento de Word (.docx)")
    if len(entradas) > 2000 or sum(e.file_size for e in entradas) > MAX_DESCOMPRIMIDO:
        raise PlantillaInvalida("El documento es demasiado grande")
    if any(n.lower().endswith("vbaproject.bin") for n in nombres):
        raise PlantillaInvalida("El documento tiene macros: guárdelo como .docx sin macros")
    for nombre in nombres:
        if not nombre.endswith(".rels"):
            continue
        for rel in parse_xml(paquete.read(nombre)):
            externo = rel.get("TargetMode") == "External"
            if externo and not rel.get("Type", "").endswith("/hyperlink"):
                raise PlantillaInvalida(
                    "El documento usa contenido de otro archivo (imagen o plantilla vinculada): insértelo en el documento"
                )


def _abrir(contenido: bytes):
    _validar_paquete(contenido)
    try:
        return Document(io.BytesIO(contenido))
    except Exception as exc:  # noqa: BLE001 — python-docx lanza errores variados con archivos dañados
        raise PlantillaInvalida("No se pudo leer el documento de Word") from exc


# ---------- recorrido ----------


def _raices(documento) -> Iterator:
    """Cuerpo, encabezados, pies y notas."""
    for parte in documento.part.package.iter_parts():
        if isinstance(parte, XmlPart) and str(parte.partname).startswith("/word/"):
            yield parte.element


def _parrafos(documento) -> Iterator[list]:
    """Nodos de texto de cada párrafo (también en tablas y cuadros de texto), sin los de párrafos anidados."""
    for raiz in _raices(documento):
        for p in raiz.iter(qn("w:p")):
            nodos = [t for t in p.iter(qn("w:t")) if next(t.iterancestors(qn("w:p"))) is p]
            if nodos:
                yield nodos


def campos(contenido: bytes) -> list[str]:
    """Campos de la plantilla, normalizados y en orden. Falla si hay llaves mal cerradas."""
    documento = _abrir(contenido)
    for raiz in _raices(documento):
        for instruccion in raiz.iter(qn("w:instrText")):
            if _INSTRUCCIONES.search(instruccion.text or ""):
                raise PlantillaInvalida(
                    "El documento trae contenido vinculado a otro archivo: quite ese vínculo"
                )
    encontrados: dict[str, None] = {}
    for nodos in _parrafos(documento):
        texto = "".join(t.text or "" for t in nodos)
        for m in _CAMPO.finditer(texto):
            nombre = normalizar(m.group(1))
            if not nombre:
                raise PlantillaInvalida("Hay un campo vacío: {{}}")
            encontrados[nombre] = None
        resto = _CAMPO.sub("", texto)
        if "{{" in resto or "}}" in resto:
            raise PlantillaInvalida(f"Hay un campo mal escrito o sin cerrar en: «{texto.strip()[:80]}»")
    return list(encontrados)


# ---------- generación ----------


def _reemplazar(nodos: list, valores: dict[str, str]) -> None:
    texto = "".join(t.text or "" for t in nodos)
    for m in reversed(list(_CAMPO.finditer(texto))):
        valor = _CONTROL.sub("", valores[normalizar(m.group(1))])
        posicion, escrito = 0, False
        for t in nodos:
            propio = t.text or ""
            # Parte del campo que cae en este fragmento.
            desde = max(m.start() - posicion, 0)
            hasta = min(m.end() - posicion, len(propio))
            if desde < hasta:
                t.text = propio[:desde] + ("" if escrito else valor) + propio[hasta:]
                escrito = True
            posicion += len(propio)


def _saltos_de_linea(t) -> None:
    lineas = (t.text or "").replace("\r\n", "\n").split("\n")
    t.set(qn("xml:space"), "preserve")
    t.text = lineas[0]
    anterior = t
    for linea in lineas[1:]:
        salto, nuevo = OxmlElement("w:br"), OxmlElement("w:t")
        nuevo.text = linea
        nuevo.set(qn("xml:space"), "preserve")
        anterior.addnext(salto)
        salto.addnext(nuevo)
        anterior = nuevo


def llenar(contenido: bytes, valores: dict[str, str]) -> bytes:
    """Documento con todos los campos reemplazados. `valores` debe traer cada campo de la plantilla."""
    documento = _abrir(contenido)
    for nodos in list(_parrafos(documento)):
        if "{{" not in "".join(t.text or "" for t in nodos):
            continue
        _reemplazar(nodos, valores)
        for t in nodos:
            _saltos_de_linea(t)
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()


# ---------- PDF (LibreOffice) ----------


def ruta_libreoffice() -> str | None:
    configurada = get_settings().libreoffice_ruta
    if configurada:
        return configurada if Path(configurada).is_file() else None
    windows = Path("C:/Program Files/LibreOffice/program/soffice.exe")
    return shutil.which("soffice") or (str(windows) if windows.is_file() else None)


def a_pdf(docx: bytes) -> bytes:
    """Convierte con LibreOffice. Bloqueante: llamarla con asyncio.to_thread."""
    ruta = ruta_libreoffice()
    if ruta is None:
        raise ConversionNoDisponible("El servidor no tiene LibreOffice para convertir a PDF")
    with tempfile.TemporaryDirectory(prefix="th-pdf-", ignore_cleanup_errors=True) as carpeta:
        base = Path(carpeta)
        (base / "documento.docx").write_bytes(docx)
        try:
            # Perfil propio por conversión: LibreOffice no admite dos procesos con el mismo perfil.
            subprocess.run(  # noqa: S603 — ruta de configuración y argumentos fijos
                [ruta, f"-env:UserInstallation={(base / 'perfil').as_uri()}", "--headless", "--norestore",
                 "--convert-to", "pdf", "--outdir", carpeta, str(base / "documento.docx")],
                check=True, capture_output=True, timeout=90,
            )  # fmt: skip
            return (base / "documento.pdf").read_bytes()
        except (subprocess.SubprocessError, OSError) as exc:
            raise ConversionNoDisponible("No se pudo convertir el documento a PDF") from exc
