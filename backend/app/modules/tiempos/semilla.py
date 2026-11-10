"""Tipos de novedad iniciales. Los topes legales se leen de parámetros con vigencia, no de aquí.

Las licencias de la Ley 2466/2025 (citas médicas, obligaciones escolares) se cargan como permisos
remunerados por horas; su alcance exacto debe validarse con asesoría jurídica.
"""

from app.modules.tiempos.models import CategoriaNovedad as Cat
from app.modules.tiempos.models import Unidad as U
from app.reglas_legales.codigos import CodigoParametro as C

# (codigo, nombre, categoria, remunerada, unidad, parametro_dias_max, requiere_soporte, norma)
TIPOS_NOVEDAD = [
    ("VAC", "Vacaciones", Cat.VACACIONES, True, U.DIAS_HABILES, None, False, "CST art. 186"),
    ("LMA", "Licencia de maternidad", Cat.LICENCIA_REMUNERADA, True, U.DIAS_CALENDARIO, C.LICENCIA_MATERNIDAD_SEMANAS, True, "Ley 1822/2017"),
    ("LPA", "Licencia de paternidad", Cat.LICENCIA_REMUNERADA, True, U.DIAS_CALENDARIO, C.LICENCIA_PATERNIDAD_SEMANAS, True, "Ley 2114/2021"),
    ("LLU", "Licencia de luto", Cat.LICENCIA_REMUNERADA, True, U.DIAS_HABILES, C.LICENCIA_LUTO_DIAS_HABILES, True, "Ley 1280/2009"),
    ("LCA", "Calamidad doméstica", Cat.LICENCIA_REMUNERADA, True, U.DIAS_HABILES, None, True, "CST art. 57 num. 6"),
    ("LCM", "Cita médica especializada", Cat.PERMISO, True, U.HORAS, None, True, "Ley 2466/2025 (verificar alcance)"),
    ("LOE", "Obligaciones escolares de hijos", Cat.PERMISO, True, U.HORAS, None, False, "Ley 2466/2025 (verificar alcance)"),
    ("PRE", "Permiso remunerado", Cat.PERMISO, True, U.HORAS, None, False, "Reglamento interno de trabajo"),
    ("LNR", "Licencia no remunerada", Cat.LICENCIA_NO_REMUNERADA, False, U.DIAS_CALENDARIO, None, False, "CST art. 51 num. 4"),
    ("SUS", "Suspensión disciplinaria", Cat.SUSPENSION, False, U.DIAS_CALENDARIO, None, True, "CST art. 51 num. 5"),
    ("AUS", "Ausencia injustificada", Cat.AUSENCIA, False, U.DIAS_CALENDARIO, None, False, "Reglamento interno de trabajo"),
]  # fmt: skip
