"""Reglas de comités: conformación según el número de trabajadores, vigencia, reuniones y escrutinio.
Funciones puras: reciben los parámetros ya resueltos con la fecha del hecho."""

from dataclasses import dataclass
from datetime import date, timedelta

from app.reglas_legales.contratos import sumar_anios


def leer_tabla(texto: str) -> list[tuple[int, int]]:
    """ "10:1,50:2,500:3" → [(10, 1), (50, 2), (500, 3)]: desde N trabajadores, X representantes por parte."""
    filas = []
    for parte in texto.split(","):
        minimo, por_parte = (int(x) for x in parte.strip().split(":"))
        filas.append((minimo, por_parte))
    return sorted(filas)


def representantes(trabajadores: int, tabla: list[tuple[int, int]]) -> int:
    """Representantes por cada parte (empleador y trabajadores), cada uno con su suplente."""
    aplicable = 0
    for minimo, por_parte in tabla:
        if trabajadores >= minimo:
            aplicable = por_parte
    return aplicable


@dataclass(frozen=True)
class Conformacion:
    requiere_vigia: bool  # menos del mínimo: un vigía de SST en lugar de COPASST
    por_parte: int
    norma: str


def conformacion_copasst(trabajadores: int, minimo: int, tabla: list[tuple[int, int]]) -> Conformacion:
    if trabajadores < minimo:
        return Conformacion(True, 1, f"Menos de {minimo} trabajadores: vigía de SST")
    return Conformacion(False, representantes(trabajadores, tabla), "COPASST paritario")


def conformacion_convivencia(trabajadores: int, tabla: list[tuple[int, int]]) -> Conformacion:
    return Conformacion(False, max(representantes(trabajadores, tabla), 1), "Comité de Convivencia paritario")


def vigencia_hasta(desde: date, anios: int) -> date:
    """El periodo del comité termina el día anterior a cumplir los años de vigencia."""
    return sumar_anios(desde, anios) - timedelta(days=1)


def reunion_atrasada(ultima: date | None, desde: date, hoy: date, dias: int) -> bool:
    """Atrasada si pasaron más de `dias` desde la última reunión (o desde la instalación)."""
    return (hoy - (ultima or desde)).days > dias


@dataclass(frozen=True)
class Elegido:
    candidato_id: object
    votos: int
    calidad: str  # principal | suplente


def escrutinio(votos: list[tuple[object, int]], por_parte: int) -> tuple[list[Elegido], bool]:
    """Los más votados son principales; los siguientes, suplentes. Devuelve también si hubo empate
    en el corte (que debe resolverse según el reglamento de la elección, no por el sistema)."""
    orden = sorted(votos, key=lambda x: -x[1])
    elegidos = [
        Elegido(c, v, "principal" if i < por_parte else "suplente")
        for i, (c, v) in enumerate(orden[: 2 * por_parte])
        if v > 0
    ]
    corte = 2 * por_parte
    empate = len(orden) > corte and orden[corte - 1][1] == orden[corte][1] and orden[corte][1] > 0
    principal_empate = (
        len(orden) > por_parte and orden[por_parte - 1][1] == orden[por_parte][1] and orden[por_parte][1] > 0
    )
    return elegidos, empate or principal_empate
