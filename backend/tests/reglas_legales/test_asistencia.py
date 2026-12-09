from datetime import date, datetime
from decimal import Decimal

from app.reglas_legales import asistencia as a
from app.reglas_legales import indicadores as ind

D = date(2026, 11, 18)


def m(tipo: str, texto: str) -> a.Marca:
    return a.Marca(tipo, datetime.fromisoformat(texto))


def test_emparejar_jornada_diurna_con_pausa():
    j = a.emparejar(
        [m("entrada", "2026-11-18T07:00"), m("salida", "2026-11-18T12:00"), m("entrada", "2026-11-18T13:00"), m("salida", "2026-11-18T17:00")],
        D,
    )  # fmt: skip
    assert j.minutos == 540 and j.horas == Decimal("9.00") and not j.incompleta


def test_turno_nocturno_pertenece_al_dia_de_entrada():
    marcas = [m("salida", "2026-11-18T06:00"), m("entrada", "2026-11-18T22:00"), m("salida", "2026-11-19T06:00"), m("entrada", "2026-11-19T22:00")]  # fmt: skip
    j = a.emparejar(marcas, D)
    assert j.intervalos == [(datetime(2026, 11, 18, 22), datetime(2026, 11, 19, 6))] and not j.incompleta
    # La entrada del día siguiente queda abierta en su propia jornada.
    assert a.emparejar(marcas, date(2026, 11, 19)).incompleta


def test_marcas_faltantes():
    j = a.emparejar([m("entrada", "2026-11-18T07:00")], D)
    assert j.incompleta and j.minutos == 0 and "sin salida" in j.observaciones[0]
    j = a.emparejar([m("entrada", "2026-11-18T07:00"), m("entrada", "2026-11-18T08:00"), m("salida", "2026-11-18T16:00")], D)  # fmt: skip
    assert j.incompleta and j.minutos == 480


def test_segmentos_ordinario_y_extra():
    intervalos = [(datetime(2026, 11, 18, 7), datetime(2026, 11, 18, 12)), (datetime(2026, 11, 18, 13), datetime(2026, 11, 18, 18))]  # fmt: skip
    ordinarias = a.horas_ordinarias_diarias(Decimal(42), sabado_laboral=False)
    assert ordinarias == Decimal("8.40")
    assert a.segmentos(intervalos, ordinarias) == [
        (datetime(2026, 11, 18, 7), datetime(2026, 11, 18, 12), False),
        (datetime(2026, 11, 18, 13), datetime(2026, 11, 18, 16, 24), False),
        (datetime(2026, 11, 18, 16, 24), datetime(2026, 11, 18, 18), True),
    ]
    assert a.horas_ordinarias_diarias(Decimal(42), sabado_laboral=True) == Decimal("7.00")


def test_siguiente_tipo_y_distancia():
    ahora = datetime(2026, 11, 18, 17)
    assert a.siguiente_tipo(None, ahora) == "entrada"
    assert a.siguiente_tipo(m("entrada", "2026-11-18T07:00"), ahora) == "salida"
    assert a.siguiente_tipo(m("entrada", "2026-11-17T07:00"), ahora) == "entrada"  # entrada olvidada de ayer
    assert a.siguiente_tipo(m("salida", "2026-11-18T12:00"), ahora) == "entrada"
    # ~111 m por cada 0,001° de latitud.
    assert 105 < a.distancia_m(4.6, -74.08, 4.601, -74.08) < 115


def test_indicadores():
    festivos = {date(2026, 12, 8)}
    # Semana del 7 al 13 de diciembre de 2026: lunes a viernes menos el festivo del martes 8.
    assert ind.dias_laborables(date(2026, 12, 7), date(2026, 12, 13), festivos, sabado_laboral=False) == 4
    assert ind.dias_laborables(date(2026, 12, 7), date(2026, 12, 13), festivos, sabado_laboral=True) == 5
    assert ind.tasa(3, 40) == Decimal("7.50") and ind.tasa(1, 0) is None
    assert ind.planta_promedio(10, 12) == 11
    assert ind.interseccion(date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 20), date(2026, 2, 5)) == (date(2026, 1, 20), date(2026, 1, 31))  # fmt: skip
