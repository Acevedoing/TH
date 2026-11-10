"""Incapacidades: quién paga cada día y cuánto. Funciones puras.

Origen común: días 1..N empleador (Decreto 2943/2013), luego EPS hasta el día 180,
AFP del 181 al 540 y, desde el 541, de nuevo EPS (Ley 1753/2015 art. 67).
Origen laboral: ARL (Ley 1562/2012). Las prórrogas continúan el conteo de la incapacidad inicial.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

DOS_DECIMALES = Decimal("0.01")


class Origen(StrEnum):
    COMUN = "comun"
    LABORAL = "laboral"


class Pagador(StrEnum):
    EMPLEADOR = "empleador"
    EPS = "eps"
    AFP = "afp"
    ARL = "arl"


@dataclass(frozen=True)
class ParamsIncapacidad:
    dias_empleador: int
    porcentaje_comun: Decimal
    dia_inicio_afp: int
    dia_fin_afp: int
    porcentaje_laboral: Decimal


@dataclass(frozen=True)
class Tramo:
    pagador: Pagador
    dia_desde: int  # número de día dentro de la incapacidad acumulada
    dia_hasta: int
    fecha_desde: date
    fecha_hasta: date
    porcentaje: Decimal

    @property
    def dias(self) -> int:
        return self.dia_hasta - self.dia_desde + 1


def _pagador(origen: Origen, dia: int, p: ParamsIncapacidad) -> Pagador:
    if origen == Origen.LABORAL:
        return Pagador.ARL
    if dia <= p.dias_empleador:
        return Pagador.EMPLEADOR
    if p.dia_inicio_afp <= dia <= p.dia_fin_afp:
        return Pagador.AFP
    return Pagador.EPS


def distribuir(
    origen: Origen, fecha_inicio: date, dias: int, dias_previos: int, p: ParamsIncapacidad
) -> list[Tramo]:
    """Tramos por pagador. `dias_previos` = días acumulados por la cadena de prórrogas anterior."""
    porcentaje = p.porcentaje_laboral if origen == Origen.LABORAL else p.porcentaje_comun
    tramos: list[Tramo] = []
    for i in range(dias):
        dia = dias_previos + i + 1
        fecha = fecha_inicio + timedelta(days=i)
        pagador = _pagador(origen, dia, p)
        if tramos and tramos[-1].pagador == pagador:
            ultimo = tramos[-1]
            tramos[-1] = Tramo(pagador, ultimo.dia_desde, dia, ultimo.fecha_desde, fecha, porcentaje)
        else:
            tramos.append(Tramo(pagador, dia, dia, fecha, fecha, porcentaje))
    return tramos


def valor_diario(salario_mensual: Decimal, porcentaje: Decimal, smlmv: Decimal, origen: Origen) -> Decimal:
    """Auxilio diario sobre salario/30. En origen común nunca inferior al SMLMV diario."""
    valor = salario_mensual / 30 * porcentaje
    if origen == Origen.COMUN:
        valor = max(valor, smlmv / 30)
    return valor.quantize(DOS_DECIMALES)


def es_prorroga(fin_anterior: date, inicio_nueva: date, max_interrupcion: int) -> bool:
    """Prórroga: misma causa y sin interrupción mayor a `max_interrupcion` días (Decreto 1427/2022)."""
    return inicio_nueva > fin_anterior and (inicio_nueva - fin_anterior).days - 1 <= max_interrupcion
