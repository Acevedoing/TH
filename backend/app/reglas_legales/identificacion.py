"""Validaciones de identificación tributaria (DIAN)."""

_PESOS_DV = (3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71)


def digito_verificacion_nit(nit: str) -> int:
    """Dígito de verificación del NIT según el algoritmo módulo 11 de la DIAN."""
    digitos = nit.strip().replace(".", "").replace(" ", "")
    if not digitos.isdigit() or len(digitos) > len(_PESOS_DV):
        raise ValueError("El NIT debe contener solo dígitos (máximo 15)")
    suma = sum(int(d) * p for d, p in zip(reversed(digitos), _PESOS_DV, strict=False))
    residuo = suma % 11
    return residuo if residuo in (0, 1) else 11 - residuo
