import hashlib
import time
import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.formacion import pdf
from app.modules.formacion import schemas as s
from app.modules.formacion.models import (
    Asistencia,
    Certificado,
    Convocatoria,
    Curso,
    EstadoSesion,
    IntentoEvaluacion,
    RequisitoFormacion,
    Sesion,
)
from app.modules.organizacion.models import Cargo, Empresa
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.personal.service import obtener_visible
from app.modules.tiempos.comun import nombres
from app.reglas_legales import formacion as reglas
from app.shared import crud
from app.shared.types import ahora_utc

MAX_INTENTOS_POST = 3
DOS = Decimal("0.01")


def _secreto_qr() -> bytes:
    return hashlib.sha256(b"qr-asistencia:" + get_settings().jwt_secret.get_secret_value().encode()).digest()


# ======================= cursos y matriz =======================


async def listar_cursos(session: AsyncSession, empresa_id: uuid.UUID) -> list[Curso]:
    return await crud.listar(session, Curso, Curso.empresa_id == empresa_id, orden=Curso.nombre)


async def crear_curso(session: AsyncSession, datos: s.CursoIn) -> Curso:
    curso = Curso(
        **datos.model_dump(exclude={"evaluacion"}), evaluacion=[p.model_dump() for p in datos.evaluacion]
    )
    return await crud.guardar(session, curso, "Ya existe un curso con ese código")


async def actualizar_curso(session: AsyncSession, curso_id: uuid.UUID, datos: s.CursoActualizar) -> Curso:
    curso = await crud.obtener(session, Curso, curso_id, "Curso")
    cambios = datos.model_dump(exclude_unset=True, exclude={"evaluacion"})
    for campo, valor in cambios.items():
        setattr(curso, campo, valor)
    if datos.evaluacion is not None:
        curso.evaluacion = [p.model_dump() for p in datos.evaluacion]
    await session.commit()
    return curso


async def listar_requisitos(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.RequisitoOut]:
    filas = await session.scalars(
        select(RequisitoFormacion)
        .join(Curso, Curso.id == RequisitoFormacion.curso_id)
        .where(Curso.empresa_id == empresa_id)
    )
    salida = []
    for r in filas:
        o = s.RequisitoOut.model_validate(r)
        o.curso_nombre = r.curso.nombre
        salida.append(o)
    return salida


async def crear_requisito(session: AsyncSession, datos: s.RequisitoIn) -> s.RequisitoOut:
    curso = await crud.obtener(session, Curso, datos.curso_id, "Curso")
    cargo = await crud.obtener(session, Cargo, datos.cargo_id, "Cargo")
    if curso.empresa_id != cargo.empresa_id:
        raise ReglaNegocio("El curso y el cargo pertenecen a empresas distintas")
    requisito = RequisitoFormacion(**datos.model_dump(), curso=curso)
    await crud.guardar(session, requisito, "Ese curso ya es requisito del cargo")
    o = s.RequisitoOut.model_validate(requisito)
    o.curso_nombre = curso.nombre
    return o


async def eliminar_requisito(session: AsyncSession, requisito_id: uuid.UUID) -> None:
    requisito = await crud.obtener(session, RequisitoFormacion, requisito_id, "Requisito")
    await session.delete(requisito)
    await session.commit()


# ======================= sesiones =======================


async def _conteos(session: AsyncSession, ids: list[uuid.UUID]) -> tuple[dict, dict]:
    if not ids:
        return {}, {}
    conv = dict(
        (
            await session.execute(
                select(Convocatoria.sesion_id, func.count())
                .where(Convocatoria.sesion_id.in_(ids))
                .group_by(Convocatoria.sesion_id)
            )
        ).all()
    )
    asis = dict(
        (
            await session.execute(
                select(Asistencia.sesion_id, func.count())
                .where(Asistencia.sesion_id.in_(ids))
                .group_by(Asistencia.sesion_id)
            )
        ).all()
    )
    return conv, asis


async def _sesiones_out(session: AsyncSession, sesiones: list[Sesion]) -> list[s.SesionOut]:
    conv, asis = await _conteos(session, [x.id for x in sesiones])
    salida = []
    for x in sesiones:
        o = s.SesionOut.model_validate(x)
        o.curso_nombre = x.curso.nombre
        o.tiene_evaluacion = bool(x.curso.evaluacion)
        o.convocados = conv.get(x.id, 0)
        o.asistentes = asis.get(x.id, 0)
        salida.append(o)
    return salida


async def listar_sesiones(
    session: AsyncSession, empresa_id: uuid.UUID, desde: date | None
) -> list[s.SesionOut]:
    consulta = select(Sesion).join(Curso, Curso.id == Sesion.curso_id).where(Curso.empresa_id == empresa_id)
    if desde:
        consulta = consulta.where(Sesion.fin >= desde)
    return await _sesiones_out(session, list(await session.scalars(consulta.order_by(Sesion.inicio.desc()))))


async def crear_sesion(session: AsyncSession, datos: s.SesionIn) -> s.SesionOut:
    curso = await crud.obtener(session, Curso, datos.curso_id, "Curso")
    sesion = Sesion(**datos.model_dump(), curso=curso, estado=EstadoSesion.PROGRAMADA)
    session.add(sesion)
    await session.commit()
    return (await _sesiones_out(session, [sesion]))[0]


async def cambiar_estado(session: AsyncSession, sesion_id: uuid.UUID, estado: EstadoSesion) -> s.SesionOut:
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    sesion.estado = estado
    await session.commit()
    return (await _sesiones_out(session, [sesion]))[0]


async def _colaboradores_activos_con_cargo(
    session: AsyncSession, empresa_id: uuid.UUID, cargo_id: uuid.UUID
) -> list[uuid.UUID]:
    filas = await session.scalars(
        select(Contrato.colaborador_id).where(
            Contrato.empresa_id == empresa_id,
            Contrato.cargo_id == cargo_id,
            Contrato.estado == EstadoContrato.VIGENTE,
        )
    )
    return list(dict.fromkeys(filas))


async def convocar(session: AsyncSession, sesion_id: uuid.UUID, datos: s.ConvocarIn) -> s.SesionOut:
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    if sesion.estado == EstadoSesion.CANCELADA:
        raise ReglaNegocio("La sesión está cancelada")
    ids = list(datos.colaborador_ids)
    if datos.cargo_id:
        ids += await _colaboradores_activos_con_cargo(session, sesion.curso.empresa_id, datos.cargo_id)
    if not ids:
        raise ReglaNegocio("No hay colaboradores para convocar")
    validos = set(
        await session.scalars(
            select(Colaborador.id).where(
                Colaborador.id.in_(ids),
                Colaborador.empresa_id == sesion.curso.empresa_id,
                Colaborador.estado == EstadoColaborador.ACTIVO,
            )
        )
    )
    existentes = set(
        await session.scalars(select(Convocatoria.colaborador_id).where(Convocatoria.sesion_id == sesion.id))
    )
    nuevos = [c for c in dict.fromkeys(ids) if c in validos and c not in existentes]
    if sesion.cupo and len(existentes) + len(nuevos) > sesion.cupo:
        raise ReglaNegocio(f"Se supera el cupo de la sesión ({sesion.cupo})")
    for colaborador_id in nuevos:
        session.add(Convocatoria(sesion_id=sesion.id, colaborador_id=colaborador_id))
    await session.commit()
    return (await _sesiones_out(session, [sesion]))[0]


def _promedio(valores: list[Decimal]) -> Decimal | None:
    return (sum(valores, Decimal(0)) / len(valores)).quantize(DOS) if valores else None


async def detalle_sesion(session: AsyncSession, sesion_id: uuid.UUID) -> s.DetalleSesion:
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    convocados = set(
        await session.scalars(select(Convocatoria.colaborador_id).where(Convocatoria.sesion_id == sesion.id))
    )
    asistencias = {
        a.colaborador_id: a
        for a in await session.scalars(select(Asistencia).where(Asistencia.sesion_id == sesion.id))
    }
    intentos: dict[tuple[uuid.UUID, str], IntentoEvaluacion] = {}
    for i in await session.scalars(
        select(IntentoEvaluacion)
        .where(IntentoEvaluacion.sesion_id == sesion.id)
        .order_by(IntentoEvaluacion.created_at)
    ):
        previo = intentos.get((i.colaborador_id, i.momento))
        if previo is None or i.puntaje >= previo.puntaje:
            intentos[(i.colaborador_id, i.momento)] = i
    certificados = {
        c.colaborador_id: c.codigo_verificacion
        for c in await session.scalars(
            select(Certificado).where(Certificado.sesion_id == sesion.id, Certificado.revocado.is_(False))
        )
    }
    ids = convocados | set(asistencias)
    mapa = await nombres(session, ids)
    participantes = []
    for cid in ids:
        pre, post = intentos.get((cid, "pre")), intentos.get((cid, "post"))
        participantes.append(
            s.ParticipanteOut(
                colaborador_id=cid,
                nombre=mapa.get(cid, ""),
                convocado=cid in convocados,
                asistio=cid in asistencias,
                metodo=asistencias[cid].metodo if cid in asistencias else None,
                pre=pre.puntaje if pre else None,
                post=post.puntaje if post else None,
                aprobado=post.aprobado if post else None,
                certificado=certificados.get(cid),
            )
        )
    participantes.sort(key=lambda p: p.nombre)

    pares = [(p.pre, p.post) for p in participantes if p.pre is not None and p.post is not None]
    posts = [p for p in participantes if p.post is not None]
    eficacia = s.Eficacia(
        convocados=len(convocados),
        asistentes=len(asistencias),
        porcentaje_asistencia=(
            Decimal(len(asistencias.keys() & convocados)) * 100 / len(convocados)
        ).quantize(DOS)
        if convocados
        else None,
        promedio_pre=_promedio([a for a, _ in pares]),
        promedio_post=_promedio([b for _, b in pares]),
        mejora=(_promedio([b - a for a, b in pares]) if pares else None),
        porcentaje_aprobacion=(Decimal(sum(1 for p in posts if p.aprobado)) * 100 / len(posts)).quantize(DOS)
        if posts
        else None,
    )
    return s.DetalleSesion(
        sesion=(await _sesiones_out(session, [sesion]))[0], participantes=participantes, eficacia=eficacia
    )


# ======================= asistencia por QR =======================


def qr(sesion: Sesion) -> s.QrOut:
    ahora = time.time()
    ventana = reglas.ventana_actual(ahora)
    token = reglas.token_qr(_secreto_qr(), str(sesion.id), ventana)
    restante = int((ventana + 1) * reglas.VENTANA_QR_SEGUNDOS - ahora)
    url = f"{get_settings().url_publica}/asistencia/{sesion.id}?t={token}"
    return s.QrOut(token=token, url=url, expira_en_segundos=restante)


async def qr_sesion(session: AsyncSession, sesion_id: uuid.UUID) -> s.QrOut:
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    if sesion.estado == EstadoSesion.CANCELADA:
        raise ReglaNegocio("La sesión está cancelada")
    return qr(sesion)


async def _registrar_asistencia(
    session: AsyncSession,
    sesion: Sesion,
    colaborador_id: uuid.UUID,
    metodo: str,
    firma: str | None,
    ip: str | None,
) -> bool:
    if await session.scalar(
        select(Asistencia.id).where(
            Asistencia.sesion_id == sesion.id, Asistencia.colaborador_id == colaborador_id
        )
    ):
        return False
    if not await session.scalar(
        select(Convocatoria.id).where(
            Convocatoria.sesion_id == sesion.id, Convocatoria.colaborador_id == colaborador_id
        )
    ):
        if (
            sesion.cupo
            and (await session.scalar(select(func.count()).where(Convocatoria.sesion_id == sesion.id)))
            >= sesion.cupo
        ):
            raise ReglaNegocio("La sesión ya completó el cupo")
        session.add(Convocatoria(sesion_id=sesion.id, colaborador_id=colaborador_id))
    session.add(
        Asistencia(
            sesion_id=sesion.id,
            colaborador_id=colaborador_id,
            registrada_at=ahora_utc(),
            metodo=metodo,
            firma_imagen=firma,
            ip=ip,
        )
    )
    await session.flush()
    await _emitir_si_corresponde(session, sesion, colaborador_id)
    return True


async def asistencia_qr(
    session: AsyncSession, principal: Principal, sesion_id: uuid.UUID, datos: s.AsistenciaIn, ip: str | None
) -> s.MiSesion:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador")
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    colaborador = await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")
    if colaborador.empresa_id != sesion.curso.empresa_id or colaborador.estado != EstadoColaborador.ACTIVO:
        raise Prohibido("La sesión es de otra empresa o su vinculación no está activa")
    if sesion.estado == EstadoSesion.CANCELADA:
        raise ReglaNegocio("La sesión está cancelada")
    if not datos.token or not reglas.token_valido(_secreto_qr(), str(sesion.id), datos.token, time.time()):
        raise ReglaNegocio(
            "El código QR venció o no es válido: escanee el que se proyecta ahora", codigo="qr_invalido"
        )
    ahora = ahora_utc()
    if not (sesion.inicio - timedelta(minutes=30) <= ahora <= sesion.fin + timedelta(minutes=60)):
        raise ReglaNegocio(
            "La asistencia solo se registra entre 30 minutos antes y 1 hora después de la sesión"
        )
    if not datos.firma_imagen:
        raise ReglaNegocio("Firme para registrar la asistencia")
    if not await _registrar_asistencia(session, sesion, colaborador.id, "qr", datos.firma_imagen, ip):
        raise Conflicto("Su asistencia ya estaba registrada")
    await session.commit()
    return await _mi_sesion(session, sesion, colaborador.id)


async def asistencia_manual(
    session: AsyncSession, sesion_id: uuid.UUID, datos: s.AsistenciaManualIn
) -> s.DetalleSesion:
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    validos = set(
        await session.scalars(
            select(Colaborador.id).where(
                Colaborador.id.in_(datos.colaborador_ids), Colaborador.empresa_id == sesion.curso.empresa_id
            )
        )
    )
    for cid in datos.colaborador_ids:
        if cid in validos:
            await _registrar_asistencia(session, sesion, cid, "manual", None, None)
    await session.commit()
    return await detalle_sesion(session, sesion.id)


# ======================= evaluación =======================


async def _intentos(
    session: AsyncSession, sesion_id: uuid.UUID, colaborador_id: uuid.UUID, momento: str
) -> list[IntentoEvaluacion]:
    return list(
        await session.scalars(
            select(IntentoEvaluacion).where(
                IntentoEvaluacion.sesion_id == sesion_id,
                IntentoEvaluacion.colaborador_id == colaborador_id,
                IntentoEvaluacion.momento == momento,
            )
        )
    )


async def _participante(
    session: AsyncSession, principal: Principal, sesion_id: uuid.UUID
) -> tuple[Sesion, uuid.UUID]:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador")
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    convocado = await session.scalar(
        select(Convocatoria.id).where(
            Convocatoria.sesion_id == sesion.id, Convocatoria.colaborador_id == principal.colaborador_id
        )
    )
    if not convocado:
        raise NoEncontrado("No está convocado a esta sesión")
    return sesion, principal.colaborador_id


async def evaluacion(
    session: AsyncSession, principal: Principal, sesion_id: uuid.UUID, momento: str
) -> s.EvaluacionOut:
    sesion, cid = await _participante(session, principal, sesion_id)
    if not sesion.curso.evaluacion:
        raise ReglaNegocio("Este curso no tiene evaluación")
    intentos = await _intentos(session, sesion.id, cid, momento)
    restantes = (1 if momento == "pre" else MAX_INTENTOS_POST) - len(intentos)
    if momento == "post" and any(i.aprobado for i in intentos):
        restantes = 0
    return s.EvaluacionOut(
        momento=momento,
        preguntas=[
            s.PreguntaPublica(texto=p["texto"], opciones=p["opciones"]) for p in sesion.curso.evaluacion
        ],
        puntaje_minimo=sesion.curso.puntaje_minimo,
        intentos_restantes=max(restantes, 0),
    )


async def responder(
    session: AsyncSession, principal: Principal, sesion_id: uuid.UUID, datos: s.RespuestasIn
) -> s.ResultadoEvaluacion:
    sesion, cid = await _participante(session, principal, sesion_id)
    estado = await evaluacion(session, principal, sesion_id, datos.momento)
    if estado.intentos_restantes == 0:
        raise ReglaNegocio("No le quedan intentos para esta evaluación")
    asistio = await session.scalar(
        select(Asistencia.id).where(Asistencia.sesion_id == sesion.id, Asistencia.colaborador_id == cid)
    )
    if datos.momento == "pre" and asistio and await _intentos(session, sesion.id, cid, "post"):
        raise ReglaNegocio("El pre-test se presenta antes del post-test")
    if datos.momento == "post" and not asistio:
        raise ReglaNegocio("Registre su asistencia antes de presentar la evaluación final")
    try:
        nota = reglas.calificar(sesion.curso.evaluacion, datos.respuestas, sesion.curso.puntaje_minimo)
    except ValueError as exc:
        raise ReglaNegocio(str(exc)) from exc
    session.add(
        IntentoEvaluacion(
            sesion_id=sesion.id,
            colaborador_id=cid,
            momento=datos.momento,
            puntaje=nota.puntaje,
            aprobado=nota.aprobado,
            respuestas=datos.respuestas,
        )
    )
    await session.flush()
    certificado = await _emitir_si_corresponde(session, sesion, cid) if datos.momento == "post" else None
    await session.commit()
    return s.ResultadoEvaluacion(
        momento=datos.momento,
        correctas=nota.correctas,
        total=nota.total,
        puntaje=nota.puntaje,
        aprobado=nota.aprobado,
        certificado=certificado.codigo_verificacion if certificado else None,
    )


async def _mi_sesion(session: AsyncSession, sesion: Sesion, cid: uuid.UUID) -> s.MiSesion:
    asistio = bool(
        await session.scalar(
            select(Asistencia.id).where(Asistencia.sesion_id == sesion.id, Asistencia.colaborador_id == cid)
        )
    )
    pre = await _intentos(session, sesion.id, cid, "pre")
    post = await _intentos(session, sesion.id, cid, "post")
    mejor_post = max(post, key=lambda i: i.puntaje) if post else None
    return s.MiSesion(
        sesion=(await _sesiones_out(session, [sesion]))[0],
        asistio=asistio,
        pre=pre[0].puntaje if pre else None,
        post=mejor_post.puntaje if mejor_post else None,
        aprobado=mejor_post.aprobado if mejor_post else None,
    )


async def mis_sesiones(session: AsyncSession, principal: Principal) -> list[s.MiSesion]:
    if principal.colaborador_id is None:
        return []
    sesiones = list(
        await session.scalars(
            select(Sesion)
            .join(Convocatoria, Convocatoria.sesion_id == Sesion.id)
            .where(
                Convocatoria.colaborador_id == principal.colaborador_id,
                Sesion.estado != EstadoSesion.CANCELADA,
            )
            .order_by(Sesion.inicio.desc())
        )
    )
    return [await _mi_sesion(session, x, principal.colaborador_id) for x in sesiones]


async def sesion_para_participante(
    session: AsyncSession, principal: Principal, sesion_id: uuid.UUID
) -> s.SesionOut:
    """Datos básicos de la sesión para la pantalla de asistencia por QR."""
    sesion = await crud.obtener(session, Sesion, sesion_id, "Sesión")
    if principal.colaborador_id:
        colaborador = await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")
        if colaborador.empresa_id == sesion.curso.empresa_id:
            return (await _sesiones_out(session, [sesion]))[0]
    raise NoEncontrado("Sesión no encontrada")


# ======================= certificados =======================


async def _emitir_si_corresponde(session: AsyncSession, sesion: Sesion, cid: uuid.UUID) -> Certificado | None:
    """Certifica a quien asistió y, si el curso tiene evaluación, aprobó el post-test."""
    if await session.scalar(
        select(Certificado).where(
            Certificado.sesion_id == sesion.id,
            Certificado.colaborador_id == cid,
            Certificado.revocado.is_(False),
        )
    ):
        return None
    if not await session.scalar(
        select(Asistencia.id).where(Asistencia.sesion_id == sesion.id, Asistencia.colaborador_id == cid)
    ):
        return None
    puntaje = None
    if sesion.curso.evaluacion:
        aprobados = [i for i in await _intentos(session, sesion.id, cid, "post") if i.aprobado]
        if not aprobados:
            return None
        puntaje = max(i.puntaje for i in aprobados)
    emitido = date.today()
    certificado = Certificado(
        colaborador_id=cid,
        curso_id=sesion.curso_id,
        curso=sesion.curso,
        sesion_id=sesion.id,
        origen="interno",
        codigo_verificacion=reglas.codigo_verificacion(),
        emitido_el=emitido,
        vence_el=reglas.vencimiento(emitido, sesion.curso.vigencia_meses),
        puntaje=puntaje,
        revocado=False,
    )
    session.add(certificado)
    await session.flush()
    return certificado


async def _certificados_out(session: AsyncSession, certificados: list[Certificado]) -> list[s.CertificadoOut]:
    mapa = await nombres(session, {c.colaborador_id for c in certificados})
    salida = []
    for c in certificados:
        o = s.CertificadoOut.model_validate(c)
        o.colaborador_nombre = mapa.get(c.colaborador_id)
        o.curso_nombre = c.curso.nombre
        salida.append(o)
    return salida


async def certificados_de(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> list[s.CertificadoOut]:
    if principal.colaborador_id != colaborador_id:
        await obtener_visible(session, principal, colaborador_id, "formacion:leer")
    certificados = list(
        await session.scalars(
            select(Certificado)
            .where(Certificado.colaborador_id == colaborador_id)
            .order_by(Certificado.emitido_el.desc())
        )
    )
    return await _certificados_out(session, certificados)


async def registrar_externo(session: AsyncSession, datos: s.CertificadoExternoIn) -> s.CertificadoOut:
    curso = await crud.obtener(session, Curso, datos.curso_id, "Curso")
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if colaborador.empresa_id != curso.empresa_id:
        raise ReglaNegocio("El curso pertenece a otra empresa")
    certificado = Certificado(
        colaborador_id=colaborador.id,
        curso_id=curso.id,
        curso=curso,
        archivo_id=datos.archivo_id,
        origen="externo",
        codigo_verificacion=reglas.codigo_verificacion(),
        emitido_el=datos.emitido_el,
        vence_el=datos.vence_el or reglas.vencimiento(datos.emitido_el, curso.vigencia_meses),
        emisor_externo=datos.emisor_externo,
        revocado=False,
    )
    session.add(certificado)
    await session.commit()
    return (await _certificados_out(session, [certificado]))[0]


async def certificado_visible(
    session: AsyncSession, principal: Principal, certificado_id: uuid.UUID
) -> Certificado:
    certificado = await crud.obtener(session, Certificado, certificado_id, "Certificado")
    if principal.colaborador_id != certificado.colaborador_id:
        await obtener_visible(session, principal, certificado.colaborador_id, "formacion:leer")
    return certificado


async def verificar(session: AsyncSession, codigo: str) -> s.Verificacion:
    certificado = await session.scalar(
        select(Certificado).where(Certificado.codigo_verificacion == codigo.strip().upper())
    )
    if certificado is None:
        return s.Verificacion(valido=False, estado="no_existe")
    colaborador = await crud.obtener(session, Colaborador, certificado.colaborador_id, "Colaborador")
    empresa = await session.get(Empresa, certificado.curso.empresa_id)
    vigente = not certificado.revocado and (
        certificado.vence_el is None or certificado.vence_el >= date.today()
    )
    doc = colaborador.numero_documento
    return s.Verificacion(
        valido=vigente,
        estado="revocado" if certificado.revocado else ("vigente" if vigente else "vencido"),
        titular=f"{colaborador.nombres} {colaborador.apellidos}",
        documento=f"{colaborador.tipo_documento.value} ****{doc[-4:]}",  # nunca el número completo en público
        curso=certificado.curso.nombre,
        horas=certificado.curso.horas,
        emitido_el=certificado.emitido_el,
        vence_el=certificado.vence_el,
        empresa=empresa.razon_social if empresa else None,
    )


# ======================= cumplimiento de la matriz =======================


async def cumplimiento(
    session: AsyncSession, empresa_id: uuid.UUID, colaborador_id: uuid.UUID | None, hoy: date
) -> list[s.CumplimientoItem]:
    contratos = select(Contrato).where(
        Contrato.empresa_id == empresa_id, Contrato.estado == EstadoContrato.VIGENTE
    )
    if colaborador_id:
        contratos = contratos.where(Contrato.colaborador_id == colaborador_id)
    vigentes = list(await session.scalars(contratos))
    if not vigentes:
        return []
    requisitos: dict[uuid.UUID, list[RequisitoFormacion]] = defaultdict(list)
    for r in await session.scalars(
        select(RequisitoFormacion).where(RequisitoFormacion.cargo_id.in_({c.cargo_id for c in vigentes}))
    ):
        requisitos[r.cargo_id].append(r)
    cargos = {
        c.id: c.nombre
        for c in await session.scalars(select(Cargo).where(Cargo.id.in_({c.cargo_id for c in vigentes})))
    }
    colaboradores = {
        c.id: c
        for c in await session.scalars(
            select(Colaborador).where(Colaborador.id.in_({c.colaborador_id for c in vigentes}))
        )
    }
    mejores: dict[tuple[uuid.UUID, uuid.UUID], Certificado] = {}
    for cert in await session.scalars(
        select(Certificado).where(
            Certificado.colaborador_id.in_(colaboradores), Certificado.revocado.is_(False)
        )
    ):
        clave = (cert.colaborador_id, cert.curso_id)
        actual = mejores.get(clave)
        if actual is None or (
            actual.vence_el is not None and (cert.vence_el is None or cert.vence_el > actual.vence_el)
        ):
            mejores[clave] = cert

    salida = []
    for contrato in vigentes:
        col = colaboradores[contrato.colaborador_id]
        ingreso = col.fecha_ingreso_empresa or contrato.fecha_inicio
        for r in requisitos.get(contrato.cargo_id, []):
            cert = mejores.get((col.id, r.curso_id))
            estado = reglas.semaforo(
                cert.vence_el if cert else None, cert is not None, ingreso, r.plazo_dias_ingreso, hoy
            )
            salida.append(
                s.CumplimientoItem(
                    colaborador_id=col.id,
                    colaborador_nombre=f"{col.apellidos} {col.nombres}",
                    cargo=cargos.get(contrato.cargo_id, ""),
                    curso_id=r.curso_id,
                    curso_nombre=r.curso.nombre,
                    categoria=r.curso.categoria,
                    estado=estado.value,
                    vence_el=cert.vence_el if cert else None,
                    fecha_limite=None if cert else ingreso + timedelta(days=r.plazo_dias_ingreso),
                )
            )
    orden = {"vencido": 0, "atrasado": 1, "por_vencer": 2, "pendiente": 3, "vigente": 4}
    return sorted(salida, key=lambda x: (orden[x.estado], x.colaborador_nombre))


async def pdf_certificado(
    session: AsyncSession, principal: Principal, certificado_id: uuid.UUID
) -> tuple[str, bytes]:
    certificado = await certificado_visible(session, principal, certificado_id)
    if certificado.revocado:
        raise ReglaNegocio("El certificado fue revocado")
    colaborador = await crud.obtener(session, Colaborador, certificado.colaborador_id, "Colaborador")
    empresa = await crud.obtener(session, Empresa, certificado.curso.empresa_id, "Empresa")
    codigo = certificado.codigo_verificacion
    contenido = pdf.generar(
        empresa=empresa.razon_social,
        nit=f"{empresa.nit}-{empresa.dv}",
        titular=f"{colaborador.nombres} {colaborador.apellidos}",
        documento=f"{colaborador.tipo_documento.value} {colaborador.numero_documento}",
        curso=certificado.curso.nombre,
        horas=certificado.curso.horas,
        emitido_el=certificado.emitido_el,
        vence_el=certificado.vence_el,
        puntaje=certificado.puntaje,
        codigo=codigo,
        url_verificacion=f"{get_settings().url_publica}/verificar/{codigo}",
    )
    return f"certificado-{codigo}.pdf", contenido


def puede_gestionar(principal: Principal) -> bool:
    return principal.tiene("formacion:gestionar", Alcance.EMPRESA)
