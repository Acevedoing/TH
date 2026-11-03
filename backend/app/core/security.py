import hashlib
import secrets
import uuid
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.errors import NoAutenticado
from app.shared.types import ahora_utc

_hasher = PasswordHasher()
# Se verifica contra este hash cuando el usuario no existe, para no revelarlo por tiempo de respuesta.
_HASH_FICTICIO = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _HASH_FICTICIO, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def necesita_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def crear_access_token(usuario_id: uuid.UUID, token_version: int) -> tuple[str, int]:
    settings = get_settings()
    ahora = ahora_utc()
    duracion = timedelta(minutes=settings.access_token_minutos)
    payload = {
        "sub": str(usuario_id),
        "tv": token_version,
        "typ": "access",
        "iss": settings.jwt_emisor,
        "iat": ahora,
        "exp": ahora + duracion,
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algoritmo)
    return token, int(duracion.total_seconds())


def decodificar_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algoritmo],
            issuer=settings.jwt_emisor,
            options={"require": ["exp", "sub", "iss", "tv"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise NoAutenticado("El token expiró", codigo="token_expirado") from exc
    except jwt.InvalidTokenError as exc:
        raise NoAutenticado("Token inválido", codigo="token_invalido") from exc
    if payload.get("typ") != "access":
        raise NoAutenticado("Token inválido", codigo="token_invalido")
    return payload


def generar_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
