import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import Integer, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.ids import uuid7
from app.shared.types import FechaHoraUTC, ahora_utc


class UUIDPkMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)


class AuditMixin(UUIDPkMixin):
    """Columnas de trazabilidad. El listener de app/core/audit.py las llena y registra el cambio."""

    # Columnas cuyo valor nunca se escribe en auditoria.cambio (además de las TextoCifrado).
    __audit_mask__: ClassVar[frozenset[str]] = frozenset()
    # Columnas cuyo cambio, por sí solo, no genera registro de auditoría.
    __audit_ignorar__: ClassVar[frozenset[str]] = frozenset()

    created_at: Mapped[datetime] = mapped_column(FechaHoraUTC, default=ahora_utc, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    updated_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class SoftDeleteMixin:
    """Borrado lógico. Las consultas ORM excluyen los borrados salvo `incluir_borrados=True`."""

    deleted_at: Mapped[datetime | None] = mapped_column(FechaHoraUTC)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)

    def marcar_borrado(self, usuario_id: uuid.UUID | None) -> None:
        self.deleted_at = ahora_utc()
        self.deleted_by = usuario_id
