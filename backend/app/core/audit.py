"""Auditoría automática de cambios y borrado lógico.

- before_flush: completa created/updated_*, incrementa `version` y escribe auditoria.cambio.
- do_orm_execute: oculta filas con deleted_at en todos los SELECT ORM salvo `incluir_borrados=True`.
"""

import enum
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import Index, String, Uuid, event, inspect
from sqlalchemy.orm import Mapped, Session, mapped_column, with_loader_criteria

from app.core.db import Base
from app.shared.ids import uuid7
from app.shared.models import AuditMixin, SoftDeleteMixin
from app.shared.types import FechaHoraUTC, JSONVariante, TextoCifrado, ahora_utc

MASCARA = "***"
_COLUMNAS_CONTROL = frozenset({"created_at", "created_by", "updated_at", "updated_by", "version"})


class Cambio(Base):
    __tablename__ = "cambio"
    __table_args__ = (
        Index("ix_cambio_registro", "tabla", "registro_id"),
        {"schema": "auditoria"},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    tabla: Mapped[str] = mapped_column(String(120))
    registro_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    operacion: Mapped[str] = mapped_column(String(12))  # INSERT | UPDATE | SOFT_DELETE | DELETE
    antes: Mapped[dict | None] = mapped_column(JSONVariante)
    despues: Mapped[dict | None] = mapped_column(JSONVariante)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ip: Mapped[str | None] = mapped_column(String(45))
    ocurrido_at: Mapped[datetime] = mapped_column(FechaHoraUTC, default=ahora_utc, index=True)


class AccesoSensible(Base):
    """Quién consultó datos sensibles de quién, cuándo y para qué (Ley 1581/2012)."""

    __tablename__ = "acceso_sensible"
    __table_args__ = {"schema": "auditoria"}

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    colaborador_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    recurso: Mapped[str] = mapped_column(String(60))
    finalidad: Mapped[str] = mapped_column(String(200))
    ip: Mapped[str | None] = mapped_column(String(45))
    ocurrido_at: Mapped[datetime] = mapped_column(FechaHoraUTC, default=ahora_utc)


class BorradoFisicoProhibido(RuntimeError):
    pass


def _a_json(valor: Any) -> Any:
    if valor is None or isinstance(valor, bool | int | float | str):
        return valor
    if isinstance(valor, enum.Enum):
        return valor.value
    if isinstance(valor, datetime | date | time):
        return valor.isoformat()
    if isinstance(valor, Decimal | uuid.UUID):
        return str(valor)
    if isinstance(valor, bytes):
        return MASCARA
    return str(valor)


def _enmascarada(obj: AuditMixin, attr) -> bool:
    return attr.key in obj.__audit_mask__ or any(isinstance(c.type, TextoCifrado) for c in attr.columns)


def _foto(obj: AuditMixin) -> dict[str, Any]:
    foto = {}
    for attr in inspect(obj).mapper.column_attrs:
        if attr.key in _COLUMNAS_CONTROL:
            continue
        valor = getattr(obj, attr.key)
        foto[attr.key] = MASCARA if (_enmascarada(obj, attr) and valor is not None) else _a_json(valor)
    return foto


def _diferencias(obj: AuditMixin) -> tuple[dict[str, Any], dict[str, Any]]:
    estado = inspect(obj)
    antes, despues = {}, {}
    for attr in estado.mapper.column_attrs:
        if attr.key in _COLUMNAS_CONTROL:
            continue
        historia = estado.attrs[attr.key].history
        if not historia.has_changes():
            continue
        viejo = historia.deleted[0] if historia.deleted else None
        nuevo = historia.added[0] if historia.added else None
        if viejo == nuevo:
            continue
        if _enmascarada(obj, attr):
            viejo, nuevo = (MASCARA if viejo is not None else None), (MASCARA if nuevo is not None else None)
        antes[attr.key], despues[attr.key] = _a_json(viejo), _a_json(nuevo)
    return antes, despues


def _nombre_tabla(obj: Any) -> str:
    tabla = inspect(obj).mapper.local_table
    return f"{tabla.schema}.{tabla.name}" if tabla.schema else tabla.name


@event.listens_for(Session, "before_flush")
def _auditar(session: Session, flush_context, instances) -> None:
    usuario_id = session.info.get("usuario_id")
    ip = session.info.get("ip")
    ahora = ahora_utc()
    cambios: list[Cambio] = []

    for obj in list(session.new):
        if not isinstance(obj, AuditMixin):
            continue
        if obj.id is None:
            obj.id = uuid7()
        obj.created_at = obj.created_at or ahora
        obj.created_by = obj.created_by or usuario_id
        obj.version = 1
        cambios.append(
            Cambio(tabla=_nombre_tabla(obj), registro_id=obj.id, operacion="INSERT", despues=_foto(obj))
        )

    for obj in list(session.dirty):
        if not isinstance(obj, AuditMixin) or not session.is_modified(obj, include_collections=False):
            continue
        antes, despues = _diferencias(obj)
        if not despues or set(despues) <= obj.__audit_ignorar__:
            continue
        operacion = "UPDATE"
        if isinstance(obj, SoftDeleteMixin) and antes.get("deleted_at") is None and despues.get("deleted_at"):
            operacion = "SOFT_DELETE"
        obj.updated_at = ahora
        obj.updated_by = usuario_id
        obj.version = (obj.version or 0) + 1
        cambios.append(
            Cambio(
                tabla=_nombre_tabla(obj),
                registro_id=obj.id,
                operacion=operacion,
                antes=antes,
                despues=despues,
            )
        )

    for obj in list(session.deleted):
        if isinstance(obj, SoftDeleteMixin):
            raise BorradoFisicoProhibido(f"{type(obj).__name__} usa borrado lógico: use marcar_borrado()")
        if isinstance(obj, AuditMixin):
            cambios.append(
                Cambio(tabla=_nombre_tabla(obj), registro_id=obj.id, operacion="DELETE", antes=_foto(obj))
            )

    for cambio in cambios:
        cambio.usuario_id = usuario_id
        cambio.ip = ip
        cambio.ocurrido_at = ahora
        session.add(cambio)


@event.listens_for(Session, "do_orm_execute")
def _ocultar_borrados(estado) -> None:
    if (
        estado.is_select
        and not estado.is_column_load
        and not estado.is_relationship_load
        and not estado.execution_options.get("incluir_borrados", False)
    ):
        estado.statement = estado.statement.options(
            with_loader_criteria(SoftDeleteMixin, lambda cls: cls.deleted_at.is_(None), include_aliases=True)
        )
