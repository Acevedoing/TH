"""Cálculo del desempeño (funciones puras, sin BD).

- Competencias: promedio por relación (auto, jefe, pares, colaboradores) ponderado con los pesos del
  ciclo; los pesos se renormalizan entre las relaciones que sí calificaron.
- Pares y colaboradores con menos de `MIN_ANONIMATO` evaluadores se fusionan en "otros": con uno
  solo, su promedio sería la calificación de una persona identificable.
- Objetivos: suma de peso × cumplimiento (tope `TOPE_CUMPLIMIENTO` %) / 100.
- Final: pesos del ciclo entre objetivos y competencias (si no hay objetivos, solo competencias).
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

DOS = Decimal("0.01")
MIN_ANONIMATO = 3
TOPE_CUMPLIMIENTO = Decimal(100)

PESOS_POR_METODOLOGIA: dict[str, dict[str, int]] = {
    "90": {"jefe": 100},
    "180": {"jefe": 70, "auto": 30},
    "360": {"jefe": 50, "auto": 20, "par": 15, "colaborador": 15},
}


def _q(x: Decimal) -> Decimal:
    return x.quantize(DOS, ROUND_HALF_UP)


@dataclass(frozen=True)
class Nota:
    relacion: str
    competencia_id: object
    puntaje: int


@dataclass
class ResultadoCompetencia:
    competencia_id: object
    por_relacion: dict[str, Decimal]
    nivel: Decimal  # ponderado, en la escala del ciclo
    esperado: int | None
    brecha: bool


@dataclass
class ResultadoEvaluacion:
    competencias: list[ResultadoCompetencia] = field(default_factory=list)
    puntaje_competencias: Decimal | None = None  # 0..100
    puntaje_objetivos: Decimal | None = None  # 0..100
    puntaje_final: Decimal | None = None


def agrupar_relaciones(notas: list[Nota], evaluadores_por_relacion: dict[str, int]) -> list[Nota]:
    """Fusiona pares y colaboradores en "otros" si alguno no alcanza el mínimo de anonimato."""
    pequenos = [r for r in ("par", "colaborador") if 0 < evaluadores_por_relacion.get(r, 0) < MIN_ANONIMATO]
    if not pequenos:
        return notas
    return [
        Nota("otros", n.competencia_id, n.puntaje) if n.relacion in ("par", "colaborador") else n
        for n in notas
    ]


def _pesos_efectivos(pesos: dict[str, int | float], relaciones: set[str]) -> dict[str, Decimal]:
    base = {r: Decimal(str(p)) for r, p in pesos.items() if p}
    if "otros" in relaciones:
        base["otros"] = base.pop("par", Decimal(0)) + base.pop("colaborador", Decimal(0))
    presentes = {r: p for r, p in base.items() if r in relaciones}
    total = sum(presentes.values())
    if not total:  # nadie con peso calificó: promedio simple de lo que haya
        return {r: Decimal(1) / len(relaciones) for r in relaciones}
    return {r: p / total for r, p in presentes.items()}


def calcular(
    notas: list[Nota],
    evaluadores_por_relacion: dict[str, int],
    esperados: dict[object, int],
    escala_max: int,
    pesos_relaciones: dict[str, int | float],
    objetivos: list[tuple[Decimal, Decimal | None]],  # (peso, cumplimiento_pct)
    peso_objetivos: Decimal,
    peso_competencias: Decimal,
) -> ResultadoEvaluacion:
    notas = agrupar_relaciones(notas, evaluadores_por_relacion)
    r = ResultadoEvaluacion()
    for comp in sorted({n.competencia_id for n in notas} | set(esperados), key=str):
        propias = [n for n in notas if n.competencia_id == comp]
        por_relacion: dict[str, Decimal] = {}
        for rel in {n.relacion for n in propias}:
            valores = [n.puntaje for n in propias if n.relacion == rel]
            por_relacion[rel] = Decimal(sum(valores)) / len(valores)
        if not por_relacion:
            continue
        pesos = _pesos_efectivos(pesos_relaciones, set(por_relacion))
        nivel = sum((por_relacion[rel] * p for rel, p in pesos.items()), Decimal(0))
        esperado = esperados.get(comp)
        r.competencias.append(
            ResultadoCompetencia(
                competencia_id=comp,
                por_relacion={k: _q(v) for k, v in por_relacion.items()},
                nivel=_q(nivel),
                esperado=esperado,
                brecha=esperado is not None and _q(nivel) < esperado,
            )
        )
    if r.competencias:
        promedio = sum((c.nivel for c in r.competencias), Decimal(0)) / len(r.competencias)
        r.puntaje_competencias = _q(promedio * 100 / escala_max)

    medidos = [(peso, c) for peso, c in objetivos if c is not None]
    if medidos:
        total_peso = sum((p for p, _ in medidos), Decimal(0))
        r.puntaje_objetivos = _q(
            sum((p * min(c, TOPE_CUMPLIMIENTO) for p, c in medidos), Decimal(0)) / total_peso
        )

    partes = []
    if r.puntaje_objetivos is not None:
        partes.append((r.puntaje_objetivos, peso_objetivos))
    if r.puntaje_competencias is not None:
        partes.append((r.puntaje_competencias, peso_competencias))
    peso_total = sum((p for _, p in partes), Decimal(0))
    if partes and peso_total:
        r.puntaje_final = _q(sum((v * p for v, p in partes), Decimal(0)) / peso_total)
    return r


# ---------- periodo de prueba ----------


def fin_periodo_prueba(inicio: date, dias: int) -> date | None:
    """Último día del periodo de prueba pactado (CST art. 78)."""
    return inicio + timedelta(days=dias - 1) if dias > 0 else None
