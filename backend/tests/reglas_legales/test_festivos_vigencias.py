from dataclasses import dataclass
from datetime import date

import pytest

from app.reglas_legales.festivos import domingo_de_pascua, es_dia_habil, festivos_colombia
from app.reglas_legales.vigencias import VigenciaSolapada, planificar_nueva_vigencia, resolver_vigente


def test_pascua():
    assert domingo_de_pascua(2025) == date(2025, 4, 20)
    assert domingo_de_pascua(2026) == date(2026, 4, 5)
    assert domingo_de_pascua(2027) == date(2027, 3, 28)


def test_festivos_2026():
    fechas = [f.fecha for f in festivos_colombia(2026)]
    esperadas = [
        (1, 1), (1, 12), (3, 23), (4, 2), (4, 3), (5, 1), (5, 18), (6, 8), (6, 15),
        (6, 29), (7, 20), (8, 7), (8, 17), (10, 12), (11, 2), (11, 16), (12, 8), (12, 25),
    ]  # fmt: skip
    assert fechas == [date(2026, m, d) for m, d in esperadas]


def test_festivos_coincidentes_se_fusionan_2025():
    festivos = {f.fecha: f for f in festivos_colombia(2025)}
    assert len(festivos) == 17
    assert festivos[date(2025, 6, 30)].nombre == "San Pedro y San Pablo / Sagrado Corazón"


def test_dia_habil():
    festivos = {f.fecha for f in festivos_colombia(2026)}
    assert not es_dia_habil(date(2026, 1, 12), festivos)  # Reyes trasladado
    assert not es_dia_habil(date(2026, 1, 11), festivos)  # domingo
    assert not es_dia_habil(date(2026, 1, 10), festivos)
    assert es_dia_habil(date(2026, 1, 10), festivos, sabado_habil=True)
    assert es_dia_habil(date(2026, 1, 13), festivos)


@dataclass
class V:
    id: int
    vigente_desde: date
    vigente_hasta: date | None


def test_resolver_y_planificar():
    vs = [V(1, date(2025, 1, 1), date(2025, 12, 31)), V(2, date(2026, 1, 1), None)]
    assert resolver_vigente(vs, date(2025, 6, 1)).id == 1
    assert resolver_vigente(vs, date(2024, 6, 1)) is None

    plan = planificar_nueva_vigencia(vs, date(2027, 1, 1), None)
    assert (plan.cerrar_id, plan.cerrar_hasta) == (2, date(2026, 12, 31))

    with pytest.raises(VigenciaSolapada):
        planificar_nueva_vigencia(vs, date(2025, 6, 1), None)  # dentro de una vigencia cerrada
    with pytest.raises(VigenciaSolapada):
        planificar_nueva_vigencia(vs, date(2024, 1, 1), None)  # se montaría sobre las posteriores
    assert planificar_nueva_vigencia(vs, date(2024, 1, 1), date(2024, 12, 31)).cerrar_id is None
