"""Beneficiarios del núcleo familiar en salud (EPS) y caja de compensación. Funciones puras.

No bloquean el registro (la afiliación la aprueba la EPS o la caja); devuelven advertencias para que
Talento Humano revise los casos que no encajan en las reglas generales.
"""

from dataclasses import dataclass
from datetime import date

HIJOS = {"hijo", "hijastro"}
PAREJA = {"conyuge", "companero_permanente"}
PADRES = {"padre", "madre"}


@dataclass(frozen=True)
class ParamsBeneficiarios:
    edad_max_hijo_eps: int  # BENEFICIARIO_EPS_EDAD_MAX_HIJO
    edad_max_hijo_ccf: int  # BENEFICIARIO_CCF_EDAD_MAX_HIJO


def edad(nacimiento: date, hoy: date) -> int:
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))


@dataclass(frozen=True)
class Familiar:
    parentesco: str
    fecha_nacimiento: date | None
    beneficiario_eps: bool
    beneficiario_ccf: bool
    discapacidad: bool


def advertencias(f: Familiar, nucleo: list[Familiar], hoy: date, p: ParamsBeneficiarios) -> list[str]:
    """Advertencias de un familiar dado el resto del núcleo registrado."""
    avisos = []
    anios = edad(f.fecha_nacimiento, hoy) if f.fecha_nacimiento else None
    if f.parentesco in HIJOS and anios is not None and not f.discapacidad:
        if f.beneficiario_eps and anios >= p.edad_max_hijo_eps:
            avisos.append(
                f"Beneficiario en salud con {anios} años: el límite para hijos es {p.edad_max_hijo_eps} años"
            )
        if f.beneficiario_ccf and anios >= p.edad_max_hijo_ccf:
            avisos.append(
                f"Beneficiario en la caja con {anios} años: el límite para hijos es {p.edad_max_hijo_ccf} años"
            )
    if f.parentesco in PADRES and f.beneficiario_eps:
        otros = [
            x
            for x in nucleo
            if x is not f and x.beneficiario_eps and (x.parentesco in PAREJA or x.parentesco in HIJOS)
        ]
        if otros:
            avisos.append(
                "Los padres solo son beneficiarios en salud si no hay pareja ni hijos beneficiarios"
            )
    if f.parentesco in PAREJA and f.beneficiario_eps:
        parejas = [x for x in nucleo if x is not f and x.beneficiario_eps and x.parentesco in PAREJA]
        if parejas:
            avisos.append("Solo una pareja (cónyuge o compañero permanente) puede ser beneficiaria en salud")
    return avisos
