import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.rbac import Alcance


def _validar_password(valor: str) -> str:
    if len(valor) < 10 or not re.search(r"[A-Za-z]", valor) or not re.search(r"\d", valor):
        raise ValueError("La contraseña debe tener al menos 10 caracteres, con letras y números")
    return valor


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expira_en: int
    debe_cambiar_password: bool = False


class CambiarPasswordIn(BaseModel):
    actual: str
    nueva: str

    _v = field_validator("nueva")(_validar_password)


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    nombre: str
    colaborador_id: uuid.UUID | None
    roles: list[str]
    permisos: dict[str, list[str]]
    debe_cambiar_password: bool


class AsignacionRolIn(BaseModel):
    rol: str
    alcance: Alcance | None = None  # None = alcance por defecto del rol
    alcance_ref_id: uuid.UUID | None = None


class AsignacionRolOut(BaseModel):
    rol: str
    alcance: Alcance
    alcance_ref_id: uuid.UUID | None


class UsuarioCrear(BaseModel):
    email: EmailStr
    nombre: str = Field(min_length=2, max_length=150)
    password: str
    colaborador_id: uuid.UUID | None = None
    roles: list[AsignacionRolIn] = Field(min_length=1)

    _v = field_validator("password")(_validar_password)


class UsuarioActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    activo: bool | None = None
    colaborador_id: uuid.UUID | None = None


class UsuarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nombre: str
    colaborador_id: uuid.UUID | None
    activo: bool
    debe_cambiar_password: bool
    ultimo_acceso: datetime | None
    bloqueado_hasta: datetime | None
    roles: list[AsignacionRolOut]
    version: int


class RolOut(BaseModel):
    codigo: str
    nombre: str
    alcance_por_defecto: Alcance
    es_sistema: bool
    permisos: list[str]


class CambioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tabla: str
    registro_id: uuid.UUID
    operacion: str
    antes: dict | None
    despues: dict | None
    usuario_id: uuid.UUID | None
    ip: str | None
    ocurrido_at: datetime
