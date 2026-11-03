from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, LargeBinary
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator

from app.core.crypto import cifrar, descifrar

JSONVariante = JSON().with_variant(JSONB(), "postgresql")


def ahora_utc() -> datetime:
    return datetime.now(UTC)


class FechaHoraUTC(TypeDecorator):
    """timestamptz que siempre devuelve datetimes con zona UTC (también en SQLite)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Se recibió un datetime sin zona horaria")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class TextoCifrado(TypeDecorator):
    """Texto cifrado con AES-256-GCM. En la BD es bytea; en Python es str."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect):
        return None if value is None else cifrar(value)

    def process_result_value(self, value: bytes | None, dialect):
        return None if value is None else descifrar(value)
