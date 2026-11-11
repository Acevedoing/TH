"""Listas de tareas por defecto, usadas cuando la empresa no ha definido las suyas.

`dias` se cuenta en días hábiles desde el evento (inicio del contrato o fecha de retiro).
"""

from app.modules.ciclo_vida.models import AreaResponsable as A
from app.modules.ciclo_vida.models import TipoProceso

# (nombre, área responsable, días hábiles desde el evento, obligatoria)
TAREAS_POR_DEFECTO: dict[TipoProceso, list[tuple[str, A, int, bool]]] = {
    TipoProceso.ONBOARDING: [
        ("Contrato firmado y archivado en el expediente", A.TH, 0, True),
        ("Examen médico de ingreso con concepto de aptitud", A.HSEQ, 0, True),
        ("Afiliación a EPS, AFP, ARL y caja de compensación", A.TH, 0, True),
        ("Entrega de dotación y elementos de protección personal", A.HSEQ, 0, True),
        ("Equipo de trabajo y accesos a sistemas", A.TI, 0, False),
        ("Inducción en seguridad y salud en el trabajo", A.HSEQ, 1, True),
        ("Inducción corporativa", A.TH, 3, True),
        ("Entrenamiento en el puesto de trabajo", A.JEFE, 10, True),
        ("Seguimiento antes de terminar el periodo de prueba", A.JEFE, 35, False),
    ],
    TipoProceso.OFFBOARDING: [
        ("Carta de terminación o aceptación de la renuncia", A.TH, 0, True),
        ("Orden de examen médico de egreso (5 días hábiles)", A.HSEQ, 5, True),
        ("Bloqueo de accesos a sistemas y correo", A.TI, 0, True),
        ("Devolución de activos, herramientas y carné", A.ALMACEN, 1, True),
        ("Novedad de retiro en seguridad social (PILA)", A.TH, 0, True),
        ("Liquidación de salarios y prestaciones", A.CONTABILIDAD, 0, True),
        ("Certificado laboral (CST art. 57)", A.TH, 0, True),
        ("Entrevista de retiro", A.TH, 5, False),
        ("Entrega del puesto y transferencia de conocimiento", A.JEFE, 0, False),
    ],
}

# Áreas que deben firmar el paz y salvo de todo retiro.
AREAS_PAZ_SALVO = (A.JEFE, A.TI, A.ALMACEN, A.CONTABILIDAD)
