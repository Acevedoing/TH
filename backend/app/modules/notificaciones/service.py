"""Generación de notificaciones (lo que corre el worker) y su consulta por cada usuario."""

import logging
import uuid
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NoEncontrado
from app.core.rbac import Principal
from app.modules.notificaciones import schemas as s
from app.modules.notificaciones.models import EjecucionAlertas, Notificacion, Severidad
from app.modules.notificaciones.recolectores import RECOLECTORES, Alerta
from app.modules.organizacion.models import Empresa
from app.modules.seguridad.models import Usuario
from app.modules.seguridad.service import construir_principal
from app.shared import crud
from app.shared.types import ahora_utc

log = logging.getLogger("alertas")

# Envía un correo: (destinatario, asunto, cuerpo de texto).
Enviar = Callable[[str, str, str], Awaitable[None]]


async def _usuarios(session: AsyncSession) -> list[tuple[Usuario, Principal]]:
    usuarios = await session.scalars(
        select(Usuario).where(Usuario.activo.is_(True), Usuario.deleted_at.is_(None))
    )
    return [(u, construir_principal(u)) for u in usuarios]


def _destinatarios(alerta: Alerta, usuarios: list[tuple[Usuario, Principal]]) -> set[uuid.UUID]:
    ids = set()
    for usuario, principal in usuarios:
        if alerta.permiso and principal.tiene(*alerta.permiso):
            ids.add(usuario.id)
        elif usuario.colaborador_id and usuario.colaborador_id in alerta.colaboradores:
            ids.add(usuario.id)
    return ids


async def recolectar(session: AsyncSession, hoy: date) -> tuple[list[Alerta], dict[str, str]]:
    """Corre todos los recolectores en todas las empresas. Un recolector que falla no detiene a los demás."""
    alertas: list[Alerta] = []
    errores: dict[str, str] = {}
    empresas = list(await session.scalars(select(Empresa.id).where(Empresa.deleted_at.is_(None))))
    for nombre, recolector in RECOLECTORES.items():
        for empresa_id in empresas:
            try:
                alertas += await recolector(session, empresa_id, hoy)
            except Exception as exc:  # noqa: BLE001 — se registra y se sigue con el siguiente
                log.exception("Falló el recolector %s", nombre)
                errores[nombre] = f"{type(exc).__name__}: {exc}"
                await session.rollback()
    return alertas, errores


async def generar(session: AsyncSession, hoy: date) -> s.ResumenGeneracion:
    """Crea las notificaciones nuevas. Es idempotente: una misma alerta no se repite al mismo usuario."""
    alertas, errores = await recolectar(session, hoy)
    usuarios = await _usuarios(session)
    candidatas: dict[tuple[uuid.UUID, str], Alerta] = {}
    for alerta in alertas:
        for usuario_id in _destinatarios(alerta, usuarios):
            candidatas.setdefault((usuario_id, alerta.clave), alerta)
    existentes: set[tuple[uuid.UUID, str]] = set()
    claves = list({c for _, c in candidatas})
    for i in range(0, len(claves), 500):
        existentes |= set(
            (
                await session.execute(
                    select(Notificacion.usuario_id, Notificacion.clave).where(
                        Notificacion.clave.in_(claves[i : i + 500])
                    )
                )
            ).all()
        )
    nuevas = Counter()
    for (usuario_id, clave), a in candidatas.items():
        if (usuario_id, clave) in existentes:
            continue
        session.add(
            Notificacion(
                usuario_id=usuario_id,
                empresa_id=a.empresa_id,
                tipo=a.tipo,
                clave=clave,
                severidad=a.severidad,
                titulo=a.titulo[:200],
                mensaje=a.mensaje,
                enlace=a.enlace,
                fecha_ref=a.fecha_ref,
            )
        )
        nuevas[a.tipo] += 1
    await session.commit()
    return s.ResumenGeneracion(
        alertas=len(alertas), creadas=sum(nuevas.values()), por_tipo=dict(nuevas), errores=errores
    )


async def enviar_correos(session: AsyncSession, enviar: Enviar) -> int:
    """Un resumen por usuario con sus notificaciones de aviso o urgentes aún no enviadas."""
    pendientes = list(
        await session.scalars(
            select(Notificacion)
            .where(
                Notificacion.correo_enviado_at.is_(None),
                Notificacion.leida_at.is_(None),
                Notificacion.severidad != Severidad.INFO,
            )
            .order_by(Notificacion.severidad.desc(), Notificacion.created_at)
        )
    )
    por_usuario: dict[uuid.UUID, list[Notificacion]] = defaultdict(list)
    for n in pendientes:
        por_usuario[n.usuario_id].append(n)
    if not por_usuario:
        return 0
    correos = dict(
        (await session.execute(select(Usuario.id, Usuario.email).where(Usuario.id.in_(por_usuario)))).all()
    )
    base = get_settings().url_publica.rstrip("/")
    enviados = 0
    for usuario_id, lista in por_usuario.items():
        urgentes = sum(n.severidad == Severidad.URGENTE for n in lista)
        asunto = f"Talento Humano: {len(lista)} alertas" + (f" ({urgentes} urgentes)" if urgentes else "")
        lineas = [
            f"{'[URGENTE] ' if n.severidad == Severidad.URGENTE else ''}{n.titulo}\n  {n.mensaje}"
            + (f"\n  {base}{n.enlace}" if n.enlace else "")
            for n in lista
        ]
        cuerpo = "Tiene alertas pendientes en la plataforma de Talento Humano:\n\n" + "\n\n".join(lineas)
        try:
            await enviar(correos[usuario_id], asunto, cuerpo)
        except Exception:  # noqa: BLE001 — se reintenta en la próxima corrida
            log.exception("No se pudo enviar el correo de alertas a %s", usuario_id)
            continue
        ahora = ahora_utc()
        for n in lista:
            n.correo_enviado_at = ahora
        enviados += 1
        await session.commit()
    return enviados


async def ejecutar(session: AsyncSession, hoy: date, origen: str, enviar: Enviar | None) -> EjecucionAlertas:
    """Una corrida completa con su bitácora: generar y, si hay correo configurado, enviar el resumen."""
    ejecucion = EjecucionAlertas(origen=origen)
    session.add(ejecucion)
    await session.commit()
    try:
        resumen = await generar(session, hoy)
        ejecucion.creadas = resumen.creadas
        ejecucion.detalle = resumen.model_dump()
        if enviar is not None:
            ejecucion.correos = await enviar_correos(session, enviar)
    except Exception as exc:  # noqa: BLE001
        log.exception("Falló la corrida de alertas")
        await session.rollback()
        ejecucion = await session.get(EjecucionAlertas, ejecucion.id)
        ejecucion.error = f"{type(exc).__name__}: {exc}"
    ejecucion.terminada_at = ahora_utc()
    await session.commit()
    return ejecucion


# ======================= consulta del usuario =======================


async def mias(session: AsyncSession, principal: Principal, solo_no_leidas: bool, limite: int) -> s.Bandeja:
    consulta = select(Notificacion).where(Notificacion.usuario_id == principal.usuario_id)
    if solo_no_leidas:
        consulta = consulta.where(Notificacion.leida_at.is_(None))
    items = list(
        await session.scalars(
            consulta.order_by(Notificacion.leida_at.is_not(None), Notificacion.created_at.desc()).limit(
                limite
            )
        )
    )
    no_leidas = await session.scalar(
        select(func.count()).where(
            Notificacion.usuario_id == principal.usuario_id, Notificacion.leida_at.is_(None)
        )
    )
    return s.Bandeja(no_leidas=no_leidas or 0, items=[s.NotificacionOut.model_validate(n) for n in items])


async def marcar_leida(session: AsyncSession, principal: Principal, notificacion_id: uuid.UUID) -> None:
    n = await crud.obtener(session, Notificacion, notificacion_id, "Notificación")
    if n.usuario_id != principal.usuario_id:
        # No revelar que existe una notificación de otra persona.
        raise NoEncontrado("Notificación no encontrada")
    if n.leida_at is None:
        n.leida_at = ahora_utc()
        await session.commit()


async def leer_todas(session: AsyncSession, principal: Principal) -> int:
    resultado = await session.execute(
        update(Notificacion)
        .where(Notificacion.usuario_id == principal.usuario_id, Notificacion.leida_at.is_(None))
        .values(leida_at=ahora_utc())
    )
    await session.commit()
    return resultado.rowcount or 0


async def ejecuciones(session: AsyncSession, limite: int = 20) -> list[EjecucionAlertas]:
    return list(
        await session.scalars(
            select(EjecucionAlertas).order_by(EjecucionAlertas.iniciada_at.desc()).limit(limite)
        )
    )
