from datetime import date

from app.reglas_legales.familia import Familiar, ParamsBeneficiarios, advertencias, edad

P = ParamsBeneficiarios(edad_max_hijo_eps=25, edad_max_hijo_ccf=18)
HOY = date(2026, 11, 11)


def _f(parentesco, nacimiento=None, eps=False, ccf=False, discapacidad=False):
    return Familiar(parentesco, nacimiento, eps, ccf, discapacidad)


def test_edad_con_corte_en_el_cumpleanos():
    assert edad(date(2001, 11, 11), HOY) == 25
    assert edad(date(2001, 11, 12), HOY) == 24


def test_hijos_por_edad_y_discapacidad():
    assert advertencias(_f("hijo", date(2001, 11, 12), eps=True), [], HOY, P) == []  # 24 años
    [aviso] = advertencias(_f("hijo", date(2001, 11, 11), eps=True), [], HOY, P)  # cumple 25 hoy
    assert "25 años" in aviso
    assert advertencias(_f("hijo", date(1990, 1, 1), eps=True, ccf=True, discapacidad=True), [], HOY, P) == []
    [aviso] = advertencias(_f("hijo", date(2008, 1, 1), eps=True, ccf=True), [], HOY, P)  # 18 años
    assert "caja" in aviso


def test_padres_y_pareja():
    hijo = _f("hijo", date(2015, 1, 1), eps=True)
    madre = _f("madre", date(1960, 1, 1), eps=True)
    assert advertencias(madre, [hijo, madre], HOY, P) == [
        "Los padres solo son beneficiarios en salud si no hay pareja ni hijos beneficiarios"
    ]
    assert advertencias(madre, [madre], HOY, P) == []
    a, b = _f("conyuge", eps=True), _f("companero_permanente", eps=True)
    assert len(advertencias(a, [a, b], HOY, P)) == 1
