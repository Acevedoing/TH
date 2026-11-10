"""Reglas de formación: QR rotativo de asistencia, calificación y semáforo de cumplimiento.
Funciones puras."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

DOS_DECIMALES = Decimal("0.01")
VENTANA_QR_SEGUNDOS = 120
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O/1/I para dictarlo sin errores

# ---------- QR rotativo ----------


def token_qr(secreto: bytes, sesion_id: str, ventana: int) -> str:
    return hmac.new(secreto, f"{sesion_id}:{ventana}".encode(), hashlib.sha256).hexdigest()[:20]


def ventana_actual(epoch: float) -> int:
    return int(epoch // VENTANA_QR_SEGUNDOS)


def token_valido(secreto: bytes, sesion_id: str, token: str, epoch: float) -> bool:
    """Acepta la ventana actual y la anterior: el QR proyectado cambia cada 2 minutos y no sirve
    reenviado por chat más tarde."""
    actual = ventana_actual(epoch)
    return any(hmac.compare_digest(token, token_qr(secreto, sesion_id, v)) for v in (actual, actual - 1))


# ---------- evaluación ----------


@dataclass(frozen=True)
class Calificacion:
    correctas: int
    total: int
    puntaje: Decimal
    aprobado: bool


def calificar(preguntas: list[dict], respuestas: list[int | None], puntaje_minimo: int) -> Calificacion:
    if len(respuestas) != len(preguntas):
        raise ValueError("Debe responder todas las preguntas")
    correctas = sum(1 for p, r in zip(preguntas, respuestas, strict=True) if r == p["correcta"])
    puntaje = (
        (Decimal(correctas) * 100 / len(preguntas)).quantize(DOS_DECIMALES) if preguntas else Decimal(100)
    )
    return Calificacion(correctas, len(preguntas), puntaje, puntaje >= puntaje_minimo)


def validar_preguntas(preguntas: list[dict]) -> None:
    for i, p in enumerate(preguntas, start=1):
        opciones = p.get("opciones") or []
        if not p.get("texto") or len(opciones) < 2:
            raise ValueError(f"La pregunta {i} necesita texto y al menos dos opciones")
        if not isinstance(p.get("correcta"), int) or not 0 <= p["correcta"] < len(opciones):
            raise ValueError(f"La pregunta {i} no tiene una respuesta correcta válida")


# ---------- certificados y cumplimiento ----------


def codigo_verificacion() -> str:
    crudo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(12))
    return f"{crudo[:4]}-{crudo[4:8]}-{crudo[8:]}"


def sumar_meses(fecha: date, meses: int) -> date:
    total = fecha.month - 1 + meses
    anio, mes = fecha.year + total // 12, total % 12 + 1
    ultimo = (date(anio + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)).day
    return date(anio, mes, min(fecha.day, ultimo))


def vencimiento(emitido: date, vigencia_meses: int | None) -> date | None:
    return sumar_meses(emitido, vigencia_meses) - timedelta(days=1) if vigencia_meses else None


class Semaforo(StrEnum):
    VIGENTE = "vigente"  # verde
    POR_VENCER = "por_vencer"  # amarillo
    VENCIDO = "vencido"  # rojo
    PENDIENTE = "pendiente"  # sin certificado, aún en plazo
    ATRASADO = "atrasado"  # sin certificado y venció el plazo desde el ingreso


def semaforo(
    vence_el: date | None,
    tiene_certificado: bool,
    ingreso: date | None,
    plazo_dias: int,
    hoy: date,
    aviso_dias: int = 60,
) -> Semaforo:
    if tiene_certificado:
        if vence_el is None or vence_el > hoy + timedelta(days=aviso_dias):
            return Semaforo.VIGENTE
        return Semaforo.POR_VENCER if vence_el >= hoy else Semaforo.VENCIDO
    if ingreso is not None and ingreso + timedelta(days=plazo_dias) < hoy:
        return Semaforo.ATRASADO
    return Semaforo.PENDIENTE
