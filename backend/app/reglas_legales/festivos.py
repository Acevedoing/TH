"""Festivos de Colombia según la Ley 51 de 1983 ("Ley Emiliani")."""

from dataclasses import dataclass
from datetime import date, timedelta

_FIJOS = [
    (1, 1, "Año Nuevo"),
    (5, 1, "Día del Trabajo"),
    (7, 20, "Día de la Independencia"),
    (8, 7, "Batalla de Boyacá"),
    (12, 8, "Inmaculada Concepción"),
    (12, 25, "Navidad"),
]

# Se trasladan al lunes siguiente si no caen en lunes.
_TRASLADABLES = [
    (1, 6, "Reyes Magos"),
    (3, 19, "San José"),
    (6, 29, "San Pedro y San Pablo"),
    (8, 15, "Asunción de la Virgen"),
    (10, 12, "Día de la Raza"),
    (11, 1, "Todos los Santos"),
    (11, 11, "Independencia de Cartagena"),
]


@dataclass(frozen=True)
class Festivo:
    fecha: date
    nombre: str
    tipo: str  # fijo | emiliani | pascua


def domingo_de_pascua(anio: int) -> date:
    """Algoritmo anónimo gregoriano (Meeus/Jones/Butcher)."""
    a = anio % 19
    b, c = divmod(anio, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes, dia = divmod(h + l_ - 7 * m + 114, 31)
    return date(anio, mes, dia + 1)


def _lunes_siguiente(fecha: date) -> date:
    return fecha + timedelta(days=(7 - fecha.weekday()) % 7)


def festivos_colombia(anio: int) -> list[Festivo]:
    pascua = domingo_de_pascua(anio)
    lista = [Festivo(date(anio, m, d), n, "fijo") for m, d, n in _FIJOS]
    lista += [Festivo(_lunes_siguiente(date(anio, m, d)), n, "emiliani") for m, d, n in _TRASLADABLES]
    lista += [
        Festivo(pascua - timedelta(days=3), "Jueves Santo", "pascua"),
        Festivo(pascua - timedelta(days=2), "Viernes Santo", "pascua"),
        Festivo(pascua + timedelta(days=43), "Ascensión del Señor", "pascua"),
        Festivo(pascua + timedelta(days=64), "Corpus Christi", "pascua"),
        Festivo(pascua + timedelta(days=71), "Sagrado Corazón", "pascua"),
    ]
    # Dos festivos pueden coincidir el mismo lunes (p. ej. 30-jun-2025): se fusionan en un solo día.
    por_fecha: dict[date, Festivo] = {}
    for f in lista:
        previo = por_fecha.get(f.fecha)
        por_fecha[f.fecha] = Festivo(f.fecha, f"{previo.nombre} / {f.nombre}", previo.tipo) if previo else f
    return sorted(por_fecha.values(), key=lambda f: f.fecha)


def es_dia_habil(fecha: date, festivos: set[date], sabado_habil: bool = False) -> bool:
    if fecha in festivos or fecha.weekday() == 6:
        return False
    return sabado_habil or fecha.weekday() != 5


def dias_habiles(inicio: date, fin: date, festivos: set[date], sabado_habil: bool = False) -> int:
    """Días hábiles entre inicio y fin, ambos incluidos."""
    return sum(
        es_dia_habil(inicio + timedelta(days=i), festivos, sabado_habil)
        for i in range((fin - inicio).days + 1)
    )


def siguiente_dia_habil(fecha: date, festivos: set[date], sabado_habil: bool = False) -> date:
    """Primer día hábil estrictamente posterior a `fecha` (p. ej. fecha de reintegro)."""
    dia = fecha + timedelta(days=1)
    while not es_dia_habil(dia, festivos, sabado_habil):
        dia += timedelta(days=1)
    return dia


def sumar_dias_habiles(fecha: date, dias: int, festivos: set[date], sabado_habil: bool = False) -> date:
    """`dias` días hábiles después de `fecha` (0 = la misma fecha). P. ej. el plazo de 5 días
    hábiles para el examen médico de egreso (Res. 2346/2007, art. 6)."""
    for _ in range(dias):
        fecha = siguiente_dia_habil(fecha, festivos, sabado_habil)
    return fecha
