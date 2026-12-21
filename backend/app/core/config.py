import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, sin importar desde qué carpeta se arranque el proceso. TH_ARCHIVO_ENV permite otro archivo
# (p. ej. las pruebas de punta a punta, con su propia base de datos y carpeta de archivos).
ARCHIVO_ENV = Path(os.environ.get("TH_ARCHIVO_ENV") or Path(__file__).resolve().parents[2] / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ARCHIVO_ENV, env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["desarrollo", "pruebas", "produccion"] = "desarrollo"
    database_url: str = "postgresql+asyncpg://th:th@localhost:5432/talento_humano"

    jwt_secret: SecretStr
    jwt_algoritmo: str = "HS256"
    jwt_emisor: str = "talento-humano"
    access_token_minutos: int = 15
    refresh_token_dias: int = 7
    cookie_secure: bool = True

    # Formato "id:base64,id:base64" (32 bytes por llave). La activa cifra; todas descifran (rotación).
    data_encryption_keys: SecretStr
    data_encryption_key_activa: int = 1
    data_hash_key: SecretStr

    login_max_intentos: int = 5
    login_bloqueo_minutos: int = 15

    cors_origins: list[str] = ["http://localhost:5173"]

    # Archivos cifrados en disco (en producción: volumen persistente con respaldo).
    almacenamiento_dir: str = str(ARCHIVO_ENV.parent / "archivos")
    archivo_max_mb: int = 10
    # Política de la empresa (no valor legal): meses que se conservan los datos de un candidato no
    # contratado que no autorizó tenerlos en cuenta para futuras vacantes.
    seleccion_retencion_meses: int = 6
    # Postulaciones por hora desde una misma IP en el portal público (protección contra abuso).
    portal_max_postulaciones_ip_hora: int = 5
    # LibreOffice convierte a PDF los contratos hechos desde plantillas de Word. Vacío = buscarlo en el sistema.
    libreoffice_ruta: str = ""
    url_publica: str = "http://localhost:5173"  # base de los enlaces de QR y verificación
    zona_horaria: str = "America/Bogota"

    # Worker de alertas (python -m app.worker): hora local de la corrida diaria.
    alertas_hora: str = "06:30"
    # Correo del resumen de alertas. Sin SMTP_HOST solo se crean las notificaciones en la plataforma.
    smtp_host: str | None = None
    smtp_puerto: int = 587
    smtp_usuario: str | None = None
    smtp_password: SecretStr | None = None
    smtp_remitente: str = "talento.humano@localhost"
    smtp_tls: bool = True

    @model_validator(mode="after")
    def _validar_produccion(self) -> "Settings":
        if self.app_env == "produccion":
            if len(self.jwt_secret.get_secret_value()) < 32:
                raise ValueError("JWT_SECRET debe tener al menos 32 caracteres en producción")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE debe ser true en producción")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
