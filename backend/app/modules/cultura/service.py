"""Valores, reconocimientos entre compañeros, comunicados con lectura y aniversarios laborales."""

import uuid
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.cultura import schemas as s
from app.modules.cultura.models import Aplauso, Comunicado, LecturaComunicado, Reconocimiento, ValorEmpresa
from app.modules.organizacion.models import Cargo
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.personas.service import empresa_del_usuario
from app.shared import crud
from app.shared.types import ahora_utc


def _nombre(c: Colaborador) -> str:
    return f"{c.nombres} {c.apellidos}"


async def _yo(session: AsyncSession, principal: Principal) -> Colaborador:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador", codigo="sin_colaborador")
    return await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")


async def _nombres(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    return {
        c.id: _nombre(c) for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(ids)))
    }


# ---------- valores ----------


async def listar_valores(session: AsyncSession, empresa_id: uuid.UUID) -> list[ValorEmpresa]:
    consulta = select(ValorEmpresa).where(
        ValorEmpresa.empresa_id == empresa_id, ValorEmpresa.deleted_at.is_(None)
    )
    return list(await session.scalars(consulta.order_by(ValorEmpresa.orden, ValorEmpresa.nombre)))


async def crear_valor(session: AsyncSession, datos: s.ValorIn) -> ValorEmpresa:
    return await crud.guardar(session, ValorEmpresa(**datos.model_dump()), "Valor duplicado")


async def retirar_valor(session: AsyncSession, valor_id: uuid.UUID) -> None:
    valor = await crud.obtener(session, ValorEmpresa, valor_id, "Valor")
    valor.deleted_at = ahora_utc()  # los reconocimientos anteriores lo conservan
    await session.commit()


# ---------- reconocimientos ----------


async def _salida_reconocimientos(
    session: AsyncSession, principal: Principal, registros: list[Reconocimiento]
) -> list[s.ReconocimientoOut]:
    ids = [r.id for r in registros]
    nombres = await _nombres(session, {r.de_id for r in registros} | {r.para_id for r in registros})
    valores = {v.id: v.nombre for v in await session.scalars(select(ValorEmpresa).where(ValorEmpresa.id.in_({r.valor_id for r in registros if r.valor_id})))}  # fmt: skip
    conteo = dict(
        (await session.execute(
            select(Aplauso.reconocimiento_id, func.count()).where(Aplauso.reconocimiento_id.in_(ids)).group_by(Aplauso.reconocimiento_id)
        )).all()
    ) if ids else {}  # fmt: skip
    mios = set(
        await session.scalars(
            select(Aplauso.reconocimiento_id).where(
                Aplauso.reconocimiento_id.in_(ids), Aplauso.colaborador_id == principal.colaborador_id
            )
        )
    ) if ids and principal.colaborador_id else set()  # fmt: skip
    return [
        s.ReconocimientoOut(
            id=r.id,
            de_id=r.de_id,
            de_nombre=nombres.get(r.de_id, ""),
            para_id=r.para_id,
            para_nombre=nombres.get(r.para_id, ""),
            valor=valores.get(r.valor_id) if r.valor_id else None,
            mensaje=r.mensaje,
            fecha=r.fecha,
            aplausos=conteo.get(r.id, 0),
            aplaudido=r.id in mios,
            oculto=r.oculto,
        )
        for r in registros
    ]


async def listar_reconocimientos(
    session: AsyncSession,
    principal: Principal,
    empresa_id: uuid.UUID | None,
    para_id: uuid.UUID | None,
    limite: int,
) -> list[s.ReconocimientoOut]:
    empresa = await empresa_del_usuario(session, principal, empresa_id)
    consulta = select(Reconocimiento).where(Reconocimiento.empresa_id == empresa)
    if not principal.tiene("cultura:gestionar", Alcance.EMPRESA):
        consulta = consulta.where(Reconocimiento.oculto.is_(False))
    if para_id:
        consulta = consulta.where(Reconocimiento.para_id == para_id)
    registros = list(await session.scalars(consulta.order_by(Reconocimiento.fecha.desc(), Reconocimiento.created_at.desc()).limit(limite)))  # fmt: skip
    return await _salida_reconocimientos(session, principal, registros)


async def reconocer(
    session: AsyncSession, principal: Principal, datos: s.ReconocimientoIn, hoy: date
) -> s.ReconocimientoOut:
    yo = await _yo(session, principal)
    if datos.para_id == yo.id:
        raise ReglaNegocio("No puede reconocerse a sí mismo")
    para = await crud.obtener(session, Colaborador, datos.para_id, "Colaborador")
    if para.empresa_id != yo.empresa_id or para.estado != EstadoColaborador.ACTIVO:
        raise ReglaNegocio("Solo puede reconocer a compañeros activos de su empresa")
    if datos.valor_id:
        valor = await crud.obtener(session, ValorEmpresa, datos.valor_id, "Valor")
        if valor.empresa_id != yo.empresa_id:
            raise ReglaNegocio("El valor pertenece a otra empresa")
    registro = Reconocimiento(empresa_id=yo.empresa_id, de_id=yo.id, fecha=hoy, **datos.model_dump())
    session.add(registro)
    await session.commit()
    return (await _salida_reconocimientos(session, principal, [registro]))[0]


async def aplaudir(session: AsyncSession, principal: Principal, reconocimiento_id: uuid.UUID) -> s.Aplausos:
    """Alterna el aplauso del usuario sobre un reconocimiento visible de su empresa."""
    yo = await _yo(session, principal)
    r = await crud.obtener(session, Reconocimiento, reconocimiento_id, "Reconocimiento")
    if r.empresa_id != yo.empresa_id or r.oculto:
        raise NoEncontrado("Reconocimiento no encontrado")
    existente = await session.scalar(
        select(Aplauso).where(Aplauso.reconocimiento_id == r.id, Aplauso.colaborador_id == yo.id)
    )
    if existente:
        await session.delete(existente)
    else:
        session.add(Aplauso(reconocimiento_id=r.id, colaborador_id=yo.id))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
    total = await session.scalar(select(func.count()).where(Aplauso.reconocimiento_id == r.id)) or 0
    return s.Aplausos(aplausos=total, aplaudido=existente is None)


async def ocultar(session: AsyncSession, reconocimiento_id: uuid.UUID, datos: s.OcultarIn) -> None:
    r = await crud.obtener(session, Reconocimiento, reconocimiento_id, "Reconocimiento")
    r.oculto, r.motivo_oculto = True, datos.motivo
    await session.commit()


async def resumen_reconocimientos(
    session: AsyncSession, empresa_id: uuid.UUID, desde: date, hasta: date
) -> s.ResumenReconocimientos:
    registros = list(
        await session.scalars(
            select(Reconocimiento).where(
                Reconocimiento.empresa_id == empresa_id,
                Reconocimiento.oculto.is_(False),
                Reconocimiento.fecha.between(desde, hasta),
            )
        )
    )
    valores = {v.id: v.nombre for v in await session.scalars(select(ValorEmpresa).where(ValorEmpresa.empresa_id == empresa_id))}  # fmt: skip
    return s.ResumenReconocimientos(
        total=len(registros),
        personas_reconocidas=len({r.para_id for r in registros}),
        personas_que_reconocen=len({r.de_id for r in registros}),
        por_valor=dict(
            Counter(
                valores.get(r.valor_id, "Sin valor") if r.valor_id else "Sin valor" for r in registros
            ).most_common()
        ),  # fmt: skip
    )


# ---------- comunicados ----------


def _audiencia(c: Comunicado):
    """Colaboradores activos con contrato vigente en el área / sede del comunicado."""
    condiciones = [Contrato.colaborador_id == Colaborador.id, Contrato.estado == EstadoContrato.VIGENTE]
    if c.area_id:
        condiciones.append(Contrato.area_id == c.area_id)
    if c.sede_id:
        condiciones.append(Contrato.sede_id == c.sede_id)
    return (
        select(Colaborador.id)
        .join(Contrato, and_(*condiciones))
        .where(
            Colaborador.empresa_id == c.empresa_id,
            Colaborador.deleted_at.is_(None),
            Colaborador.estado == EstadoColaborador.ACTIVO,
        )
        .distinct()
    )


def _vigente(hoy: date):
    return and_(
        Comunicado.deleted_at.is_(None),
        Comunicado.publicado_el <= hoy,
        (Comunicado.vence_el.is_(None)) | (Comunicado.vence_el >= hoy),
    )


async def crear_comunicado(
    session: AsyncSession, principal: Principal, datos: s.ComunicadoIn, hoy: date
) -> Comunicado:
    valores = datos.model_dump()
    valores["publicado_el"] = datos.publicado_el or hoy
    c = Comunicado(**valores, autor_usuario_id=principal.usuario_id)
    return await crud.guardar(session, c, "Comunicado duplicado")


async def listar_gestion(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.ComunicadoOut]:
    salida = []
    for c in await session.scalars(
        select(Comunicado)
        .where(Comunicado.empresa_id == empresa_id, Comunicado.deleted_at.is_(None))
        .order_by(Comunicado.publicado_el.desc())
    ):
        audiencia = set(await session.scalars(_audiencia(c)))
        lecturas = list(
            await session.scalars(select(LecturaComunicado).where(LecturaComunicado.comunicado_id == c.id))
        )
        o = s.ComunicadoOut.model_validate(c)
        o.audiencia = len(audiencia)
        o.leidos = sum(1 for x in lecturas if x.colaborador_id in audiencia)
        o.confirmados = sum(1 for x in lecturas if x.colaborador_id in audiencia and x.confirmado_at)
        salida.append(o)
    return salida


async def pendientes_lectura(session: AsyncSession, comunicado_id: uuid.UUID) -> list[s.PendienteLectura]:
    c = await crud.obtener(session, Comunicado, comunicado_id, "Comunicado")
    lecturas = {x.colaborador_id: x for x in await session.scalars(select(LecturaComunicado).where(LecturaComunicado.comunicado_id == c.id))}  # fmt: skip
    salida = []
    for p in await session.scalars(
        select(Colaborador).where(Colaborador.id.in_(_audiencia(c))).order_by(Colaborador.nombres)
    ):
        lectura = lecturas.get(p.id)
        if lectura is None or (c.requiere_confirmacion and lectura.confirmado_at is None):
            salida.append(
                s.PendienteLectura(colaborador_id=p.id, nombre=_nombre(p), leido=lectura is not None)
            )
    return salida


async def retirar_comunicado(session: AsyncSession, comunicado_id: uuid.UUID) -> None:
    c = await crud.obtener(session, Comunicado, comunicado_id, "Comunicado")
    c.deleted_at = ahora_utc()
    await session.commit()


async def mis_comunicados(session: AsyncSession, principal: Principal, hoy: date) -> list[s.ComunicadoOut]:
    if principal.colaborador_id is None:
        return []
    yo = await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")
    salida = []
    for c in await session.scalars(
        select(Comunicado)
        .where(Comunicado.empresa_id == yo.empresa_id, _vigente(hoy))
        .order_by(Comunicado.fijado.desc(), Comunicado.publicado_el.desc())
    ):
        if yo.id not in set(await session.scalars(_audiencia(c))):
            continue
        lectura = await session.scalar(
            select(LecturaComunicado).where(
                LecturaComunicado.comunicado_id == c.id, LecturaComunicado.colaborador_id == yo.id
            )
        )
        o = s.ComunicadoOut.model_validate(c)
        o.leido_at = lectura.leido_at if lectura else None
        o.confirmado_at = lectura.confirmado_at if lectura else None
        salida.append(o)
    return salida


async def _comunicado_para_mi(
    session: AsyncSession, principal: Principal, comunicado_id: uuid.UUID, hoy: date
) -> Comunicado:
    for c in await mis_comunicados(session, principal, hoy):
        if c.id == comunicado_id:
            return await crud.obtener(session, Comunicado, comunicado_id, "Comunicado")
    raise NoEncontrado("Comunicado no encontrado")


async def leer(
    session: AsyncSession, principal: Principal, comunicado_id: uuid.UUID, hoy: date, confirmar: bool
) -> s.ComunicadoOut:
    c = await _comunicado_para_mi(session, principal, comunicado_id, hoy)
    if confirmar and not c.requiere_confirmacion:
        raise ReglaNegocio("Este comunicado no requiere confirmación")
    # Abrir el comunicado y pulsar «Leí y entendí» pueden llegar a la vez: si otra petición creó la
    # lectura primero, la restricción única lo detecta y se reintenta sobre la que ya existe.
    for intento in range(2):
        lectura = await session.scalar(
            select(LecturaComunicado).where(
                LecturaComunicado.comunicado_id == comunicado_id,
                LecturaComunicado.colaborador_id == principal.colaborador_id,
            )
        )
        ahora = ahora_utc()
        if lectura is None:
            lectura = LecturaComunicado(
                comunicado_id=comunicado_id, colaborador_id=principal.colaborador_id, leido_at=ahora
            )
            session.add(lectura)
        if confirmar and lectura.confirmado_at is None:
            lectura.confirmado_at = ahora
        try:
            await session.commit()
            break
        except IntegrityError:
            await session.rollback()
            if intento:
                raise
    c = await crud.obtener(session, Comunicado, comunicado_id, "Comunicado")
    o = s.ComunicadoOut.model_validate(c)
    o.leido_at, o.confirmado_at = lectura.leido_at, lectura.confirmado_at
    return o


# ---------- celebraciones ----------


async def celebraciones(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None, hoy: date, dias: int
) -> list[s.Celebracion]:
    """Aniversarios laborales próximos. Los cumpleaños no se publican: requieren autorización del titular."""
    empresa = await empresa_del_usuario(session, principal, empresa_id)
    hasta = hoy + timedelta(days=dias)
    salida = []
    filas = await session.execute(
        select(Colaborador, Cargo.nombre)
        .join(
            Contrato,
            (Contrato.colaborador_id == Colaborador.id) & (Contrato.estado == EstadoContrato.VIGENTE),
        )
        .join(Cargo, Cargo.id == Contrato.cargo_id)
        .where(
            Colaborador.empresa_id == empresa,
            Colaborador.deleted_at.is_(None),
            Colaborador.estado == EstadoColaborador.ACTIVO,
            Colaborador.fecha_ingreso_empresa.is_not(None),
        )
    )
    for c, cargo in filas:
        ingreso = c.fecha_ingreso_empresa
        for anio in (hoy.year, hoy.year + 1):
            try:
                fecha = ingreso.replace(year=anio)
            except ValueError:  # 29 de febrero
                fecha = date(anio, 3, 1)
            anios = anio - ingreso.year
            if hoy <= fecha <= hasta and anios >= 1:
                salida.append(
                    s.Celebracion(
                        colaborador_id=c.id, nombre=_nombre(c), cargo=cargo, fecha=fecha, anios=anios
                    )
                )
    return sorted(salida, key=lambda x: x.fecha)
