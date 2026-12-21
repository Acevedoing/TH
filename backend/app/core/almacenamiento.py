"""Almacenamiento de archivos cifrados (AES-256-GCM) fuera de la base de datos.

Implementación en disco local; la interfaz (guardar/leer por clave) permite cambiarla por
S3/MinIO sin tocar los módulos. La BD guarda solo metadatos y el SHA-256 del contenido original.
"""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.core.config import get_settings
from app.core.crypto import cifrar_bytes, descifrar_bytes

# Firmas de archivo (magic bytes) aceptadas: no se confía en la extensión ni en el Content-Type.
_FIRMAS = {
    b"%PDF-": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


class ArchivoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Guardado:
    clave: str
    sha256: str
    tamano: int
    mime: str


def detectar_mime(contenido: bytes) -> str:
    for firma, mime in _FIRMAS.items():
        if contenido.startswith(firma):
            return mime
    raise ArchivoInvalido("Formato no permitido: solo PDF, PNG o JPEG")


def sha256(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def _raiz() -> Path:
    return Path(get_settings().almacenamiento_dir)


def guardar(contenido: bytes) -> Guardado:
    """Guarda un archivo cargado por un usuario: el formato se reconoce por sus primeros bytes."""
    return guardar_validado(contenido, detectar_mime(contenido) if contenido else "")


def guardar_validado(contenido: bytes, mime: str) -> Guardado:
    """Guarda un contenido cuyo formato ya validó quien llama (p. ej. plantillas de Word)."""
    settings = get_settings()
    if not contenido:
        raise ArchivoInvalido("El archivo está vacío")
    if len(contenido) > settings.archivo_max_mb * 1024 * 1024:
        raise ArchivoInvalido(f"El archivo supera {settings.archivo_max_mb} MB")
    hoy = date.today()
    clave = f"{hoy.year}/{hoy.month:02d}/{uuid.uuid4().hex}.bin"
    destino = _raiz() / clave
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(cifrar_bytes(contenido))
    return Guardado(clave, sha256(contenido), len(contenido), mime)


def leer(clave: str) -> bytes:
    ruta = (_raiz() / clave).resolve()
    if _raiz().resolve() not in ruta.parents:
        raise ArchivoInvalido("Ruta de archivo inválida")
    return descifrar_bytes(ruta.read_bytes())


def eliminar(clave: str) -> None:
    """Borra el archivo cifrado (depuración de datos personales). Si ya no existe, no hace nada."""
    ruta = (_raiz() / clave).resolve()
    if _raiz().resolve() not in ruta.parents:
        raise ArchivoInvalido("Ruta de archivo inválida")
    ruta.unlink(missing_ok=True)
