"""Indicadores de rotación (funciones puras, sin BD).

IR = retiros del periodo ÷ planta promedio × 100, con planta promedio = (inicio + fin) / 2.
"""

import calendar
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Vinculo:
    """Un contrato visto para la analítica."""

    colaborador_id: object
    inicio: date
    retiro: date | None  # último día trabajado; None si sigue vigente
    clasificacion: str | None = None  # voluntaria | involuntaria | otra
    causal: str | None = None
    area: str | None = None
    ingreso_empresa: date | None = None


@dataclass
class Periodo:
    etiqueta: str
    planta_inicio: int
    planta_fin: int
    retiros: int
    voluntarios: int
    involuntarios: int
    ir: Decimal | None
    ir_voluntaria: Decimal | None


@dataclass
class Resumen:
    meses: list[Periodo]
    anual: Periodo
    por_area: list[Periodo]
    por_causal: dict[str, int] = field(default_factory=dict)
    por_antiguedad: dict[str, int] = field(default_factory=dict)
    retiro_temprano_pct: Decimal | None = None  # retiros con menos de un año ÷ retiros


def _pct(n: int | Decimal, d: Decimal) -> Decimal | None:
    if not d:
        return None
    return (Decimal(n) * 100 / d).quantize(Decimal("0.01"), ROUND_HALF_UP)


def indice_rotacion(retiros: int, planta_inicio: int, planta_fin: int) -> Decimal | None:
    return _pct(retiros, Decimal(planta_inicio + planta_fin) / 2)


def planta(vinculos: list[Vinculo], dia: date) -> int:
    """Personas distintas con un contrato vigente ese día."""
    return len(
        {v.colaborador_id for v in vinculos if v.inicio <= dia and (v.retiro is None or v.retiro >= dia)}
    )


def _retiros_reales(vinculos: list[Vinculo]) -> list[Vinculo]:
    """Un retiro seguido de otro contrato al día siguiente es una recontratación, no un retiro."""
    por_persona: dict[object, list[Vinculo]] = {}
    for v in vinculos:
        por_persona.setdefault(v.colaborador_id, []).append(v)
    salida = []
    for v in vinculos:
        if v.retiro is None:
            continue
        continua = any(
            o is not v and o.inicio <= date.fromordinal(v.retiro.toordinal() + 1) and o.inicio > v.inicio
            for o in por_persona[v.colaborador_id]
        )
        if not continua:
            salida.append(v)
    return salida


def _periodo(
    etiqueta: str, vinculos: list[Vinculo], retiros: list[Vinculo], desde: date, hasta: date
) -> Periodo:
    en_rango = [r for r in retiros if desde <= r.retiro <= hasta]
    pi, pf = planta(vinculos, desde), planta(vinculos, hasta)
    vol = sum(r.clasificacion == "voluntaria" for r in en_rango)
    return Periodo(
        etiqueta=etiqueta,
        planta_inicio=pi,
        planta_fin=pf,
        retiros=len(en_rango),
        voluntarios=vol,
        involuntarios=sum(r.clasificacion == "involuntaria" for r in en_rango),
        ir=indice_rotacion(len(en_rango), pi, pf),
        ir_voluntaria=indice_rotacion(vol, pi, pf),
    )


def _rango(anios: float) -> str:
    if anios < 1:
        return "menos de 1 año"
    if anios < 3:
        return "1 a 3 años"
    if anios < 5:
        return "3 a 5 años"
    return "5 años o más"


def resumen_anual(vinculos: list[Vinculo], anio: int, hasta: date | None = None) -> Resumen:
    """Rotación mensual y anual. `hasta` corta el año en curso (no se proyectan meses futuros).

    La tasa anual usa la planta promedio de los meses transcurridos.
    """
    retiros = _retiros_reales(vinculos)
    ultimo_mes = 12 if hasta is None or hasta.year > anio else hasta.month
    meses = []
    for m in range(1, ultimo_mes + 1):
        inicio = date(anio, m, 1)
        fin = date(anio, m, calendar.monthrange(anio, m)[1])
        if hasta is not None and fin > hasta:
            fin = hasta
        meses.append(_periodo(f"{anio}-{m:02d}", vinculos, retiros, inicio, fin))

    total = sum(p.retiros for p in meses)
    vol = sum(p.voluntarios for p in meses)
    promedio = (
        Decimal(sum(p.planta_inicio + p.planta_fin for p in meses)) / (2 * len(meses))
        if meses
        else Decimal(0)
    )
    desde_anio = date(anio, 1, 1)
    fin_anio = date(anio, ultimo_mes, calendar.monthrange(anio, ultimo_mes)[1])
    if hasta is not None and fin_anio > hasta:
        fin_anio = hasta
    anual = Periodo(
        etiqueta=str(anio),
        planta_inicio=planta(vinculos, desde_anio),
        planta_fin=planta(vinculos, fin_anio),
        retiros=total,
        voluntarios=vol,
        involuntarios=sum(p.involuntarios for p in meses),
        ir=_pct(total, promedio),
        ir_voluntaria=_pct(vol, promedio),
    )

    del_anio = [r for r in retiros if desde_anio <= r.retiro <= fin_anio]
    por_area = []
    for area in sorted({v.area or "Sin área" for v in vinculos}):
        sub = [v for v in vinculos if (v.area or "Sin área") == area]
        p = _periodo(area, sub, [r for r in retiros if (r.area or "Sin área") == area], desde_anio, fin_anio)
        if p.retiros or p.planta_inicio or p.planta_fin:
            por_area.append(p)

    por_causal: dict[str, int] = {}
    por_antiguedad: dict[str, int] = {}
    tempranos = 0
    for r in del_anio:
        por_causal[r.causal or "sin dato"] = por_causal.get(r.causal or "sin dato", 0) + 1
        anios = (r.retiro - (r.ingreso_empresa or r.inicio)).days / 365.25
        rango = _rango(anios)
        por_antiguedad[rango] = por_antiguedad.get(rango, 0) + 1
        tempranos += anios < 1
    return Resumen(
        meses=meses,
        anual=anual,
        por_area=por_area,
        por_causal=por_causal,
        por_antiguedad=por_antiguedad,
        retiro_temprano_pct=_pct(tempranos, Decimal(len(del_anio))),
    )
