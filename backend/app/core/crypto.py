"""Cifrado de datos sensibles (Ley 1581/2012) a nivel de aplicación.

Formato del texto cifrado: [1 byte id de llave][12 bytes nonce][ciphertext + tag GCM].
El id de llave permite rotar: se cifra con la llave activa y se descifra con la que indique el dato.
"""

import base64
import hashlib
import hmac
import os
import re
from functools import lru_cache

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


@lru_cache
def _llaves() -> tuple[int, dict[int, AESGCM]]:
    settings = get_settings()
    llaves: dict[int, AESGCM] = {}
    for parte in settings.data_encryption_keys.get_secret_value().split(","):
        llave_id, b64 = parte.strip().split(":", 1)
        crudo = base64.b64decode(b64)
        if len(crudo) != 32:
            raise ValueError(f"La llave {llave_id} debe tener 32 bytes (AES-256)")
        llaves[int(llave_id)] = AESGCM(crudo)
    activa = settings.data_encryption_key_activa
    if activa not in llaves:
        raise ValueError(f"La llave activa {activa} no está en DATA_ENCRYPTION_KEYS")
    if not 0 < activa < 256:
        raise ValueError("El id de llave debe estar entre 1 y 255")
    return activa, llaves


def cifrar_bytes(contenido: bytes) -> bytes:
    llave_id, llaves = _llaves()
    nonce = os.urandom(12)
    return bytes([llave_id]) + nonce + llaves[llave_id].encrypt(nonce, contenido, None)


def descifrar_bytes(dato: bytes) -> bytes:
    _, llaves = _llaves()
    llave = llaves.get(dato[0])
    if llave is None:
        raise ValueError(f"No hay llave configurada con id {dato[0]}")
    return llave.decrypt(dato[1:13], dato[13:], None)


def cifrar(texto: str) -> bytes:
    return cifrar_bytes(texto.encode("utf-8"))


def descifrar(dato: bytes) -> str:
    return descifrar_bytes(dato).decode("utf-8")


_NO_SIGNIFICATIVOS = re.compile(r"[\s.\-]")


def hash_busqueda(texto: str) -> str:
    """HMAC-SHA256 determinístico para buscar por igualdad sin guardar el valor (p. ej. nº de documento)."""
    normalizado = _NO_SIGNIFICATIVOS.sub("", texto).upper()
    llave = get_settings().data_hash_key.get_secret_value().encode()
    return hmac.new(llave, normalizado.encode("utf-8"), hashlib.sha256).hexdigest()
