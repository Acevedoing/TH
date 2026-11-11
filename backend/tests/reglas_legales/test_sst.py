from datetime import date
from decimal import Decimal

from app.reglas_legales.sst import (
    NivelRiesgo,
    ParamsDotacion,
    cobertura,
    elegible_dotacion,
    fechas_entrega,
    limite_examen_egreso,
    proxima_bateria,
)

P = ParamsDotacion(smlmv=Decimal("1500000"), tope_smlmv=Decimal(2), antiguedad_min_meses=3)


def test_fechas_de_entrega():
    assert fechas_entrega(2026, "12-20, 04-30,08-31") == [
        date(2026, 4, 30),
        date(2026, 8, 31),
        date(2026, 12, 20),
    ]


def test_tope_salarial_inclusive():
    entrega = date(2026, 8, 31)
    assert elegible_dotacion(Decimal("3000000"), date(2025, 1, 1), entrega, P).elegible  # justo 2 SMLMV
    r = elegible_dotacion(Decimal("3000000.01"), date(2025, 1, 1), entrega, P)
    assert not r.elegible and r.tope_salarial == Decimal("3000000.00") and "Devenga más de 2" in r.motivo


def test_mas_de_tres_meses_a_la_fecha_de_entrega():
    entrega = date(2026, 4, 30)
    # Ingreso 30-ene: cumple tres meses justo el 30-abr, no "más de" tres meses.
    r = elegible_dotacion(Decimal("1500000"), date(2026, 1, 30), entrega, P)
    assert not r.elegible and r.cumple_antiguedad_el == date(2026, 4, 30)
    assert elegible_dotacion(Decimal("1500000"), date(2026, 1, 29), entrega, P).elegible
    assert not elegible_dotacion(Decimal("1500000"), None, entrega, P).elegible


def test_limite_examen_egreso_en_dias_habiles():
    # Retiro el viernes 4-dic-2026: lunes 7, martes 8 es festivo, miércoles 9, jueves 10, viernes 11, lunes 14.
    assert limite_examen_egreso(date(2026, 12, 4), 5, {date(2026, 12, 8)}) == date(2026, 12, 14)


def test_periodicidad_bateria_psicosocial():
    aplicada = date(2026, 3, 15)
    assert proxima_bateria(aplicada, NivelRiesgo.ALTO, 12, 24) == date(2027, 3, 15)
    assert proxima_bateria(aplicada, NivelRiesgo.MUY_ALTO, 12, 24) == date(2027, 3, 15)
    assert proxima_bateria(aplicada, NivelRiesgo.MEDIO, 12, 24) == date(2028, 3, 15)
    assert proxima_bateria(aplicada, NivelRiesgo.SIN_RIESGO, 12, 24) == date(2028, 3, 15)
    assert cobertura(45, 50) == Decimal("90.00") and cobertura(0, 0) is None
