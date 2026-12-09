"""Tablero unificado de personas: planta, rotación, ausentismo, formación, clima y asistencia.

Sin tablas propias: calcula sobre los datos de cada módulo (a la escala de una empresa mediana basta;
si crece, estas consultas pasan a vistas materializadas recalculadas por el worker). Solo devuelve
agregados; el clima respeta el mínimo de respuestas de la encuesta.
"""

import uuid
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ReglaNegocio
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.encuestas import service as encuestas
from app.modules.encuestas.models import Aplicacion, Encuesta, TipoEncuesta
from app.modules.formacion import service as formacion
from app.modules.organizacion.models import Area
from app.modules.personal.models import Colaborador
from app.modules.tiempos import comun
from app.modules.tiempos.models import (
    CategoriaNovedad,
    EstadoSolicitud,
    Incapacidad,
    JornadaAprobada,
    Marcacion,
    SolicitudNovedad,
    Unidad,
)
from app.reglas_legales import asistencia as reglas_asistencia
from app.reglas_legales import indicadores as ind
from app.reglas_legales.contratos import ClasificacionRetiro

AUSENCIAS = {
    CategoriaNovedad.LICENCIA_NO_REMUNERADA: "Licencia no remunerada",
    CategoriaNovedad.AUSENCIA: "Ausencia injustificada",
    CategoriaNovedad.SUSPENSION: "Suspensión",
}
TIPOS_CONTRATO = {
    "indefinido": "Indefinido", "fijo": "Término fijo", "obra_labor": "Obra o labor",
    "aprendizaje": "Aprendizaje SENA", "practica_laboral": "Práctica", "ocasional": "Ocasional",
}  # fmt: skip
SEXO = {"F": "Mujeres", "M": "Hombres", "I": "Indeterminado"}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


class Planta(BaseModel):
    activos: int
    ingresos: int
    retiros: int
    antiguedad_promedio_anios: Decimal | None
    por_area: dict[str, int]
    por_tipo_contrato: dict[str, int]
    por_sexo: dict[str, int]


class RotacionKpi(BaseModel):
    planta_inicio: int
    planta_fin: int
    retiros: int
    voluntarios: int
    ir: Decimal | None
    ir_voluntaria: Decimal | None


class Ausentismo(BaseModel):
    horas_programadas: Decimal
    horas_ausencia: Decimal
    ia: Decimal | None
    por_causa: dict[str, Decimal]
    eventos: int  # frecuencia
    dias_incapacidad: int  # severidad


class FormacionKpi(BaseModel):
    requisitos: int
    al_dia: int
    por_vencer: int
    vencidos: int
    cumplimiento: Decimal | None


class ClimaKpi(BaseModel):
    encuesta: str | None = None
    hasta: date | None = None
    respuestas: int = 0
    favorable: Decimal | None = None
    enps: Decimal | None = None
    aviso: str | None = None


class AsistenciaKpi(BaseModel):
    jornadas_aprobadas: int
    horas_extra_aprobadas: Decimal
    marcas_manuales: int


class Mes(BaseModel):
    etiqueta: str
    planta: int
    retiros: int
    ir: Decimal | None
    ia: Decimal | None


class Tablero(BaseModel):
    desde: date
    hasta: date
    area: str | None
    planta: Planta
    rotacion: RotacionKpi
    ausentismo: Ausentismo
    formacion: FormacionKpi
    clima: ClimaKpi
    asistencia: AsistenciaKpi
    tendencia: list[Mes]


def _horas_diarias(k: Contrato) -> Decimal:
    return reglas_asistencia.horas_ordinarias_diarias(k.horas_semanales, k.sabado_laboral)


def _fin(k: Contrato, tope: date) -> date:
    fin = comun.fin_contrato(k)
    return min(fin, tope) if fin else tope


class _Datos:
    """Todo lo de la empresa que el tablero necesita, cargado una sola vez."""

    def __init__(self, contratos, colaboradores, incapacidades, novedades, festivos):
        self.contratos: list[Contrato] = contratos
        self.colaboradores: dict[uuid.UUID, Colaborador] = colaboradores
        self.incapacidades: list[Incapacidad] = incapacidades
        self.novedades: list[SolicitudNovedad] = novedades
        self.festivos: set[date] = festivos

    def planta(self, d: date) -> set[uuid.UUID]:
        return {k.colaborador_id for k in self.contratos if comun.cubre(k, d, d)}

    def contrato_en(self, colaborador_id: uuid.UUID, d: date) -> Contrato | None:
        return next(
            (k for k in self.contratos if k.colaborador_id == colaborador_id and comun.cubre(k, d, d)), None
        )

    def retiros(self, desde: date, hasta: date) -> list[Contrato]:
        return [k for k in self.contratos if k.terminacion and desde <= k.terminacion.fecha <= hasta]

    def ausentismo(self, desde: date, hasta: date) -> Ausentismo:
        programadas = Decimal(0)
        for k in self.contratos:
            tramo = ind.interseccion(desde, hasta, k.fecha_inicio, _fin(k, hasta))
            if tramo:
                programadas += ind.dias_laborables(*tramo, self.festivos, k.sabado_laboral) * _horas_diarias(
                    k
                )
        causas: dict[str, Decimal] = defaultdict(Decimal)
        eventos = dias_inc = 0
        for inc in self.incapacidades:
            tramo = ind.interseccion(desde, hasta, inc.fecha_inicio, inc.fecha_fin)
            k = self.contrato_en(inc.colaborador_id, tramo[0]) if tramo else None
            if not tramo or k is None:
                continue
            eventos += 1
            dias_inc += (tramo[1] - tramo[0]).days + 1
            causas["Incapacidad"] += ind.dias_laborables(
                *tramo, self.festivos, k.sabado_laboral
            ) * _horas_diarias(k)
        for n in self.novedades:
            tramo = ind.interseccion(desde, hasta, n.fecha_inicio, n.fecha_fin)
            k = self.contrato_en(n.colaborador_id, tramo[0]) if tramo else None
            if not tramo or k is None:
                continue
            eventos += 1
            causa = AUSENCIAS[n.tipo.categoria]
            if n.tipo.unidad == Unidad.HORAS:
                causas[causa] += n.horas or n.cantidad
            else:
                causas[causa] += ind.dias_laborables(
                    *tramo, self.festivos, k.sabado_laboral
                ) * _horas_diarias(k)
        total = sum(causas.values(), Decimal(0))
        return Ausentismo(
            horas_programadas=programadas.quantize(ind.DOS),
            horas_ausencia=total.quantize(ind.DOS),
            ia=ind.tasa(total, programadas),
            por_causa={c: h.quantize(ind.DOS) for c, h in sorted(causas.items(), key=lambda x: -x[1])},
            eventos=eventos,
            dias_incapacidad=dias_inc,
        )


async def _cargar(
    session: AsyncSession, empresa_id: uuid.UUID, area_id: uuid.UUID | None, desde: date, hasta: date
) -> _Datos:
    consulta = select(Contrato).where(
        Contrato.empresa_id == empresa_id, Contrato.estado != EstadoContrato.ANULADO
    )
    if area_id:
        consulta = consulta.where(Contrato.area_id == area_id)
    contratos = list(await session.scalars(consulta))
    ids = {k.colaborador_id for k in contratos}
    colaboradores = {c.id: c for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(ids)))} if ids else {}  # fmt: skip
    incapacidades = list(
        await session.scalars(
            select(Incapacidad).where(
                Incapacidad.colaborador_id.in_(ids), Incapacidad.anulada.is_(False),
                Incapacidad.fecha_fin >= desde, Incapacidad.fecha_inicio <= hasta,
            )
        )
    ) if ids else []  # fmt: skip
    novedades = [
        n
        for n in await session.scalars(
            select(SolicitudNovedad).where(
                SolicitudNovedad.colaborador_id.in_(ids), SolicitudNovedad.estado == EstadoSolicitud.APROBADA,
                SolicitudNovedad.fecha_fin >= desde, SolicitudNovedad.fecha_inicio <= hasta,
            )
        )
        if n.tipo.categoria in AUSENCIAS
    ] if ids else []  # fmt: skip
    return _Datos(
        contratos, colaboradores, incapacidades, novedades, await comun.festivos(session, desde, hasta)
    )


def _meses(hasta: date, n: int = 12) -> list[tuple[date, date]]:
    salida = []
    anio, mes = hasta.year, hasta.month
    for _ in range(n):
        inicio = date(anio, mes, 1)
        fin = (date(anio + (mes == 12), mes % 12 + 1, 1)) - timedelta(days=1)
        salida.append((inicio, min(fin, hasta)))
        anio, mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
    return list(reversed(salida))


async def _clima(session: AsyncSession, empresa_id: uuid.UUID, area: str | None, hasta: date) -> ClimaKpi:
    aplicacion = await session.scalar(
        select(Aplicacion)
        .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
        .where(
            Encuesta.empresa_id == empresa_id,
            Encuesta.tipo.in_([TipoEncuesta.CLIMA, TipoEncuesta.PULSO]),
            Aplicacion.desde <= hasta,
        )
        .order_by(Aplicacion.hasta.desc())
        .limit(1)
    )
    if aplicacion is None:
        return ClimaKpi(aviso="Aún no se ha aplicado una encuesta de clima o pulso.")
    resultado = await encuestas.resultados(session, aplicacion.id, "area" if area else None)
    grupo = next((g for g in resultado.grupos if g.segmento == (area or "Total")), None)
    base = ClimaKpi(encuesta=aplicacion.encuesta.nombre, hasta=aplicacion.hasta)
    if grupo is None or grupo.suprimido:
        base.aviso = f"Menos de {aplicacion.umbral_minimo_reporte} respuestas publicadas: no se muestra para proteger el anonimato."  # fmt: skip
        return base
    favorables = [p.favorable for p in grupo.preguntas if p.favorable is not None]
    base.respuestas = grupo.n
    base.favorable = (sum(favorables) / len(favorables)).quantize(ind.DOS) if favorables else None
    base.enps = next((p.enps for p in grupo.preguntas if p.enps is not None), None)
    return base


async def tablero(
    session: AsyncSession,
    empresa_id: uuid.UUID,
    desde: date,
    hasta: date,
    area_id: uuid.UUID | None,
    hoy: date,
) -> Tablero:
    if hasta < desde or (hasta - desde).days > 366:
        raise ReglaNegocio("Elija un periodo de máximo un año")
    hasta_datos = min(hasta, hoy)
    meses = _meses(hasta_datos)
    datos = await _cargar(session, empresa_id, area_id, min(desde, meses[0][0]), hasta_datos)
    areas = {a.id: a.nombre for a in await session.scalars(select(Area).where(Area.empresa_id == empresa_id))}
    area = areas.get(area_id) if area_id else None

    # Planta y su composición al cierre del periodo.
    activos = datos.planta(hasta_datos)
    vigentes = [k for k in (datos.contrato_en(c, hasta_datos) for c in activos) if k]
    antiguedades = [
        Decimal((hasta_datos - datos.colaboradores[k.colaborador_id].fecha_ingreso_empresa).days)
        / Decimal("365.25")
        for k in vigentes
        if datos.colaboradores[k.colaborador_id].fecha_ingreso_empresa
    ]
    ingresos = {
        c.id for c in datos.colaboradores.values() if c.fecha_ingreso_empresa and desde <= c.fecha_ingreso_empresa <= hasta_datos
    }  # fmt: skip
    retiros = datos.retiros(desde, hasta_datos)
    planta = Planta(
        activos=len(activos),
        ingresos=len(ingresos),
        retiros=len(retiros),
        antiguedad_promedio_anios=(sum(antiguedades) / len(antiguedades)).quantize(Decimal("0.1")) if antiguedades else None,
        por_area=dict(Counter(areas.get(k.area_id, "Sin área") for k in vigentes).most_common()),
        por_tipo_contrato=dict(Counter(TIPOS_CONTRATO.get(k.tipo.value, k.tipo.value) for k in vigentes).most_common()),
        por_sexo=dict(Counter(SEXO.get(datos.colaboradores[k.colaborador_id].sexo, "Otro") for k in vigentes).most_common()),
    )  # fmt: skip

    inicio_n, fin_n = len(datos.planta(desde)), len(activos)
    voluntarios = sum(1 for k in retiros if k.terminacion.clasificacion == ClasificacionRetiro.VOLUNTARIA)
    promedio = ind.planta_promedio(inicio_n, fin_n)
    rotacion = RotacionKpi(
        planta_inicio=inicio_n, planta_fin=fin_n, retiros=len(retiros), voluntarios=voluntarios,
        ir=ind.tasa(len(retiros), promedio), ir_voluntaria=ind.tasa(voluntarios, promedio),
    )  # fmt: skip

    # Formación: matriz de cumplimiento de quienes están en la planta filtrada.
    items = [
        i for i in await formacion.cumplimiento(session, empresa_id, None, hoy) if i.colaborador_id in activos
    ]
    estados = Counter(i.estado for i in items)
    al_dia = estados["vigente"] + estados["por_vencer"]
    formacion_kpi = FormacionKpi(
        requisitos=len(items), al_dia=al_dia, por_vencer=estados["por_vencer"],
        vencidos=estados["vencido"] + estados["atrasado"], cumplimiento=ind.tasa(al_dia, len(items)),
    )  # fmt: skip

    ids = set(datos.colaboradores)
    aprobadas = list(
        await session.scalars(
            select(JornadaAprobada).where(JornadaAprobada.colaborador_id.in_(ids), JornadaAprobada.fecha.between(desde, hasta_datos))
        )
    ) if ids else []  # fmt: skip
    manuales = await session.scalar(
        select(func.count()).where(
            Marcacion.colaborador_id.in_(ids), Marcacion.metodo == "manual", Marcacion.anulada.is_(False),
            func.date(Marcacion.instante) >= desde, func.date(Marcacion.instante) <= hasta_datos,
        )
    ) if ids else 0  # fmt: skip

    tendencia = []
    for inicio, fin in meses:
        p_inicio, p_fin = len(datos.planta(inicio)), len(datos.planta(fin))
        r = len(datos.retiros(inicio, fin))
        tendencia.append(
            Mes(
                etiqueta=f"{MESES[inicio.month - 1]} {inicio.year % 100:02d}",
                planta=p_fin,
                retiros=r,
                ir=ind.tasa(r, ind.planta_promedio(p_inicio, p_fin)),
                ia=datos.ausentismo(inicio, fin).ia,
            )
        )

    return Tablero(
        desde=desde,
        hasta=hasta_datos,
        area=area,
        planta=planta,
        rotacion=rotacion,
        ausentismo=datos.ausentismo(desde, hasta_datos),
        formacion=formacion_kpi,
        clima=await _clima(session, empresa_id, area, hasta_datos),
        asistencia=AsistenciaKpi(
            jornadas_aprobadas=len(aprobadas),
            horas_extra_aprobadas=sum((j.horas_extra for j in aprobadas), Decimal(0)),
            marcas_manuales=manuales or 0,
        ),
        tendencia=tendencia,
    )
