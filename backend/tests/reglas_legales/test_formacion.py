from datetime import date
from decimal import Decimal

import pytest

from app.reglas_legales import formacion as f

SECRETO = b"secreto-de-prueba"


def test_qr_rotativo_acepta_ventana_actual_y_anterior():
    t = 1_000_000.0
    actual = f.token_qr(SECRETO, "s1", f.ventana_actual(t))
    assert f.token_valido(SECRETO, "s1", actual, t)
    assert f.token_valido(SECRETO, "s1", actual, t + f.VENTANA_QR_SEGUNDOS)  # ventana anterior
    assert not f.token_valido(SECRETO, "s1", actual, t + 2 * f.VENTANA_QR_SEGUNDOS)  # reenviado tarde
    assert not f.token_valido(SECRETO, "otra-sesion", actual, t)


def test_calificar():
    preguntas = [{"texto": "a", "opciones": ["x", "y"], "correcta": 1}] * 4
    nota = f.calificar(preguntas, [1, 1, 1, 0], 70)
    assert (nota.correctas, nota.puntaje, nota.aprobado) == (3, Decimal("75.00"), True)
    assert not f.calificar(preguntas, [1, 0, 0, 0], 70).aprobado
    with pytest.raises(ValueError):
        f.calificar(preguntas, [1], 70)


def test_vencimiento_y_codigo():
    assert f.vencimiento(date(2026, 1, 31), 12) == date(2027, 1, 30)
    assert f.vencimiento(date(2026, 1, 31), None) is None
    codigo = f.codigo_verificacion()
    assert len(codigo) == 14 and codigo.count("-") == 2 and not set(codigo) & set("01OI")


@pytest.mark.parametrize(
    ("vence", "tiene", "ingreso", "esperado"),
    [
        (None, True, None, f.Semaforo.VIGENTE),
        (date(2027, 6, 1), True, None, f.Semaforo.VIGENTE),
        (date(2026, 12, 1), True, None, f.Semaforo.POR_VENCER),
        (date(2026, 10, 1), True, None, f.Semaforo.VENCIDO),
        (None, False, date(2026, 11, 1), f.Semaforo.PENDIENTE),
        (None, False, date(2026, 9, 1), f.Semaforo.ATRASADO),
    ],
)
def test_semaforo(vence, tiene, ingreso, esperado):
    assert f.semaforo(vence, tiene, ingreso, 30, date(2026, 11, 10)) == esperado
