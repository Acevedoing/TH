"""Recolectores de alertas: cada uno consulta un módulo y devuelve qué avisar y a quién.

Reutilizan las consultas de alertas que ya tienen las pantallas (contratos, SST, desempeño…), de modo
que el worker y la interfaz ven lo mismo. El destinatario se expresa como un permiso con alcance
(p. ej. quien gestiona contratos en la empresa) o como colaboradores concretos (el jefe, el evaluador).
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ReglaNegocio
from app.core.rbac import Alcance, AlcanceOtorgado, Principal
from app.modules.ciclo_vida.models import (
    AreaResponsable,
    EstadoPazSalvo,
    EstadoProceso,
    EstadoTarea,
    PazSalvo,
    Proceso,
    ProcesoTarea,
)
from app.modules.comites import service as comites_service
from app.modules.comites.models import Comite, Compromiso, Reunion, TipoComite
from app.modules.contratos import service as contratos
from app.modules.contratos.models import Contrato
from app.modules.desempeno import service as desempeno
from app.modules.desempeno.models import Ciclo, EstadoCiclo, EstadoEvaluacion, Evaluacion, EvaluacionEvaluador
from app.modules.documentos.models import Archivo
from app.modules.encuestas.models import Aplicacion, Encuesta, EstadoAplicacion, Participacion
from app.modules.notificaciones.models import Severidad
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.sst import service as sst
from app.modules.sst.models import Elemento, EntregaElemento
from app.modules.tiempos.comun import nombres

DIAS_CONTRATOS = 45
DIAS_DOCUMENTOS = 30
DIAS_DOTACION = 20
DIAS_REPOSICION = 7
DIAS_ENCUESTA = 3
DIAS_EVALUACION = 15
DIAS_COMITE = 60
DIAS_COMUNICADO = 3  # días de gracia antes de recordar un comunicado sin confirmar


@dataclass(frozen=True)
class Alerta:
    tipo: str
    clave: str  # identifica la situación: misma clave = misma alerta (no se repite)
    empresa_id: uuid.UUID
    severidad: Severidad
    titulo: str
    mensaje: str
    enlace: str | None
    fecha_ref: date | None
    permiso: tuple[str, Alcance] | None = None  # a todos los usuarios con este permiso
    colaboradores: frozenset[uuid.UUID] = field(default_factory=frozenset)  # a sus usuarios


Recolector = Callable[[AsyncSession, uuid.UUID, date], Awaitable[list[Alerta]]]


def _sistema(*permisos: str) -> Principal:
    """Identidad del worker para reutilizar consultas que filtran por alcance."""
    otorgado = frozenset({AlcanceOtorgado(Alcance.EMPRESA)})
    return Principal(
        usuario_id=uuid.UUID(int=0),
        email="worker@sistema",
        nombre="Worker de alertas",
        colaborador_id=None,
        roles=frozenset(),
        permisos={p: otorgado for p in permisos},
    )


def _f(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _dias(n: int) -> str:
    return "hoy" if n == 0 else f"en {n} días" if n > 0 else f"hace {-n} días"


# ---------- contratos ----------


async def contratos_por_vencer(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    alertas = []
    for a in await contratos.alertas(session, _sistema("contratos:leer"), hoy, DIAS_CONTRATOS):
        empresa = await session.scalar(select(Contrato.empresa_id).where(Contrato.id == a.contrato_id))
        if empresa != empresa_id:
            continue
        comunes = dict(
            empresa_id=empresa_id,
            enlace=f"/contratos/{a.contrato_id}",
            fecha_ref=a.fecha_fin_vigente,
            permiso=("contratos:gestionar", Alcance.EMPRESA),
        )
        alertas.append(
            Alerta(
                tipo="contrato_vence",
                clave=f"contrato_vence:{a.contrato_id}:{a.fecha_fin_vigente}",
                severidad=Severidad.URGENTE if a.dias_para_vencer < 0 else Severidad.AVISO,
                titulo=f"Contrato {a.numero} vence {_dias(a.dias_para_vencer)}",
                mensaje=f"{a.colaborador_nombre}: {a.accion_sugerida}.",
                **comunes,
            )
        )
        # Segundo aviso, urgente, cuando quedan 7 días o menos para notificar el preaviso.
        if not a.preaviso_oportuno and 0 <= (a.fecha_limite_preaviso - hoy).days <= 7:
            alertas.append(
                Alerta(
                    tipo="contrato_preaviso",
                    clave=f"contrato_preaviso:{a.contrato_id}:{a.fecha_fin_vigente}",
                    severidad=Severidad.URGENTE,
                    titulo=f"Preaviso del contrato {a.numero}: plazo {_dias((a.fecha_limite_preaviso - hoy).days)}",
                    mensaje=f"{a.colaborador_nombre}: si no se notifica el preaviso a más tardar el "
                    f"{_f(a.fecha_limite_preaviso)}, el contrato se prorroga automáticamente (CST art. 46).",
                    **comunes,
                )
            )
    return alertas


# ---------- desempeño ----------


async def periodos_prueba(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    alertas = []
    for p in await desempeno.alertas_periodo_prueba(session, empresa_id, hoy):
        jefe = await session.scalar(select(Contrato.jefe_inmediato_id).where(Contrato.id == p.contrato_id))
        texto = "sin evaluación" if p.evaluacion_id is None else "con la evaluación sin consolidar"
        alertas.append(
            Alerta(
                tipo="periodo_prueba",
                clave=f"periodo_prueba:{p.contrato_id}",
                empresa_id=empresa_id,
                severidad=Severidad.URGENTE if p.dias_restantes <= 5 else Severidad.AVISO,
                titulo=f"Periodo de prueba de {p.colaborador_nombre} termina {_dias(p.dias_restantes)}",
                mensaje=f"Termina el {_f(p.fin)} {texto}. Después de esa fecha ya no aplica la terminación por "
                "periodo de prueba (CST art. 78).",
                enlace=f"/desempeno/evaluaciones/{p.evaluacion_id}" if p.evaluacion_id else "/desempeno",
                fecha_ref=p.fin,
                permiso=("desempeno:gestionar", Alcance.EMPRESA),
                colaboradores=frozenset({jefe}) if jefe else frozenset(),
            )
        )
    return alertas


async def evaluaciones_pendientes(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    filas = (
        await session.execute(
            select(EvaluacionEvaluador, Evaluacion.evaluado_id, Ciclo)
            .join(Evaluacion, Evaluacion.id == EvaluacionEvaluador.evaluacion_id)
            .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
            .where(
                Ciclo.empresa_id == empresa_id,
                Ciclo.estado == EstadoCiclo.ABIERTO,
                Ciclo.hasta <= hoy + timedelta(days=DIAS_EVALUACION),
                Evaluacion.estado == EstadoEvaluacion.EN_CURSO,
                EvaluacionEvaluador.completada.is_(False),
            )
        )
    ).all()
    evaluados = await nombres(session, {e for _, e, _ in filas})
    return [
        Alerta(
            tipo="evaluacion_pendiente",
            clave=f"evaluacion_pendiente:{fila.id}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO,
            titulo="Tiene una evaluación de desempeño por diligenciar",
            mensaje=(
                "Su autoevaluación"
                if fila.evaluador_id == evaluado
                else f"La evaluación de {evaluados.get(evaluado, '')}"
            )
            + f" del ciclo «{ciclo.nombre}» cierra el {_f(ciclo.hasta)}.",
            enlace="/mis-evaluaciones",
            fecha_ref=ciclo.hasta,
            colaboradores=frozenset({fila.evaluador_id}),
        )
        for fila, evaluado, ciclo in filas
    ]


# ---------- SST ----------


async def sst_examenes(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    a = await sst.alertas(session, empresa_id, hoy, 30)
    destino = ("examenes_medicos:gestionar", Alcance.EMPRESA)
    alertas = [
        Alerta(
            tipo="examen_vencido",
            clave=f"examen_vencido:{o.id}",
            empresa_id=empresa_id,
            severidad=Severidad.URGENTE,
            titulo=f"Examen de {o.momento.value.replace('_', ' ')} vencido: {o.colaborador_nombre}",
            mensaje=f"La orden del {_f(o.fecha_orden)} tenía límite el {_f(o.fecha_limite)} y no tiene resultado. "
            "Registre el resultado o anule la orden indicando el motivo.",
            enlace="/sst",
            fecha_ref=o.fecha_limite,
            permiso=destino,
        )
        for o in a.ordenes_vencidas
    ]
    alertas += [
        Alerta(
            tipo="examen_periodico",
            clave=f"examen_periodico:{p.colaborador_id}:{p.proximo_examen}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO if p.dias >= 0 else Severidad.URGENTE,
            titulo=f"Examen periódico de {p.colaborador_nombre} {_dias(p.dias)}",
            mensaje=f"El último concepto de aptitud indica el próximo examen para el {_f(p.proximo_examen)}. Emita la orden.",
            enlace="/sst",
            fecha_ref=p.proximo_examen,
            permiso=destino,
        )
        for p in a.periodicos_proximos
    ]
    return alertas


async def sst_dotacion(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    alertas = []
    for anio in (hoy.year, hoy.year + 1):
        try:
            fechas = await sst._fechas(session, anio)
        except ReglaNegocio:
            continue
        for numero, limite in enumerate(fechas, start=1):
            if not 0 <= (limite - hoy).days <= DIAS_DOTACION:
                continue
            try:
                periodo = await sst.periodo_dotacion(session, empresa_id, anio, numero)
            except ReglaNegocio as exc:  # p. ej. falta el SMLMV del año: se avisa para que lo registren
                alertas.append(
                    Alerta(
                        tipo="dotacion_sin_datos",
                        clave=f"dotacion_sin_datos:{anio}:{numero}",
                        empresa_id=empresa_id,
                        severidad=Severidad.URGENTE,
                        titulo=f"No se puede calcular la entrega {numero} de dotación de {anio}",
                        mensaje=f"{exc.mensaje}. La entrega vence el {_f(limite)}.",
                        enlace="/parametros",
                        fecha_ref=limite,
                        permiso=("sst:gestionar", Alcance.EMPRESA),
                    )
                )
                continue
            faltan = periodo.elegibles - periodo.entregados
            if faltan > 0:
                alertas.append(
                    Alerta(
                        tipo="dotacion_pendiente",
                        clave=f"dotacion_pendiente:{anio}:{numero}",
                        empresa_id=empresa_id,
                        severidad=Severidad.URGENTE if (limite - hoy).days <= 5 else Severidad.AVISO,
                        titulo=f"Entrega {numero} de dotación: faltan {faltan} personas",
                        mensaje=f"La entrega vence el {_f(limite)} (CST art. 230). {periodo.entregados} de "
                        f"{periodo.elegibles} con derecho ya la recibieron.",
                        enlace="/sst",
                        fecha_ref=limite,
                        permiso=("sst:gestionar", Alcance.EMPRESA),
                    )
                )
    return alertas


async def sst_reposicion(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    # Última entrega de cada elemento a cada colaborador; si su reposición está cerca, se avisa.
    ultima = (
        select(
            EntregaElemento.colaborador_id,
            EntregaElemento.elemento_id,
            func.max(EntregaElemento.fecha).label("fecha"),
        )
        .group_by(EntregaElemento.colaborador_id, EntregaElemento.elemento_id)
        .subquery()
    )
    filas = (
        await session.execute(
            select(EntregaElemento, Elemento.nombre)
            .join(
                ultima,
                (ultima.c.colaborador_id == EntregaElemento.colaborador_id)
                & (ultima.c.elemento_id == EntregaElemento.elemento_id)
                & (ultima.c.fecha == EntregaElemento.fecha),
            )
            .join(Elemento, Elemento.id == EntregaElemento.elemento_id)
            .join(Colaborador, Colaborador.id == EntregaElemento.colaborador_id)
            .where(
                Elemento.empresa_id == empresa_id,
                Colaborador.estado == EstadoColaborador.ACTIVO,
                EntregaElemento.proxima_reposicion.is_not(None),
                EntregaElemento.proxima_reposicion <= hoy + timedelta(days=DIAS_REPOSICION),
            )
        )
    ).all()
    personas = await nombres(session, {e.colaborador_id for e, _ in filas})
    return [
        Alerta(
            tipo="reposicion_epp",
            clave=f"reposicion_epp:{e.colaborador_id}:{e.elemento_id}:{e.proxima_reposicion}",
            empresa_id=empresa_id,
            severidad=Severidad.URGENTE if e.proxima_reposicion < hoy else Severidad.AVISO,
            titulo=f"Reponer {elemento} a {personas.get(e.colaborador_id, '')}",
            mensaje=f"Su vida útil termina {_dias((e.proxima_reposicion - hoy).days)} ({_f(e.proxima_reposicion)}).",
            enlace="/sst",
            fecha_ref=e.proxima_reposicion,
            permiso=("sst:gestionar", Alcance.EMPRESA),
        )
        for e, elemento in filas
    ]


# ---------- ciclo de vida ----------


async def tareas_vencidas(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    filas = (
        await session.execute(
            select(Proceso, func.count(ProcesoTarea.id), func.min(ProcesoTarea.vence_el))
            .join(ProcesoTarea, ProcesoTarea.proceso_id == Proceso.id)
            .where(
                Proceso.empresa_id == empresa_id,
                Proceso.estado == EstadoProceso.ABIERTO,
                ProcesoTarea.estado == EstadoTarea.PENDIENTE,
                ProcesoTarea.vence_el < hoy,
            )
            .group_by(Proceso.id)
        )
    ).all()
    personas = await nombres(session, {p.colaborador_id for p, *_ in filas})
    alertas = [
        Alerta(
            tipo="tareas_vencidas",
            # Una alerta por proceso y día de la tarea más atrasada: si se resuelve, no se repite.
            clave=f"tareas_vencidas:{p.id}:{mas_antigua}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO,
            titulo=f"{'Ingreso' if p.tipo.value == 'onboarding' else 'Retiro'} de {personas.get(p.colaborador_id, '')}: "
            f"{n} tareas vencidas",
            mensaje=f"La más atrasada venció el {_f(mas_antigua)}.",
            enlace=f"/ciclo-vida/{p.id}",
            fecha_ref=mas_antigua,
            permiso=("ciclo_vida:gestionar", Alcance.EMPRESA),
        )
        for p, n, mas_antigua in filas
    ]
    # Paz y salvo del jefe inmediato pendiente: le llega directamente al jefe.
    pendientes = (
        await session.execute(
            select(PazSalvo, Proceso, Contrato.jefe_inmediato_id)
            .join(Proceso, Proceso.id == PazSalvo.proceso_id)
            .join(Contrato, Contrato.id == Proceso.contrato_id)
            .where(
                Proceso.empresa_id == empresa_id,
                Proceso.estado == EstadoProceso.ABIERTO,
                PazSalvo.area == AreaResponsable.JEFE,
                PazSalvo.estado != EstadoPazSalvo.APROBADO,
                Contrato.jefe_inmediato_id.is_not(None),
            )
        )
    ).all()
    personas |= await nombres(session, {p.colaborador_id for _, p, _ in pendientes})
    alertas += [
        Alerta(
            tipo="paz_salvo_jefe",
            clave=f"paz_salvo_jefe:{z.id}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO,
            titulo=f"Firme el paz y salvo de {personas.get(p.colaborador_id, '')}",
            mensaje=f"Se retiró el {_f(p.fecha_evento)}; como jefe inmediato debe firmar su paz y salvo.",
            enlace="/paz-salvo",
            fecha_ref=p.fecha_evento,
            colaboradores=frozenset({jefe}),
        )
        for z, p, jefe in pendientes
    ]
    return alertas


# ---------- documentos y encuestas ----------


async def documentos_por_vencer(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    archivos = list(
        await session.scalars(
            select(Archivo).where(
                Archivo.empresa_id == empresa_id,
                Archivo.vence_el.is_not(None),
                Archivo.deleted_at.is_(None),
                Archivo.vence_el <= hoy + timedelta(days=DIAS_DOCUMENTOS),
            )
        )
    )
    personas = await nombres(session, {a.colaborador_id for a in archivos if a.colaborador_id})
    return [
        Alerta(
            tipo="documento_vence",
            clave=f"documento_vence:{a.id}:{a.vence_el}",
            empresa_id=empresa_id,
            severidad=Severidad.URGENTE if a.vence_el < hoy else Severidad.AVISO,
            titulo=f"Documento {'vencido' if a.vence_el < hoy else 'por vencer'}: {a.nombre_original}",
            mensaje=(f"{personas[a.colaborador_id]}: " if a.colaborador_id in personas else "")
            + f"vence {_dias((a.vence_el - hoy).days)} ({_f(a.vence_el)}).",
            enlace=f"/colaboradores/{a.colaborador_id}" if a.colaborador_id else "/documentos",
            fecha_ref=a.vence_el,
            permiso=("colaboradores:gestionar", Alcance.EMPRESA),
        )
        for a in archivos
    ]


async def encuestas_por_cerrar(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    filas = (
        await session.execute(
            select(Participacion.colaborador_id, Aplicacion, Encuesta.nombre)
            .join(Aplicacion, Aplicacion.id == Participacion.aplicacion_id)
            .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
            .where(
                Encuesta.empresa_id == empresa_id,
                Aplicacion.estado == EstadoAplicacion.ABIERTA,
                Aplicacion.desde <= hoy,
                Aplicacion.hasta >= hoy,
                Aplicacion.hasta <= hoy + timedelta(days=DIAS_ENCUESTA),
                Participacion.completada.is_(False),
            )
        )
    ).all()
    # La notificación no revela nada del contenido: solo que la encuesta sigue pendiente.
    return [
        Alerta(
            tipo="encuesta_pendiente",
            clave=f"encuesta_pendiente:{a.id}:{colaborador}",
            empresa_id=empresa_id,
            severidad=Severidad.INFO,
            titulo=f"La encuesta «{nombre}» cierra {_dias((a.hasta - hoy).days)}",
            mensaje="Su opinión ayuda a mejorar el lugar de trabajo." + (" Es anónima." if a.anonima else ""),
            enlace="/mis-encuestas",
            fecha_ref=a.hasta,
            colaboradores=frozenset({colaborador}),
        )
        for colaborador, a, nombre in filas
    ]


# ---------- comités ----------


async def comites(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    alertas = []
    destino = ("comites:gestionar", Alcance.EMPRESA)
    for c in await comites_service.listar(session, empresa_id, hoy):
        if not c.vigente:
            continue
        dias = (c.periodo_hasta - hoy).days
        if dias <= DIAS_COMITE:
            alertas.append(
                Alerta(
                    tipo="comite_vence",
                    clave=f"comite_vence:{c.id}:{c.periodo_hasta}",
                    empresa_id=empresa_id,
                    severidad=Severidad.URGENTE if dias <= 15 else Severidad.AVISO,
                    titulo=f"El periodo del {c.nombre} termina {_dias(dias)}",
                    mensaje=f"Vence el {_f(c.periodo_hasta)}: convoque la elección y la designación del nuevo periodo.",
                    enlace="/comites",
                    fecha_ref=c.periodo_hasta,
                    permiso=destino,
                )
            )
        if c.reunion_atrasada:
            ultima = c.ultima_reunion or c.periodo_desde
            alertas.append(
                Alerta(
                    tipo="comite_reunion",
                    clave=f"comite_reunion:{c.id}:{ultima}",
                    empresa_id=empresa_id,
                    severidad=Severidad.AVISO,
                    titulo=f"El {c.nombre} no se reúne desde el {_f(ultima)}",
                    mensaje=f"Debe reunirse al menos cada {c.reunion_cada_dias} días.",
                    enlace="/comites",
                    fecha_ref=ultima,
                    permiso=destino,
                )
            )
        if c.conformacion and not c.conformacion.completo:
            alertas.append(
                Alerta(
                    tipo="comite_conformacion",
                    clave=f"comite_conformacion:{c.id}:{hoy.isocalendar()[1]}",  # a lo sumo una por semana
                    empresa_id=empresa_id,
                    severidad=Severidad.AVISO,
                    titulo=f"El {c.nombre} está incompleto",
                    mensaje="; ".join(c.conformacion.faltantes) + ".",
                    enlace="/comites",
                    fecha_ref=hoy,
                    permiso=destino,
                )
            )
    return alertas


async def compromisos_vencidos(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    filas = (
        await session.execute(
            select(Compromiso, Comite)
            .join(Reunion, Reunion.id == Compromiso.reunion_id)
            .join(Comite, Comite.id == Reunion.comite_id)
            .where(
                Comite.empresa_id == empresa_id,
                Compromiso.cumplido_el.is_(None),
                Compromiso.fecha_compromiso < hoy,
                Compromiso.responsable_id.is_not(None),
            )
        )
    ).all()
    alertas = []
    for c, comite in filas:
        confidencial = comite.tipo == TipoComite.CONVIVENCIA
        alertas.append(
            Alerta(
                tipo="compromiso_vencido",
                clave=f"compromiso_vencido:{c.id}",
                empresa_id=empresa_id,
                severidad=Severidad.AVISO,
                titulo=f"Compromiso vencido del {comite.nombre}",
                # Lo acordado en el Comité de Convivencia es confidencial: el aviso no lo repite.
                mensaje=("Revise el acta con el comité." if confidencial else c.descripcion)
                + f" Vencía el {_f(c.fecha_compromiso)}.",
                enlace=None if confidencial else "/comites",
                fecha_ref=c.fecha_compromiso,
                colaboradores=frozenset({c.responsable_id}),
            )
        )
    return alertas


# ---------- etapas 2C y 2D: desempeño continuo, planes, asistencia, selección y comunicados ----------


async def acuerdos_1a1_vencidos(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    from app.modules.desempeno.models import AcuerdoUnoAUno, ReunionUnoAUno

    filas = (
        await session.execute(
            select(AcuerdoUnoAUno, ReunionUnoAUno)
            .join(ReunionUnoAUno, ReunionUnoAUno.id == AcuerdoUnoAUno.reunion_id)
            .join(Colaborador, Colaborador.id == ReunionUnoAUno.jefe_id)
            .where(
                Colaborador.empresa_id == empresa_id,
                AcuerdoUnoAUno.cumplido_el.is_(None),
                AcuerdoUnoAUno.fecha_limite < hoy,
            )
        )
    ).all()
    return [
        Alerta(
            tipo="acuerdo_1a1_vencido",
            clave=f"acuerdo_1a1_vencido:{a.id}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO,
            titulo="Acuerdo de 1:1 vencido",
            mensaje=f"{a.descripcion} Vencía el {_f(a.fecha_limite)}.",
            enlace="/uno-a-uno",
            fecha_ref=a.fecha_limite,
            colaboradores=frozenset({a.responsable_id}),
        )
        for a, _ in filas
    ]


async def acciones_plan_vencidas(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    from app.modules.encuestas.models import AccionPlan, EstadoPlan, PlanAccion

    filas = (
        await session.execute(
            select(AccionPlan, PlanAccion)
            .join(PlanAccion, PlanAccion.id == AccionPlan.plan_id)
            .join(Aplicacion, Aplicacion.id == PlanAccion.aplicacion_id)
            .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
            .where(
                Encuesta.empresa_id == empresa_id,
                PlanAccion.estado == EstadoPlan.ABIERTO,
                AccionPlan.completada_el.is_(None),
                AccionPlan.fecha_limite < hoy,
            )
        )
    ).all()
    return [
        Alerta(
            tipo="accion_plan_vencida",
            clave=f"accion_plan_vencida:{a.id}",
            empresa_id=empresa_id,
            severidad=Severidad.AVISO,
            titulo=f"Acción vencida del plan de {plan.dimension}",
            mensaje=f"{a.descripcion} Vencía el {_f(a.fecha_limite)}.",
            enlace="/planes-accion",
            fecha_ref=a.fecha_limite,
            # El responsable de la acción y quien lidera el plan.
            colaboradores=frozenset({a.responsable_id, plan.responsable_id}),
        )
        for a, plan in filas
    ]


async def jornadas_por_aprobar(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    from app.modules.contratos.models import EstadoContrato
    from app.modules.tiempos import asistencia

    ids = set(
        await session.scalars(
            select(Colaborador.id).where(
                Colaborador.empresa_id == empresa_id, Colaborador.deleted_at.is_(None)
            )
        )
    )
    jornadas = [
        j
        for j in await asistencia._jornadas(session, ids, hoy - timedelta(days=7), hoy - timedelta(days=1))
        if j.extra >= asistencia.AVISO_EXTRA_MIN and not j.aprobada and not j.incompleta
    ]
    if not jornadas:
        return []
    jefes = dict(
        (
            await session.execute(
                select(Contrato.colaborador_id, Contrato.jefe_inmediato_id).where(
                    Contrato.colaborador_id.in_({j.colaborador_id for j in jornadas}),
                    Contrato.estado == EstadoContrato.VIGENTE,
                )
            )
        ).all()
    )
    alertas = []
    for j in jornadas:
        jefe = jefes.get(j.colaborador_id)
        alertas.append(
            Alerta(
                tipo="jornada_por_aprobar",
                clave=f"jornada_por_aprobar:{j.colaborador_id}:{j.fecha.isoformat()}",
                empresa_id=empresa_id,
                severidad=Severidad.AVISO,
                titulo=f"Jornada de {j.colaborador_nombre} por aprobar",
                mensaje=f"El {_f(j.fecha)} trabajó {j.horas.normalize():f} h, {j.extra.normalize():f} h por encima "
                "de la jornada pactada. Apruébela para que llegue a la prenómina.",
                enlace="/jornadas",
                fecha_ref=j.fecha,
                # Al jefe inmediato; si no tiene, a quien registra horas en la empresa.
                colaboradores=frozenset({jefe}) if jefe else frozenset(),
                permiso=None if jefe else ("horas:registrar", Alcance.EMPRESA),
            )
        )
    return alertas


async def postulaciones_nuevas(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    from app.modules.seleccion.models import EstadoPostulacion, Postulacion, Vacante

    filas = (
        await session.execute(
            select(Vacante, func.count(), func.max(Postulacion.fecha))
            .join(Postulacion, Postulacion.vacante_id == Vacante.id)
            .where(
                Vacante.empresa_id == empresa_id,
                Vacante.deleted_at.is_(None),
                Postulacion.estado == EstadoPostulacion.RECIBIDA,
            )
            .group_by(Vacante.id)
        )
    ).all()
    return [
        Alerta(
            tipo="postulaciones_nuevas",
            # Una alerta por día con postulaciones nuevas: se repite solo si llegan más.
            clave=f"postulaciones_nuevas:{v.id}:{ultima.isoformat()}",
            empresa_id=empresa_id,
            severidad=Severidad.INFO,
            titulo=f"{n} {'postulación' if n == 1 else 'postulaciones'} sin revisar: {v.titulo}",
            mensaje="Revise las hojas de vida y preseleccione a los candidatos.",
            enlace=f"/seleccion/vacantes/{v.id}",
            fecha_ref=ultima,
            permiso=("seleccion:gestionar", Alcance.EMPRESA),
        )
        for v, n, ultima in filas
    ]


async def comunicados_sin_confirmar(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[Alerta]:
    from app.modules.cultura import service as cultura
    from app.modules.cultura.models import Comunicado, LecturaComunicado

    alertas = []
    for c in await session.scalars(
        select(Comunicado).where(
            Comunicado.empresa_id == empresa_id,
            Comunicado.requiere_confirmacion.is_(True),
            cultura._vigente(hoy),
            Comunicado.publicado_el <= hoy - timedelta(days=DIAS_COMUNICADO),
        )
    ):
        confirmados = set(
            await session.scalars(
                select(LecturaComunicado.colaborador_id).where(
                    LecturaComunicado.comunicado_id == c.id, LecturaComunicado.confirmado_at.is_not(None)
                )
            )
        )
        faltan = frozenset(set(await session.scalars(cultura._audiencia(c))) - confirmados)
        if faltan:
            alertas.append(
                Alerta(
                    tipo="comunicado_sin_confirmar",
                    clave=f"comunicado_sin_confirmar:{c.id}",
                    empresa_id=empresa_id,
                    severidad=Severidad.URGENTE if c.categoria == "urgente" else Severidad.AVISO,
                    titulo=f"Confirme la lectura: {c.titulo}",
                    mensaje=f"Publicado el {_f(c.publicado_el)}. Léalo y confirme «Leí y entendí».",
                    enlace="/comunicados",
                    fecha_ref=c.vence_el,
                    colaboradores=faltan,
                )
            )
    return alertas


RECOLECTORES: dict[str, Recolector] = {
    "contratos": contratos_por_vencer,
    "periodo_prueba": periodos_prueba,
    "evaluaciones": evaluaciones_pendientes,
    "examenes": sst_examenes,
    "dotacion": sst_dotacion,
    "reposicion_epp": sst_reposicion,
    "ciclo_vida": tareas_vencidas,
    "documentos": documentos_por_vencer,
    "encuestas": encuestas_por_cerrar,
    "comites": comites,
    "compromisos": compromisos_vencidos,
    "acuerdos_1a1": acuerdos_1a1_vencidos,
    "planes_accion": acciones_plan_vencidas,
    "jornadas": jornadas_por_aprobar,
    "seleccion": postulaciones_nuevas,
    "comunicados": comunicados_sin_confirmar,
}
