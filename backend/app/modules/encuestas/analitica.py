"""Validación de respuestas y agregados con protección de anonimato. Funciones puras."""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TIPOS = {"likert5", "enps", "seleccion_unica", "seleccion_multiple", "abierta"}
DOS = Decimal("0.01")


class RespuestaInvalida(ValueError):
    pass


def validar_preguntas(preguntas: list[dict]) -> None:
    ids = [p.get("id") for p in preguntas]
    if not preguntas:
        raise RespuestaInvalida("La encuesta necesita al menos una pregunta")
    if len(set(ids)) != len(ids) or not all(ids):
        raise RespuestaInvalida("Cada pregunta necesita un identificador único")
    for p in preguntas:
        if p.get("tipo") not in TIPOS:
            raise RespuestaInvalida(f"Tipo de pregunta no válido: {p.get('tipo')}")
        if p["tipo"].startswith("seleccion") and len(p.get("opciones") or []) < 2:
            raise RespuestaInvalida(f"La pregunta '{p.get('texto')}' necesita al menos dos opciones")


def validar_respuestas(preguntas: list[dict], respuestas: dict) -> dict:
    """Devuelve solo las respuestas válidas y normalizadas; exige las obligatorias."""
    limpias = {}
    for p in preguntas:
        valor = respuestas.get(p["id"])
        if valor in (None, "", []):
            if p.get("obligatoria", True) and p["tipo"] != "abierta":
                raise RespuestaInvalida(f"Falta responder: {p['texto']}")
            continue
        tipo = p["tipo"]
        if tipo == "likert5" and not (isinstance(valor, int) and 1 <= valor <= 5):
            raise RespuestaInvalida(f"'{p['texto']}' se responde de 1 a 5")
        if tipo == "enps" and not (isinstance(valor, int) and 0 <= valor <= 10):
            raise RespuestaInvalida(f"'{p['texto']}' se responde de 0 a 10")
        if tipo == "seleccion_unica" and valor not in p["opciones"]:
            raise RespuestaInvalida(f"Opción no válida en '{p['texto']}'")
        if tipo == "seleccion_multiple" and not (
            isinstance(valor, list) and set(valor) <= set(p["opciones"])
        ):
            raise RespuestaInvalida(f"Opciones no válidas en '{p['texto']}'")
        if tipo == "abierta":
            valor = str(valor).strip()[:2000]
        limpias[p["id"]] = valor
    return limpias


def rango_antiguedad(ingreso: date | None, hoy: date) -> str:
    """Rangos amplios: nunca la fecha exacta (evita reidentificar por antigüedad)."""
    if ingreso is None:
        return "sin dato"
    anios = (hoy - ingreso).days / 365.25
    if anios < 1:
        return "menos de 1 año"
    if anios < 3:
        return "1 a 3 años"
    if anios < 5:
        return "3 a 5 años"
    return "5 años o más"


def enps(valores: list[int]) -> Decimal | None:
    """eNPS = % promotores (9-10) − % detractores (0-6)."""
    if not valores:
        return None
    promotores = sum(1 for v in valores if v >= 9)
    detractores = sum(1 for v in valores if v <= 6)
    return (Decimal(promotores - detractores) * 100 / len(valores)).quantize(DOS)


@dataclass
class Agregado:
    pregunta_id: str
    texto: str
    tipo: str
    dimension: str | None
    n: int
    promedio: Decimal | None = None
    favorable: Decimal | None = None  # % de 4 y 5 en likert
    enps: Decimal | None = None
    distribucion: dict | None = None
    textos: list[str] | None = None


def agregar(preguntas: list[dict], respuestas: list[dict], incluir_textos: bool) -> list[Agregado]:
    salida = []
    for p in preguntas:
        valores = [r[p["id"]] for r in respuestas if p["id"] in r]
        a = Agregado(p["id"], p["texto"], p["tipo"], p.get("dimension"), len(valores))
        if p["tipo"] in ("likert5", "enps") and valores:
            a.promedio = (Decimal(sum(valores)) / len(valores)).quantize(DOS)
            a.distribucion = {str(k): v for k, v in sorted(Counter(valores).items())}
            if p["tipo"] == "likert5":
                a.favorable = (Decimal(sum(1 for v in valores if v >= 4)) * 100 / len(valores)).quantize(DOS)
            else:
                a.enps = enps(valores)
        elif p["tipo"] == "seleccion_unica":
            a.distribucion = dict(Counter(valores))
        elif p["tipo"] == "seleccion_multiple":
            a.distribucion = dict(Counter(o for v in valores for o in v))
        elif p["tipo"] == "abierta":
            a.textos = sorted(valores) if incluir_textos else None  # orden alfabético, no de llegada
        salida.append(a)
    return salida
