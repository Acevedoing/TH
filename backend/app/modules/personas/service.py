"""Directorio, búsqueda global, resumen de la ficha y línea de tiempo del colaborador.

No tiene tablas propias: lee lo que ya registran los demás módulos. Cada fuente se incluye solo si el
usuario tiene el permiso correspondiente sobre ese colaborador (o es el titular).
"""

import uuid
from datetime import date

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.crypto import hash_busqueda
from app.core.errors import NoEncontrado, Prohibido
from app.core.rbac import Alcance, Principal
from app.modules.contratos.models import Contrato, EstadoContrato, Otrosi, Prorroga, Terminacion
from app.modules.desempeno.models import Ciclo, EstadoEvaluacion, Evaluacion
from app.modules.documentos.models import Archivo, EstadoFirma, SolicitudFirma
from app.modules.formacion.models import Certificado
from app.modules.organizacion.models import Area, Cargo, Sede
from app.modules.personal.alcance import con_filtro
from app.modules.personal.expediente_models import CertificadoLaboral, ContactoEmergencia, FormacionAcademica
from app.modules.personal.models import (
    Afiliacion,
    AutorizacionDatos,
    Colaborador,
    EstadoColaborador,
    TipoEntidadSS,
)
from app.modules.personal.service import politica_vigente
from app.modules.personas import schemas as s
from app.modules.tiempos.models import EstadoSolicitud, Incapacidad, SolicitudNovedad

TIPOS_CONTRATO = {
    "indefinido": "Término indefinido",
    "fijo": "Término fijo",
    "obra_labor": "Obra o labor",
    "aprendizaje": "Aprendizaje SENA",
    "practica_laboral": "Práctica laboral",
    "ocasional": "Ocasional",
}


def _f(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _nombre(c: Colaborador) -> str:
    return f"{c.nombres} {c.apellidos}"


async def puede(session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, permiso: str) -> bool:
    """El titular siempre; los demás, si el colaborador está dentro del alcance del permiso."""
    if principal.colaborador_id == colaborador_id:
        return True
    try:
        consulta = con_filtro(
            select(Colaborador.id).where(Colaborador.id == colaborador_id), principal, permiso
        )
    except Prohibido:
        return False
    return await session.scalar(consulta) is not None


async def empresa_del_usuario(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None
) -> uuid.UUID:
    """Quien no gestiona toda la empresa solo consulta el directorio de la empresa donde trabaja."""
    if principal.tiene("colaboradores:leer", Alcance.EMPRESA) and empresa_id:
        return empresa_id
    if principal.colaborador_id:
        propia = await session.scalar(
            select(Colaborador.empresa_id).where(Colaborador.id == principal.colaborador_id)
        )
        if propia:
            return propia
    if empresa_id and principal.tiene("colaboradores:leer", Alcance.EMPRESA):
        return empresa_id
    raise Prohibido("El directorio es solo para colaboradores de la empresa", codigo="sin_permiso")


def _consulta_directorio(empresa_id: uuid.UUID):
    return (
        select(Colaborador, Contrato, Cargo.nombre, Area.nombre, Sede.nombre)
        .join(
            Contrato,
            (Contrato.colaborador_id == Colaborador.id) & (Contrato.estado == EstadoContrato.VIGENTE),
        )
        .join(Cargo, Cargo.id == Contrato.cargo_id)
        .outerjoin(Area, Area.id == Contrato.area_id)
        .outerjoin(Sede, Sede.id == Contrato.sede_id)
        .where(
            Colaborador.empresa_id == empresa_id,
            Colaborador.deleted_at.is_(None),
            Colaborador.estado == EstadoColaborador.ACTIVO,
        )
    )


async def directorio(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None, buscar: str | None
) -> list[s.Persona]:
    empresa = await empresa_del_usuario(session, principal, empresa_id)
    consulta = _consulta_directorio(empresa)
    if buscar and buscar.strip():
        patron = f"%{buscar.strip().lower()}%"
        consulta = consulta.where(
            or_(
                func.lower(Colaborador.nombres + " " + Colaborador.apellidos).like(patron),
                func.lower(Cargo.nombre).like(patron),
                func.lower(Area.nombre).like(patron),
            )
        )
    filas = await session.execute(consulta.order_by(Colaborador.nombres, Colaborador.apellidos))
    return [
        s.Persona(
            id=c.id,
            nombre=_nombre(c),
            cargo=cargo,
            area=area,
            area_id=k.area_id,
            sede=sede,
            email_corporativo=c.email_corporativo,
            jefe_id=k.jefe_inmediato_id,
            ingreso=c.fecha_ingreso_empresa,
        )
        for c, k, cargo, area, sede in filas
    ]


async def buscar(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None, q: str
) -> list[s.Resultado]:
    """Personas para la búsqueda global: la ficha si está en su alcance; si no, su tarjeta del directorio."""
    texto = q.strip()
    if len(texto) < 2:
        return []
    resultados: dict[uuid.UUID, s.Resultado] = {}
    try:
        visibles = con_filtro(select(Colaborador), principal, "colaboradores:leer").where(
            Colaborador.deleted_at.is_(None),
            or_(
                Colaborador.numero_documento_hash == hash_busqueda(texto),
                func.lower(Colaborador.nombres + " " + Colaborador.apellidos).like(f"%{texto.lower()}%"),
            ),
        )
        if empresa_id:
            visibles = visibles.where(Colaborador.empresa_id == empresa_id)
        for c in await session.scalars(visibles.order_by(Colaborador.nombres).limit(8)):
            resultados[c.id] = s.Resultado(
                tipo="colaborador",
                id=c.id,
                titulo=_nombre(c),
                detalle="Retirado" if c.estado == EstadoColaborador.RETIRADO else None,
                enlace=f"/colaboradores/{c.id}",
            )
    except Prohibido:
        pass
    try:
        for p in await directorio(session, principal, empresa_id, texto):
            if p.id in resultados:
                resultados[p.id].detalle = " · ".join(x for x in (p.cargo, p.area) if x)
            elif len(resultados) < 12:
                resultados[p.id] = s.Resultado(
                    tipo="persona",
                    id=p.id,
                    titulo=p.nombre,
                    detalle=" · ".join(x for x in (p.cargo, p.area) if x),
                    enlace=f"/directorio?persona={p.id}",
                )
    except Prohibido:
        pass
    return list(resultados.values())


async def _visible(session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID) -> Colaborador:
    colaborador = await session.get(Colaborador, colaborador_id)
    if (
        colaborador is None
        or colaborador.deleted_at is not None
        or not await puede(session, principal, colaborador_id, "colaboradores:leer")
    ):
        raise NoEncontrado("Colaborador no encontrado")
    return colaborador


def _meses(desde: date, hasta: date) -> int:
    return max(0, (hasta.year - desde.year) * 12 + hasta.month - desde.month - (hasta.day < desde.day))


async def _expediente(session: AsyncSession, c: Colaborador) -> list[s.PasoExpediente]:
    """Qué partes básicas del expediente ya tienen datos. Solo dice si existen, nunca su contenido.

    De seguridad social cuenta EPS y ARL, las mismas de la carga masiva: pensión y caja no aplican a todos
    (pensionados, aprendices).
    """

    async def hay(*condiciones) -> bool:
        return bool(await session.scalar(select(exists().where(*condiciones))))

    afiliado = set(
        await session.scalars(
            select(Afiliacion.tipo).where(
                Afiliacion.colaborador_id == c.id, Afiliacion.fecha_retiro.is_(None)
            )
        )
    )
    pasos = {
        "contacto": bool(c.celular and c.direccion),
        "emergencia": await hay(
            ContactoEmergencia.colaborador_id == c.id, ContactoEmergencia.deleted_at.is_(None)
        ),
        "formacion": await hay(
            FormacionAcademica.colaborador_id == c.id, FormacionAcademica.deleted_at.is_(None)
        ),
        "contrato": await hay(Contrato.colaborador_id == c.id, Contrato.estado == EstadoContrato.VIGENTE),
        "documentos": await hay(Archivo.colaborador_id == c.id, Archivo.deleted_at.is_(None)),
        "eps": TipoEntidadSS.EPS in afiliado,
        "arl": TipoEntidadSS.ARL in afiliado,
    }
    if politica := await politica_vigente(session):
        pasos["autorizacion"] = await hay(
            AutorizacionDatos.colaborador_id == c.id,
            AutorizacionDatos.politica_id == politica.id,
            AutorizacionDatos.revocada_at.is_(None),
        )
    return [s.PasoExpediente(codigo=k, completo=v) for k, v in pasos.items()]


async def resumen(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, hoy: date
) -> s.Resumen:
    c = await _visible(session, principal, colaborador_id)
    salida = s.Resumen(
        id=c.id,
        nombre=_nombre(c),
        estado=c.estado.value,
        ingreso=c.fecha_ingreso_empresa,
        retiro=c.fecha_retiro_empresa,
        antiguedad_meses=_meses(c.fecha_ingreso_empresa, c.fecha_retiro_empresa or hoy)
        if c.fecha_ingreso_empresa
        else None,
    )
    jefe = aliased(Colaborador)
    fila = (
        await session.execute(
            select(Contrato, Cargo.nombre, Area.nombre, Sede.nombre, jefe)
            .join(Cargo, Cargo.id == Contrato.cargo_id)
            .outerjoin(Area, Area.id == Contrato.area_id)
            .outerjoin(Sede, Sede.id == Contrato.sede_id)
            .outerjoin(jefe, jefe.id == Contrato.jefe_inmediato_id)
            .where(Contrato.colaborador_id == c.id, Contrato.estado != EstadoContrato.ANULADO)
            .order_by(Contrato.estado != EstadoContrato.VIGENTE, Contrato.fecha_inicio.desc())
            .limit(1)
        )
    ).first()
    if fila:
        k, cargo, area, sede, j = fila
        salida.cargo, salida.area, salida.sede = cargo, area, sede
        salida.jefe_id, salida.jefe = (j.id, _nombre(j)) if j else (None, None)
        salida.tipo_contrato = TIPOS_CONTRATO.get(k.tipo.value, k.tipo.value)
        salida.modalidad = k.modalidad.value.replace("_", " ")
        salida.fin_contrato = k.fecha_fin_vigente
        if await puede(session, principal, c.id, "contratos:leer"):
            salida.salario = k.salario
    if await puede(session, principal, c.id, "colaboradores:gestionar") or principal.colaborador_id == c.id:
        salida.firmas_pendientes = (
            await session.scalar(
                select(func.count()).where(
                    SolicitudFirma.colaborador_id == c.id, SolicitudFirma.estado == EstadoFirma.PENDIENTE
                )
            )
            or 0
        )
        if c.estado != EstadoColaborador.RETIRADO:
            salida.expediente = await _expediente(session, c)
    if await puede(session, principal, c.id, "formacion:leer"):
        salida.certificados_formacion = (
            await session.scalar(
                select(func.count()).where(
                    Certificado.colaborador_id == c.id, Certificado.revocado.is_(False)
                )
            )
            or 0
        )
    return salida


async def linea_tiempo(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> list[s.Evento]:
    """Hechos del colaborador, del más reciente al más antiguo. Sin diagnósticos ni puntajes."""
    c = await _visible(session, principal, colaborador_id)
    eventos: list[s.Evento] = []

    if await puede(session, principal, c.id, "contratos:leer"):
        contratos = list(
            await session.execute(
                select(Contrato, Cargo.nombre)
                .join(Cargo, Cargo.id == Contrato.cargo_id)
                .where(Contrato.colaborador_id == c.id, Contrato.estado != EstadoContrato.ANULADO)
                .order_by(Contrato.fecha_inicio)
            )
        )
        for i, (k, cargo) in enumerate(contratos):
            enlace = (
                f"/contratos/{k.id}" if principal.tiene("contratos:leer", Alcance.EQUIPO) else None
            )  # pantalla de gestión
            eventos.append(
                s.Evento(
                    fecha=k.fecha_inicio,
                    categoria="contrato",
                    titulo=f"{'Ingreso' if i == 0 else 'Nuevo contrato'} como {cargo}",
                    detalle=f"{TIPOS_CONTRATO.get(k.tipo.value, k.tipo.value)} · {k.numero}",
                    enlace=enlace,
                )
            )
            for p in await session.scalars(select(Prorroga).where(Prorroga.contrato_id == k.id)):
                eventos.append(
                    s.Evento(
                        fecha=p.fecha_inicio,
                        categoria="contrato",
                        titulo=f"Prórroga n.º {p.numero}",
                        detalle=f"Hasta el {_f(p.fecha_fin)}{' (automática)' if p.origen == 'automatica' else ''}",
                        enlace=enlace,
                    )
                )
            for o in await session.scalars(select(Otrosi).where(Otrosi.contrato_id == k.id)):
                eventos.append(
                    s.Evento(
                        fecha=o.vigente_desde,
                        categoria="contrato",
                        titulo="Otrosí",
                        detalle=o.descripcion,
                        enlace=enlace,
                    )
                )
            t = await session.scalar(select(Terminacion).where(Terminacion.contrato_id == k.id))
            if t:
                eventos.append(
                    s.Evento(
                        fecha=t.fecha,
                        categoria="contrato",
                        titulo="Retiro",
                        detalle=t.causal.value.replace("_", " ").capitalize(),
                        enlace=enlace,
                    )
                )

    if await puede(session, principal, c.id, "novedades:leer"):
        for n in await session.scalars(
            select(SolicitudNovedad).where(
                SolicitudNovedad.colaborador_id == c.id, SolicitudNovedad.estado == EstadoSolicitud.APROBADA
            )
        ):
            rango = (
                _f(n.fecha_inicio)
                if n.fecha_inicio == n.fecha_fin
                else f"{_f(n.fecha_inicio)} – {_f(n.fecha_fin)}"
            )
            eventos.append(
                s.Evento(
                    fecha=n.fecha_inicio,
                    categoria="tiempo",
                    titulo=n.tipo.nombre,
                    detalle=rango,
                    enlace="/novedades",
                )
            )
        for inc in await session.scalars(
            select(Incapacidad).where(Incapacidad.colaborador_id == c.id, Incapacidad.anulada.is_(False))
        ):
            eventos.append(
                s.Evento(
                    fecha=inc.fecha_inicio,
                    categoria="tiempo",
                    titulo="Incapacidad" if inc.prorroga_de_id is None else "Prórroga de incapacidad",
                    detalle=f"{inc.dias} días",
                    enlace="/incapacidades" if principal.tiene("novedades:leer", Alcance.EQUIPO) else None,
                )
            )

    if await puede(session, principal, c.id, "formacion:leer"):
        for cert in await session.scalars(
            select(Certificado).where(Certificado.colaborador_id == c.id, Certificado.revocado.is_(False))
        ):
            eventos.append(
                s.Evento(
                    fecha=cert.emitido_el,
                    categoria="formacion",
                    titulo=f"Certificado: {cert.curso.nombre}",
                    detalle=cert.emisor_externo if cert.origen == "externo" else None,
                )
            )

    if await puede(session, principal, c.id, "desempeno:gestionar") or principal.colaborador_id == c.id:
        for ev, ciclo in await session.execute(
            select(Evaluacion, Ciclo.nombre)
            .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
            .where(Evaluacion.evaluado_id == c.id, Evaluacion.estado != EstadoEvaluacion.EN_CURSO)
        ):
            eventos.append(
                s.Evento(
                    fecha=ev.updated_at.date(),
                    categoria="desempeno",
                    titulo=f"Evaluación consolidada: {ciclo}",
                    enlace=f"/desempeno/evaluaciones/{ev.id}",
                )
            )

    if await puede(session, principal, c.id, "colaboradores:gestionar") or principal.colaborador_id == c.id:
        for f, nombre in await session.execute(
            select(SolicitudFirma, Archivo.nombre_original)
            .join(Archivo, Archivo.id == SolicitudFirma.archivo_id)
            .where(SolicitudFirma.colaborador_id == c.id, SolicitudFirma.estado == EstadoFirma.FIRMADA)
        ):
            if f.firmado_at:
                eventos.append(
                    s.Evento(fecha=f.firmado_at.date(), categoria="documento", titulo=f"Firmó: {nombre}")
                )
        for cl in await session.scalars(
            select(CertificadoLaboral).where(CertificadoLaboral.colaborador_id == c.id)
        ):
            eventos.append(
                s.Evento(
                    fecha=cl.emitido_el,
                    categoria="documento",
                    titulo="Certificado laboral expedido",
                    detalle=cl.dirigido_a,
                )
            )

    return sorted(eventos, key=lambda e: e.fecha, reverse=True)
