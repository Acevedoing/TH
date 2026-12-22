"""Bandeja única de pendientes y estado de la configuración inicial.

No tiene tablas propias: reúne lo que cada módulo ya expone para el usuario, respetando sus permisos y
alcances (cada fuente se consulta solo si el usuario tiene el permiso correspondiente).
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import Alcance, Principal
from app.modules.ciclo_vida import service as ciclo_vida
from app.modules.ciclo_vida.models import EstadoProceso
from app.modules.comites import service as comites
from app.modules.comites.models import Comite, TipoComite
from app.modules.cultura import service as cultura
from app.modules.desempeno import continuo
from app.modules.desempeno import service as desempeno
from app.modules.documentos import service as documentos
from app.modules.documentos.models import EstadoFirma
from app.modules.encuestas import planes
from app.modules.encuestas import service as encuestas
from app.modules.inicio import schemas as s
from app.modules.organizacion.models import Area, Cargo, Sede
from app.modules.parametros.models import Smlmv
from app.modules.personal.models import Colaborador, EntidadSS, PoliticaDatosVersion
from app.modules.seguridad.models import Usuario
from app.modules.seleccion import service as seleccion
from app.modules.tiempos import asistencia
from app.modules.tiempos import service as tiempos

AREAS = {"TH": "Talento Humano", "JEFE": "Jefe inmediato", "TI": "Tecnología", "HSEQ": "HSEQ / SST",
         "ALMACEN": "Almacén", "CONTABILIDAD": "Contabilidad"}  # fmt: skip


def _horas(h: Decimal) -> str:
    """Horas con coma decimal, como el resto de la aplicación."""
    return f"{h.normalize():f}".replace(".", ",")


def _f(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _rango(desde: date, hasta: date) -> str:
    return _f(desde) if desde == hasta else f"{_f(desde)} – {_f(hasta)}"


ETIQUETAS_RELACION = {
    "auto": "Autoevaluación",
    "jefe": "Como jefe",
    "par": "Como par",
    "colaborador": "Como colaborador",
}


async def pendientes(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None, hoy: date
) -> list[s.Pendiente]:
    items: list[s.Pendiente] = []

    if principal.tiene("novedades:aprobar"):
        for n in await tiempos.listar(
            session, principal, colaborador_id=None, estado=None, por_aprobar=True, desde=None, hasta=None
        ):
            items.append(
                s.Pendiente(
                    tipo="aprobar_novedad",
                    grupo="Aprobaciones",
                    id=n.id,
                    titulo=f"{n.colaborador_nombre}: {n.tipo.nombre}",
                    detalle=f"{_rango(n.fecha_inicio, n.fecha_fin)} · {n.cantidad.normalize():f} {n.tipo.unidad.value.replace('_', ' ')}",
                    fecha=n.fecha_inicio,
                    urgente=n.fecha_inicio <= hoy,
                    enlace="/novedades",
                    acciones=["aprobar", "rechazar"],
                )
            )

    if principal.tiene("horas:registrar", Alcance.EQUIPO):
        for j in await asistencia.por_aprobar(session, principal, hoy):
            items.append(
                s.Pendiente(
                    tipo="jornada",
                    grupo="Aprobaciones",
                    id=uuid.uuid5(uuid.NAMESPACE_OID, f"{j.colaborador_id}:{j.fecha}"),
                    titulo=f"{j.colaborador_nombre}: {_horas(j.extra)} h por encima de la jornada",
                    detalle=f"{_f(j.fecha)} · {_horas(j.horas)} h trabajadas",
                    fecha=j.fecha,
                    enlace="/jornadas",
                )
            )

    for v, n, tipo in await seleccion.pendientes(session, principal, empresa_id):
        nuevas = tipo == "nuevas"
        items.append(
            s.Pendiente(
                tipo="seleccion",
                grupo="Gestión" if nuevas else "Para mí",
                id=uuid.uuid5(uuid.NAMESPACE_OID, f"{v.id}:{tipo}"),
                titulo=f"{v.titulo}: {n} {'postulaciones nuevas' if nuevas else 'candidatos para entrevistar'}"
                if n != 1
                else f"{v.titulo}: 1 {'postulación nueva' if nuevas else 'candidato para entrevistar'}",
                detalle="Revise y preseleccione" if nuevas else "Registre la entrevista y su calificación",
                enlace=f"/seleccion/vacantes/{v.id}",
            )
        )

    if principal.tiene("paz_salvo:aprobar", Alcance.EQUIPO):
        for p in await ciclo_vida.paz_salvos_pendientes(session, principal):
            items.append(
                s.Pendiente(
                    tipo="paz_salvo",
                    grupo="Aprobaciones",
                    id=p.id,
                    titulo=f"Paz y salvo de {p.colaborador_nombre}",
                    detalle=f"Área: {AREAS.get(p.area.value, p.area.value)}",
                    enlace="/paz-salvo",
                )
            )

    for f in await documentos.mis_firmas(session, principal):
        if f.estado == EstadoFirma.PENDIENTE:
            items.append(
                s.Pendiente(
                    tipo="firma",
                    grupo="Para mí",
                    id=f.id,
                    titulo=f"Firmar: {f.archivo_nombre or f.tipo_documento or 'documento'}",
                    detalle=f.mensaje,
                    fecha=f.vence_el,
                    urgente=bool(f.vence_el and f.vence_el <= hoy),
                    enlace="/firmas",
                )
            )

    if principal.tiene("encuestas:responder"):
        for e in await encuestas.mis_encuestas(session, principal, hoy):
            items.append(
                s.Pendiente(
                    tipo="encuesta",
                    grupo="Para mí",
                    id=e.aplicacion_id,
                    titulo=f"Responder: {e.nombre}",
                    detalle="Anónima" if e.anonima else None,
                    fecha=e.hasta,
                    urgente=(e.hasta - hoy).days <= 2,
                    enlace="/mis-encuestas",
                )
            )

    if principal.tiene("desempeno:evaluar"):
        for m in await desempeno.mis_evaluaciones(session, principal):
            if not m.completada:
                items.append(
                    s.Pendiente(
                        tipo="evaluacion",
                        grupo="Para mí",
                        id=m.fila_id,
                        titulo="Mi autoevaluación"
                        if m.relacion.value == "auto"
                        else f"Evaluar a {m.evaluado_nombre}",
                        detalle=f"{ETIQUETAS_RELACION.get(m.relacion.value, '')} · {m.ciclo_nombre}",
                        fecha=m.hasta,
                        urgente=(m.hasta - hoy).days <= 7,
                        enlace="/mis-evaluaciones",
                    )
                )
        for e in await desempeno.a_cargo(session, principal):
            if (
                e.estado.value == "en_curso"
                and e.evaluadores_total
                and e.evaluadores_completos == e.evaluadores_total
            ):
                items.append(
                    s.Pendiente(
                        tipo="consolidar",
                        grupo="Aprobaciones",
                        id=e.id,
                        titulo=f"Consolidar la evaluación de {e.evaluado_nombre}",
                        detalle=e.ciclo_nombre,
                        enlace=f"/desempeno/evaluaciones/{e.id}",
                    )
                )

    if principal.tiene("comites:votar"):
        for v in await comites.mis_elecciones(session, principal, hoy):
            if not v.ya_voto:
                items.append(
                    s.Pendiente(
                        tipo="votacion",
                        grupo="Para mí",
                        id=v.eleccion_id,
                        titulo=f"Votar: {v.comite_nombre}",
                        fecha=v.votacion_hasta,
                        urgente=(v.votacion_hasta - hoy).days <= 1,
                        enlace="/votaciones",
                    )
                )

    if principal.tiene("cultura:participar"):
        for c in await cultura.mis_comunicados(session, principal, hoy):
            if c.requiere_confirmacion and c.confirmado_at is None:
                items.append(
                    s.Pendiente(
                        tipo="comunicado",
                        grupo="Para mí",
                        id=c.id,
                        titulo=f"Confirmar lectura: {c.titulo}",
                        detalle=f"Publicado el {_f(c.publicado_el)}",
                        fecha=c.vence_el,
                        urgente=c.categoria == "urgente",
                        enlace="/comunicados",
                    )
                )

    if principal.colaborador_id and principal.tiene("desempeno:evaluar"):
        for x in await continuo.solicitudes(session, principal, para_mi=True):
            items.append(
                s.Pendiente(
                    tipo="solicitud_feedback",
                    grupo="Para mí",
                    id=x.id,
                    titulo=f"{x.solicitante_nombre} le pide retroalimentación",
                    detalle=x.pregunta[:120],
                    fecha=x.fecha,
                    enlace="/retroalimentacion",
                )
            )
        for a in await continuo.acuerdos_vencidos(session, principal.colaborador_id, hoy):
            items.append(
                s.Pendiente(
                    tipo="acuerdo_1a1",
                    grupo="Para mí",
                    id=a.id,
                    titulo=f"Acuerdo de 1:1 vencido: {a.descripcion[:80]}",
                    fecha=a.fecha_limite,
                    urgente=True,
                    enlace="/uno-a-uno",
                )
            )

    if principal.colaborador_id:
        for a in await planes.acciones_vencidas(session, principal.colaborador_id, hoy):
            items.append(
                s.Pendiente(
                    tipo="accion_plan",
                    grupo="Para mí",
                    id=a.id,
                    titulo=f"Acción de plan vencida: {a.descripcion[:80]}",
                    fecha=a.fecha_limite,
                    urgente=True,
                    enlace="/planes-accion",
                )
            )

    if empresa_id and principal.tiene("ciclo_vida:gestionar", Alcance.EMPRESA):
        for p in await ciclo_vida.listar_procesos(session, empresa_id, hoy, estado=EstadoProceso.ABIERTO):
            if p.tareas_vencidas:
                items.append(
                    s.Pendiente(
                        tipo="proceso",
                        grupo="Gestión",
                        id=p.id,
                        titulo=f"{'Ingreso' if p.tipo.value == 'onboarding' else 'Retiro'} de {p.colaborador_nombre}",
                        detalle=f"{p.tareas_vencidas} tareas vencidas",
                        urgente=True,
                        enlace=f"/ciclo-vida/{p.id}",
                    )
                )

    if empresa_id and principal.tiene("desempeno:gestionar", Alcance.EMPRESA):
        for p in await desempeno.alertas_periodo_prueba(session, empresa_id, hoy):
            items.append(
                s.Pendiente(
                    tipo="periodo_prueba",
                    grupo="Gestión",
                    id=p.contrato_id,
                    titulo=f"Periodo de prueba de {p.colaborador_nombre}",
                    detalle="Sin evaluación" if p.evaluacion_id is None else "Evaluación sin consolidar",
                    fecha=p.fin,
                    urgente=p.dias_restantes <= 5,
                    enlace=f"/desempeno/evaluaciones/{p.evaluacion_id}" if p.evaluacion_id else "/desempeno",
                )
            )

    return sorted(items, key=lambda i: (not i.urgente, i.fecha or date.max))


async def configuracion(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> s.EstadoConfiguracion:
    """Lista de pasos para dejar la plataforma lista; cada paso se marca solo al cumplirse."""

    async def contar(consulta) -> int:
        return await session.scalar(consulta) or 0

    sedes = await contar(select(func.count()).where(Sede.empresa_id == empresa_id, Sede.deleted_at.is_(None)))
    areas = await contar(select(func.count()).where(Area.empresa_id == empresa_id, Area.deleted_at.is_(None)))
    cargos = await contar(
        select(func.count()).where(Cargo.empresa_id == empresa_id, Cargo.deleted_at.is_(None))
    )
    smlmv = await contar(select(func.count()).where(Smlmv.anio == hoy.year))
    politica = await contar(select(func.count()).where(PoliticaDatosVersion.vigente_desde <= hoy))
    entidades = set(await session.scalars(select(EntidadSS.tipo).distinct()))
    colaboradores = await contar(
        select(func.count()).where(Colaborador.empresa_id == empresa_id, Colaborador.deleted_at.is_(None))
    )
    usuarios = await contar(
        select(func.count()).where(Usuario.deleted_at.is_(None), Usuario.activo.is_(True))
    )
    tipos_comite = set(
        await session.scalars(
            select(Comite.tipo).where(
                Comite.empresa_id == empresa_id,
                Comite.deleted_at.is_(None),
                Comite.periodo_desde <= hoy,
                Comite.periodo_hasta >= hoy,
            )
        )
    )
    tipos_ss = {"EPS", "AFP", "ARL", "CCF"}
    pasos = [
        s.Paso(
            clave="estructura",
            titulo="Estructura de la empresa",
            descripcion="Sedes, áreas y cargos: son la base de contratos, alcances y reportes.",
            hecho=bool(sedes and areas and cargos),
            enlace="/organizacion",
        ),
        s.Paso(
            clave="smlmv",
            titulo=f"Salario mínimo de {hoy.year}",
            descripcion="Sin él no se validan contratos ni se calculan la dotación ni los topes legales.",
            hecho=smlmv > 0,
            enlace="/parametros",
        ),
        s.Paso(
            clave="politica",
            titulo="Política de tratamiento de datos",
            descripcion="Requisito de la Ley 1581 de 2012 antes de registrar datos personales y sensibles.",
            hecho=politica > 0,
            enlace="/habeas-data",
        ),
        s.Paso(
            clave="entidades",
            titulo="Entidades de seguridad social",
            descripcion="EPS, fondos de pensiones, ARL y cajas de compensación para las afiliaciones.",
            hecho=tipos_ss <= {getattr(t, "value", t) for t in entidades},
            enlace="/habeas-data",
        ),
        s.Paso(
            clave="colaboradores",
            titulo="Colaboradores",
            descripcion="Registre la planta (uno a uno o con carga masiva) y sus contratos.",
            hecho=colaboradores > 0,
            enlace="/colaboradores",
        ),
        s.Paso(
            clave="usuarios",
            titulo="Usuarios y roles",
            descripcion="Cree los accesos de líderes, HSEQ, gerencia y colaboradores con su alcance.",
            hecho=usuarios > 1,
            enlace="/usuarios",
        ),
        s.Paso(
            clave="comites",
            titulo="Comités obligatorios",
            descripcion="COPASST o vigía de SST y Comité de Convivencia Laboral vigentes.",
            hecho={TipoComite.CONVIVENCIA} <= tipos_comite
            and bool({TipoComite.COPASST, TipoComite.VIGIA_SST} & tipos_comite),
            enlace="/comites",
        ),
    ]
    return s.EstadoConfiguracion(pasos=pasos, completos=sum(p.hecho for p in pasos), total=len(pasos))
