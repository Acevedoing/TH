"""Reglas de contratación (CST, Ley 2466 de 2025). Funciones puras: los valores legales llegan resueltos."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum


class TipoContrato(StrEnum):
    INDEFINIDO = "indefinido"
    FIJO = "fijo"
    OBRA_LABOR = "obra_labor"
    APRENDIZAJE = "aprendizaje"
    PRACTICA_LABORAL = "practica_laboral"
    OCASIONAL = "ocasional"


class TipoSalario(StrEnum):
    ORDINARIO = "ordinario"
    INTEGRAL = "integral"


class CausalTerminacion(StrEnum):
    RENUNCIA = "renuncia"
    MUTUO_ACUERDO = "mutuo_acuerdo"
    JUSTA_CAUSA_EMPLEADOR = "justa_causa_empleador"
    SIN_JUSTA_CAUSA = "sin_justa_causa"
    VENCIMIENTO_PLAZO = "vencimiento_plazo"
    FIN_OBRA = "fin_obra"
    PERIODO_PRUEBA = "periodo_prueba"
    PENSION = "pension"
    FALLECIMIENTO = "fallecimiento"


class ClasificacionRetiro(StrEnum):
    VOLUNTARIA = "voluntaria"
    INVOLUNTARIA = "involuntaria"
    OTRA = "otra"


_CLASIFICACION = {
    CausalTerminacion.RENUNCIA: ClasificacionRetiro.VOLUNTARIA,
    CausalTerminacion.MUTUO_ACUERDO: ClasificacionRetiro.VOLUNTARIA,
    CausalTerminacion.JUSTA_CAUSA_EMPLEADOR: ClasificacionRetiro.INVOLUNTARIA,
    CausalTerminacion.SIN_JUSTA_CAUSA: ClasificacionRetiro.INVOLUNTARIA,
    CausalTerminacion.VENCIMIENTO_PLAZO: ClasificacionRetiro.INVOLUNTARIA,
    CausalTerminacion.FIN_OBRA: ClasificacionRetiro.INVOLUNTARIA,
    CausalTerminacion.PERIODO_PRUEBA: ClasificacionRetiro.INVOLUNTARIA,
    CausalTerminacion.PENSION: ClasificacionRetiro.OTRA,
    CausalTerminacion.FALLECIMIENTO: ClasificacionRetiro.OTRA,
}

_SIN_FECHA_FIN = {TipoContrato.INDEFINIDO}
_CON_FECHA_FIN = {TipoContrato.FIJO, TipoContrato.APRENDIZAJE, TipoContrato.PRACTICA_LABORAL}
MIN_CARACTERES_OBRA = 30


class ErrorContrato(ValueError):
    def __init__(self, errores: list[str]) -> None:
        super().__init__("; ".join(errores))
        self.errores = errores


def clasificar_causal(causal: CausalTerminacion) -> ClasificacionRetiro:
    return _CLASIFICACION[causal]


def sumar_anios(fecha: date, anios: int) -> date:
    try:
        return fecha.replace(year=fecha.year + anios)
    except ValueError:  # 29 de febrero
        return fecha.replace(year=fecha.year + anios, day=28)


def sumar_meses(fecha: date, meses: int) -> date:
    total = fecha.month - 1 + meses
    anio, mes = fecha.year + total // 12, total % 12 + 1
    ultimo = (date(anio + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)).day
    return date(anio, mes, min(fecha.day, ultimo))


def dias_periodo(inicio: date, fin: date) -> int:
    return (fin - inicio).days + 1


def duracion_calendario(inicio: date, fin: date) -> tuple[int, int]:
    """Duración de un periodo como (meses completos, días restantes): 1-ene a 31-mar = (3, 0)."""
    meses = 0
    while sumar_meses(inicio, meses + 1) - timedelta(days=1) <= fin:
        meses += 1
    return meses, (fin - sumar_meses(inicio, meses)).days + 1


def fin_con_duracion(inicio: date, duracion: tuple[int, int]) -> date:
    meses, dias = duracion
    return sumar_meses(inicio, meses) + timedelta(days=dias - 1)


def es_menor_a_un_anio(inicio: date, fin: date) -> bool:
    return fin < sumar_anios(inicio, 1) - timedelta(days=1)


@dataclass(frozen=True)
class ParamsContrato:
    smlmv: Decimal
    salario_integral_min_smlmv: Decimal
    jornada_max_semanal: Decimal
    periodo_prueba_max_dias: int
    contrato_fijo_max_anios: int | None  # None: inicio anterior a la primera vigencia del tope


@dataclass(frozen=True)
class DatosContrato:
    tipo: TipoContrato
    fecha_inicio: date
    fecha_fin: date | None
    descripcion_obra: str | None
    salario: Decimal
    tipo_salario: TipoSalario
    horas_semanales: Decimal
    periodo_prueba_dias: int


@dataclass(frozen=True)
class ResultadoValidacion:
    salario_minimo_exigido: Decimal | None
    advertencias: list[str] = field(default_factory=list)


def validar_contrato(d: DatosContrato, p: ParamsContrato) -> ResultadoValidacion:
    errores: list[str] = []
    advertencias: list[str] = []

    if d.tipo in _SIN_FECHA_FIN and d.fecha_fin is not None:
        errores.append("El contrato a término indefinido no lleva fecha de terminación")
    if d.tipo in _CON_FECHA_FIN and d.fecha_fin is None:
        errores.append(f"El contrato '{d.tipo}' requiere fecha de terminación")
    if d.fecha_fin is not None and d.fecha_fin < d.fecha_inicio:
        errores.append("La fecha de terminación es anterior a la de inicio")

    if d.tipo == TipoContrato.FIJO and p.contrato_fijo_max_anios is None:
        advertencias.append(
            "Contrato iniciado antes del tope legal de duración vigente: verifique el régimen de transición aplicable"
        )
    elif d.tipo == TipoContrato.FIJO and d.fecha_fin and d.fecha_fin >= d.fecha_inicio:
        tope = sumar_anios(d.fecha_inicio, p.contrato_fijo_max_anios) - timedelta(days=1)
        if d.fecha_fin > tope:
            errores.append(f"El término fijo no puede superar {p.contrato_fijo_max_anios} años")

    if d.tipo == TipoContrato.OBRA_LABOR and len((d.descripcion_obra or "").strip()) < MIN_CARACTERES_OBRA:
        errores.append(
            f"El contrato por obra o labor exige describir la obra en detalle (mínimo {MIN_CARACTERES_OBRA} caracteres)"
        )

    if d.periodo_prueba_dias < 0:
        errores.append("El periodo de prueba no puede ser negativo")
    elif d.periodo_prueba_dias > p.periodo_prueba_max_dias:
        errores.append(f"El periodo de prueba no puede superar {p.periodo_prueba_max_dias} días")
    elif (
        d.tipo == TipoContrato.FIJO
        and d.fecha_fin
        and d.fecha_fin >= d.fecha_inicio
        and es_menor_a_un_anio(d.fecha_inicio, d.fecha_fin)
        and d.periodo_prueba_dias > dias_periodo(d.fecha_inicio, d.fecha_fin) // 5
    ):
        errores.append(
            "En contratos fijos inferiores a un año el periodo de prueba no puede superar 1/5 del término"
        )

    if d.horas_semanales <= 0 or d.horas_semanales > p.jornada_max_semanal:
        errores.append(
            f"Las horas semanales deben estar entre 0 y la jornada máxima legal ({p.jornada_max_semanal} h)"
        )

    minimo: Decimal | None = None
    if d.tipo in (TipoContrato.APRENDIZAJE, TipoContrato.PRACTICA_LABORAL):
        advertencias.append(
            "Apoyo de sostenimiento no validado: regla pendiente de la reglamentación vigente"
        )
    elif d.tipo_salario == TipoSalario.INTEGRAL:
        minimo = p.smlmv * p.salario_integral_min_smlmv
    elif d.horas_semanales > 0:
        minimo = min(p.smlmv, p.smlmv * d.horas_semanales / p.jornada_max_semanal).quantize(Decimal("0.01"))
    if minimo is not None and d.salario < minimo:
        errores.append(f"El salario es inferior al mínimo exigido ({minimo})")

    if errores:
        raise ErrorContrato(errores)
    return ResultadoValidacion(minimo, advertencias)


# ---------- término fijo: preaviso y prórrogas ----------


@dataclass(frozen=True)
class Periodo:
    inicio: date
    fin: date


@dataclass(frozen=True)
class PropuestaProrroga:
    periodo: Periodo
    convertir_en_indefinido: bool = False  # se alcanzaría el tope legal acumulado


def fecha_limite_preaviso(fin_vigente: date, preaviso_dias: int) -> date:
    """Último día para notificar la no prórroga."""
    return fin_vigente - timedelta(days=preaviso_dias)


def preaviso_oportuno(notificado_el: date | None, fin_vigente: date, preaviso_dias: int) -> bool:
    return notificado_el is not None and notificado_el <= fecha_limite_preaviso(fin_vigente, preaviso_dias)


def validar_prorroga(inicial: Periodo, prorrogas: list[Periodo], nueva_fin: date, max_anios: int) -> Periodo:
    """Prórroga pactada. Reglas: continuidad, tope acumulado y, si el inicial es < 1 año,
    hasta 3 prórrogas iguales o inferiores al inicial y luego mínimo 1 año."""
    fin_vigente = prorrogas[-1].fin if prorrogas else inicial.fin
    nueva = Periodo(fin_vigente + timedelta(days=1), nueva_fin)
    errores: list[str] = []
    if nueva.fin < nueva.inicio:
        errores.append("La prórroga debe terminar después del vencimiento actual")
    elif es_menor_a_un_anio(inicial.inicio, inicial.fin):
        fin_maximo = fin_con_duracion(nueva.inicio, duracion_calendario(inicial.inicio, inicial.fin))
        if len(prorrogas) < 3 and nueva.fin > fin_maximo:
            errores.append("Las tres primeras prórrogas no pueden ser superiores al término inicial")
        if len(prorrogas) >= 3 and es_menor_a_un_anio(nueva.inicio, nueva.fin):
            errores.append("A partir de la cuarta prórroga el término no puede ser inferior a un año")
    tope = sumar_anios(inicial.inicio, max_anios) - timedelta(days=1)
    if nueva.fin > tope:
        errores.append(
            f"La duración acumulada superaría {max_anios} años ({tope}): corresponde contrato a término indefinido"
        )
    if errores:
        raise ErrorContrato(errores)
    return nueva


def prorroga_automatica(inicial: Periodo, prorrogas: list[Periodo], max_anios: int) -> PropuestaProrroga:
    """Prórroga por falta de preaviso: periodo igual al anterior (en meses calendario); si el inicial es < 1 año y ya hubo
    3 prórrogas, por un año. Si se supera el tope acumulado, el contrato pasa a indefinido."""
    ultimo = prorrogas[-1] if prorrogas else inicial
    inicio = ultimo.fin + timedelta(days=1)
    if es_menor_a_un_anio(inicial.inicio, inicial.fin) and len(prorrogas) >= 3:
        fin = sumar_anios(inicio, 1) - timedelta(days=1)
    else:
        fin = fin_con_duracion(inicio, duracion_calendario(ultimo.inicio, ultimo.fin))
    tope = sumar_anios(inicial.inicio, max_anios) - timedelta(days=1)
    return PropuestaProrroga(Periodo(inicio, min(fin, tope)), convertir_en_indefinido=fin > tope)


# ---------- cuota de aprendices SENA (Ley 789/2002 art. 33) ----------


def aprendices_requeridos(
    trabajadores: int, por_aprendiz: int, minimo_trabajadores: int, fraccion: int
) -> int:
    """1 por cada `por_aprendiz` trabajadores + 1 por fracción >= `fraccion`; entre el mínimo y
    `por_aprendiz` trabajadores, 1. Por debajo del mínimo no hay obligación."""
    if trabajadores < minimo_trabajadores:
        return 0
    if trabajadores <= por_aprendiz:
        return 1
    cociente, resto = divmod(trabajadores, por_aprendiz)
    return cociente + (1 if resto >= fraccion else 0)
