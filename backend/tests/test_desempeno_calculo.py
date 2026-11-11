from datetime import date
from decimal import Decimal

from app.modules.desempeno.calculo import PESOS_POR_METODOLOGIA, Nota, calcular, fin_periodo_prueba

P360 = PESOS_POR_METODOLOGIA["360"]


def _calc(notas, evaluadores, esperados=None, objetivos=(), pesos=P360):
    return calcular(notas, evaluadores, esperados or {}, 5, pesos, list(objetivos), Decimal(40), Decimal(60))


def test_ponderacion_por_relacion():
    notas = [Nota("jefe", "c", 4), Nota("auto", "c", 5)]
    r = _calc(notas, {"jefe": 1, "auto": 1}, {"c": 4})
    # Solo jefe (50) y auto (20) calificaron: se renormaliza a 5/7 y 2/7.
    c = r.competencias[0]
    assert c.nivel == Decimal("4.29") and not c.brecha
    assert r.puntaje_competencias == Decimal("85.80") and r.puntaje_final == Decimal("85.80")


def test_pares_pocos_se_fusionan_para_no_identificarlos():
    notas = [Nota("jefe", "c", 3), Nota("par", "c", 1), Nota("par", "c", 2), Nota("colaborador", "c", 5)]
    r = _calc(notas, {"jefe": 1, "par": 2, "colaborador": 1})
    assert set(r.competencias[0].por_relacion) == {"jefe", "otros"}
    assert r.competencias[0].por_relacion["otros"] == Decimal("2.67")
    con_tres = _calc(
        [Nota("par", "c", 2)] * 3 + [Nota("colaborador", "c", 4)] * 3, {"par": 3, "colaborador": 3}
    )
    assert set(con_tres.competencias[0].por_relacion) == {"par", "colaborador"}


def test_brecha_y_objetivos_con_tope():
    notas = [Nota("jefe", "a", 2), Nota("jefe", "b", 5)]
    objetivos = [(Decimal(60), Decimal(120)), (Decimal(40), Decimal(50)), (Decimal(0), None)]
    r = _calc(notas, {"jefe": 1}, {"a": 4, "b": 3}, objetivos, PESOS_POR_METODOLOGIA["90"])
    brechas = {c.competencia_id: c.brecha for c in r.competencias}
    assert brechas == {"a": True, "b": False}
    assert r.puntaje_competencias == Decimal("70.00")  # (2 + 5) / 2 = 3,5 de 5
    assert r.puntaje_objetivos == Decimal("80.00")  # 60×100 + 40×50 (el 120 % se topa en 100)
    assert r.puntaje_final == Decimal("74.00")  # 40 % objetivos + 60 % competencias


def test_sin_calificaciones_no_hay_puntaje():
    r = _calc([], {}, {"a": 3})
    assert r.competencias == [] and r.puntaje_final is None


def test_fin_del_periodo_de_prueba():
    assert fin_periodo_prueba(date(2026, 8, 1), 60) == date(2026, 9, 29)
    assert fin_periodo_prueba(date(2026, 8, 1), 0) is None
