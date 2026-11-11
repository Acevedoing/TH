from datetime import date

from app.reglas_legales.comites import (
    conformacion_convivencia,
    conformacion_copasst,
    escrutinio,
    leer_tabla,
    reunion_atrasada,
    vigencia_hasta,
)

COPASST = leer_tabla("10:1,50:2,500:3,1000:4")
CONVIVENCIA = leer_tabla("1:1,20:2")


def test_conformacion_copasst_por_tramos():
    assert conformacion_copasst(9, 10, COPASST).requiere_vigia
    assert [conformacion_copasst(n, 10, COPASST).por_parte for n in (10, 49, 50, 499, 500, 999, 1000)] == [
        1,
        1,
        2,
        2,
        3,
        3,
        4,
    ]


def test_conformacion_convivencia():
    assert conformacion_convivencia(19, CONVIVENCIA).por_parte == 1
    assert conformacion_convivencia(20, CONVIVENCIA).por_parte == 2
    assert conformacion_convivencia(0, CONVIVENCIA).por_parte == 1


def test_vigencia_y_reuniones():
    assert vigencia_hasta(date(2026, 3, 1), 2) == date(2028, 2, 29)
    assert not reunion_atrasada(date(2026, 10, 15), date(2026, 1, 1), date(2026, 11, 14), 30)
    assert reunion_atrasada(date(2026, 10, 1), date(2026, 1, 1), date(2026, 11, 14), 30)
    assert reunion_atrasada(None, date(2026, 8, 1), date(2026, 11, 14), 90)


def test_escrutinio_principales_suplentes_y_empates():
    elegidos, empate = escrutinio([("a", 10), ("b", 7), ("c", 7), ("d", 0)], 1)
    assert [(e.candidato_id, e.calidad) for e in elegidos] == [("a", "principal"), ("b", "suplente")]
    assert empate  # b y c empatan en el corte del suplente
    elegidos, empate = escrutinio([("a", 3), ("b", 2), ("c", 1)], 1)
    assert not empate and len(elegidos) == 2
    elegidos, _ = escrutinio([("a", 3), ("b", 0)], 1)
    assert [e.candidato_id for e in elegidos] == ["a"]  # sin votos no se elige
