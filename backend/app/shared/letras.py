"""Números, pesos y fechas en letras, como se escriben en los contratos."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]  # fmt: skip
_HASTA_29 = ["cero", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
             "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiún",
             "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho",
             "veintinueve"]  # fmt: skip
_DECENAS = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
_CENTENAS = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos",
             "ochocientos", "novecientos"]  # fmt: skip


def _hasta_999(n: int) -> str:
    if n == 100:
        return "cien"
    partes = [_CENTENAS[n // 100]] if n >= 100 else []
    resto = n % 100
    if 0 < resto < 30:
        partes.append(_HASTA_29[resto])
    elif resto:
        unidad = resto % 10
        partes.append(_DECENAS[resto // 10] + (f" y {_HASTA_29[unidad]}" if unidad else ""))
    return " ".join(partes)


def _hasta_999999(n: int) -> str:
    miles, resto = divmod(n, 1000)
    partes = []
    if miles:
        partes.append("mil" if miles == 1 else f"{_hasta_999(miles)} mil")
    if resto:
        partes.append(_hasta_999(resto))
    return " ".join(partes)


def numero_en_letras(n: int) -> str:
    """Entero de 0 a 999.999 millones, en la forma que va antes de un sustantivo («veintiún», «un»)."""
    if not 0 <= n < 10**12:
        raise ValueError("Número fuera de rango")
    if n == 0:
        return "cero"
    millones, resto = divmod(n, 10**6)
    partes = []
    if millones:
        partes.append("un millón" if millones == 1 else f"{_hasta_999999(millones)} millones")
    if resto:
        partes.append(_hasta_999999(resto))
    return " ".join(partes)


def pesos_en_letras(valor: Decimal) -> str:
    valor = valor.quantize(Decimal("0.01"), ROUND_HALF_UP)
    entero, centavos = int(valor), int(valor % 1 * 100)
    texto = numero_en_letras(entero)
    # «dos millones de pesos», pero «dos millones quinientos mil pesos».
    de = " de" if entero and entero % 10**6 == 0 else ""
    texto += f"{de} {'peso' if entero == 1 else 'pesos'}"
    if centavos:
        texto += f" con {numero_en_letras(centavos)} {'centavo' if centavos == 1 else 'centavos'}"
    return f"{texto} M/CTE".upper()


def pesos(valor: Decimal) -> str:
    texto = f"{valor:,.2f}".removesuffix(".00")
    return "$ " + texto.translate(str.maketrans(",.", ".,"))


def fecha_en_letras(f: date) -> str:
    return f"{f.day} de {MESES[f.month - 1]} de {f.year}"
