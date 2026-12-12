from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ErrorDominio(Exception):
    status_code = 400
    codigo = "error"

    def __init__(self, mensaje: str, *, codigo: str | None = None, detalle: Any = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle
        if codigo:
            self.codigo = codigo


class NoAutenticado(ErrorDominio):
    status_code = 401
    codigo = "no_autenticado"


class Prohibido(ErrorDominio):
    status_code = 403
    codigo = "prohibido"


class NoEncontrado(ErrorDominio):
    status_code = 404
    codigo = "no_encontrado"


class Conflicto(ErrorDominio):
    status_code = 409
    codigo = "conflicto"


class ReglaNegocio(ErrorDominio):
    status_code = 422
    codigo = "regla_negocio"


class DemasiadasSolicitudes(ErrorDominio):
    status_code = 429
    codigo = "demasiadas_solicitudes"

    def __init__(self, mensaje: str, *, reintentar_en: int) -> None:
        super().__init__(mensaje, detalle={"reintentar_en_segundos": reintentar_en})
        self.reintentar_en = reintentar_en


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorDominio)
    async def _manejar(_: Request, exc: ErrorDominio) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        if isinstance(exc, DemasiadasSolicitudes):
            headers = {"Retry-After": str(exc.reintentar_en)}
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"codigo": exc.codigo, "mensaje": exc.mensaje, "detalle": exc.detalle}},
            headers=headers,
        )
