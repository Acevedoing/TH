import hashlib
import uuid
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AccesoSensible
from app.core.crypto import hash_busqueda
from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.organizacion.models import Empresa
from app.modules.personal import schemas
from app.modules.personal.alcance import con_filtro
from app.modules.personal.models import (
    Afiliacion,
    AutorizacionDatos,
    Colaborador,
    ColaboradorSensible,
    EntidadSS,
    PoliticaDatosVersion,
    TipoEntidadSS,
)
from app.shared import crud
from app.shared.paginacion import Pagina, ParamsPagina
from app.shared.types import ahora_utc

# ---------- colaboradores ----------


async def obtener_visible(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID,
    permiso: str = "colaboradores:leer",
) -> Colaborador:
    """Colaborador solo si está dentro del alcance del permiso (si no, 404 para no revelar su existencia)."""
    consulta = con_filtro(select(Colaborador).where(Colaborador.id == colaborador_id), principal, permiso)
    colaborador = await session.scalar(consulta)
    if colaborador is None:
        raise NoEncontrado("Colaborador no encontrado")
    return colaborador


async def listar(
    session: AsyncSession,
    principal: Principal,
    pagina: ParamsPagina,
    buscar: str | None,
    empresa_id: uuid.UUID | None,
    estado: str | None,
) -> Pagina[schemas.ColaboradorOut]:
    consulta = con_filtro(select(Colaborador), principal, "colaboradores:leer")
    if empresa_id:
        consulta = consulta.where(Colaborador.empresa_id == empresa_id)
    if estado:
        consulta = consulta.where(Colaborador.estado == estado)
    if buscar:
        texto = buscar.strip()
        patron = f"%{texto.lower()}%"
        consulta = consulta.where(
            or_(
                Colaborador.numero_documento_hash == hash_busqueda(texto),
                func.lower(Colaborador.nombres + " " + Colaborador.apellidos).like(patron),
            )
        )
    total = await session.scalar(select(func.count()).select_from(consulta.subquery()))
    filas = await session.scalars(
        consulta.order_by(Colaborador.apellidos, Colaborador.nombres)
        .offset(pagina.offset)
        .limit(pagina.tamano)
    )
    return Pagina(
        items=[schemas.ColaboradorOut.model_validate(c) for c in filas],
        total=total or 0,
        pagina=pagina.pagina,
        tamano=pagina.tamano,
    )


async def crear(session: AsyncSession, datos: schemas.ColaboradorCrear) -> Colaborador:
    await crud.obtener(session, Empresa, datos.empresa_id, "Empresa")
    hash_doc = hash_busqueda(datos.numero_documento)
    duplicado = await session.scalar(
        select(Colaborador.id).where(
            Colaborador.empresa_id == datos.empresa_id, Colaborador.numero_documento_hash == hash_doc
        )
    )
    if duplicado:
        raise Conflicto(
            "Ya existe un colaborador con ese número de documento", detalle={"id": str(duplicado)}
        )
    colaborador = Colaborador(**datos.model_dump(), numero_documento_hash=hash_doc)
    return await crud.guardar(session, colaborador, "Ya existe un colaborador con ese número de documento")


async def actualizar(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID,
    datos: schemas.ColaboradorActualizar,
) -> Colaborador:
    colaborador = await obtener_visible(session, principal, colaborador_id, "colaboradores:gestionar")
    crud.aplicar(colaborador, datos)
    await session.commit()
    return colaborador


# ---------- habeas data ----------


async def crear_politica(session: AsyncSession, datos: schemas.PoliticaIn) -> PoliticaDatosVersion:
    politica = PoliticaDatosVersion(
        numero_version=datos.numero_version,
        texto=datos.texto,
        hash=hashlib.sha256(datos.texto.encode("utf-8")).hexdigest(),
        vigente_desde=datos.vigente_desde,
    )
    return await crud.guardar(session, politica, "Ya existe esa versión de la política")


async def politica_vigente(session: AsyncSession, fecha: date | None = None) -> PoliticaDatosVersion | None:
    return await session.scalar(
        select(PoliticaDatosVersion)
        .where(PoliticaDatosVersion.vigente_desde <= (fecha or date.today()))
        .order_by(PoliticaDatosVersion.vigente_desde.desc())
        .limit(1)
    )


async def listar_politicas(session: AsyncSession) -> list[PoliticaDatosVersion]:
    return await crud.listar(session, PoliticaDatosVersion, orden=PoliticaDatosVersion.vigente_desde)


async def registrar_autorizacion(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, datos: schemas.AutorizacionIn
) -> AutorizacionDatos:
    es_titular = principal.colaborador_id == colaborador_id
    if not es_titular and not principal.tiene("colaboradores:gestionar", Alcance.EMPRESA):
        raise Prohibido("Solo el titular o Talento Humano pueden registrar la autorización")
    if es_titular and datos.canal != "web":
        raise ReglaNegocio("El titular registra su autorización por el canal web")
    await obtener_visible(session, principal, colaborador_id)
    vigente = await politica_vigente(session)
    if vigente is None or vigente.id != datos.politica_id:
        raise ReglaNegocio("La autorización debe otorgarse sobre la versión vigente de la política")
    autorizacion = AutorizacionDatos(
        colaborador_id=colaborador_id,
        politica_id=datos.politica_id,
        finalidades=datos.finalidades,
        incluye_sensibles=datos.incluye_sensibles,
        canal=datos.canal,
        otorgada_at=ahora_utc(),
        ip=session.info.get("ip"),
    )
    session.add(autorizacion)
    await session.commit()
    return autorizacion


async def listar_autorizaciones(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> list[AutorizacionDatos]:
    await obtener_visible(session, principal, colaborador_id)
    return await crud.listar(
        session,
        AutorizacionDatos,
        AutorizacionDatos.colaborador_id == colaborador_id,
        orden=AutorizacionDatos.otorgada_at,
    )


async def revocar_autorizacion(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, autorizacion_id: uuid.UUID
) -> AutorizacionDatos:
    if principal.colaborador_id != colaborador_id and not principal.tiene(
        "colaboradores:gestionar", Alcance.EMPRESA
    ):
        raise Prohibido("Solo el titular o Talento Humano pueden revocar la autorización")
    autorizacion = await crud.obtener(session, AutorizacionDatos, autorizacion_id, "Autorización")
    if autorizacion.colaborador_id != colaborador_id:
        raise NoEncontrado("Autorización no encontrada")
    if autorizacion.revocada_at is not None:
        raise Conflicto("La autorización ya fue revocada")
    autorizacion.revocada_at = ahora_utc()
    await session.commit()
    return autorizacion


async def _autorizacion_sensibles_vigente(session: AsyncSession, colaborador_id: uuid.UUID) -> bool:
    vigente = await politica_vigente(session)
    if vigente is None:
        return False
    return (
        await session.scalar(
            select(AutorizacionDatos.id).where(
                AutorizacionDatos.colaborador_id == colaborador_id,
                AutorizacionDatos.politica_id == vigente.id,
                AutorizacionDatos.incluye_sensibles.is_(True),
                AutorizacionDatos.revocada_at.is_(None),
            )
        )
        is not None
    )


# ---------- datos sensibles ----------


def _a_bool(valor: str | None) -> bool | None:
    return None if valor is None else valor == "true"


def _a_texto(valor: bool | None) -> str | None:
    return None if valor is None else ("true" if valor else "false")


async def leer_sensibles(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, finalidad: str
) -> schemas.SensiblesOut:
    await obtener_visible(session, principal, colaborador_id, "datos_sensibles:leer")
    sensible = await session.scalar(
        select(ColaboradorSensible).where(ColaboradorSensible.colaborador_id == colaborador_id)
    )
    # Cada consulta de datos sensibles queda registrada con su finalidad (principio de acceso restringido).
    session.add(
        AccesoSensible(
            usuario_id=principal.usuario_id,
            colaborador_id=colaborador_id,
            recurso="colaborador_sensible",
            finalidad=finalidad,
            ip=session.info.get("ip"),
        )
    )
    await session.commit()
    if sensible is None:
        return schemas.SensiblesOut(colaborador_id=colaborador_id)
    return schemas.SensiblesOut(
        colaborador_id=colaborador_id,
        grupo_sanguineo=sensible.grupo_sanguineo,
        tiene_discapacidad=_a_bool(sensible.tiene_discapacidad),
        tipo_discapacidad=sensible.tipo_discapacidad,
        etnia=sensible.etnia,
        victima_conflicto=_a_bool(sensible.victima_conflicto),
    )


async def guardar_sensibles(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, datos: schemas.SensiblesIn
) -> None:
    await obtener_visible(session, principal, colaborador_id, "datos_sensibles:gestionar")
    if not await _autorizacion_sensibles_vigente(session, colaborador_id):
        raise ReglaNegocio(
            "El colaborador no tiene autorización vigente para el tratamiento de datos sensibles (Ley 1581/2012)",
            codigo="sin_autorizacion_sensibles",
        )
    sensible = await session.scalar(
        select(ColaboradorSensible).where(ColaboradorSensible.colaborador_id == colaborador_id)
    ) or ColaboradorSensible(colaborador_id=colaborador_id)
    sensible.grupo_sanguineo = datos.grupo_sanguineo
    sensible.tiene_discapacidad = _a_texto(datos.tiene_discapacidad)
    sensible.tipo_discapacidad = datos.tipo_discapacidad
    sensible.etnia = datos.etnia
    sensible.victima_conflicto = _a_texto(datos.victima_conflicto)
    session.add(sensible)
    await session.commit()


# ---------- entidades y afiliaciones ----------


async def crear_entidad(session: AsyncSession, datos: schemas.EntidadSSIn) -> EntidadSS:
    return await crud.guardar(session, EntidadSS(**datos.model_dump(), activa=True), "La entidad ya existe")


async def listar_entidades(session: AsyncSession, tipo: TipoEntidadSS | None) -> list[EntidadSS]:
    filtros = [EntidadSS.tipo == tipo] if tipo else []
    return await crud.listar(session, EntidadSS, *filtros, orden=EntidadSS.nombre)


async def listar_afiliaciones(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> list[Afiliacion]:
    await obtener_visible(session, principal, colaborador_id)
    return await crud.listar(
        session, Afiliacion, Afiliacion.colaborador_id == colaborador_id, orden=Afiliacion.fecha_afiliacion
    )


async def registrar_afiliacion(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, datos: schemas.AfiliacionIn
) -> Afiliacion:
    """Registra una afiliación. Si hay otra vigente del mismo tipo, es un traslado: se cierra la anterior."""
    await obtener_visible(session, principal, colaborador_id, "colaboradores:gestionar")
    entidad = await crud.obtener(session, EntidadSS, datos.entidad_id, "Entidad")
    if entidad.tipo == TipoEntidadSS.ARL and datos.nivel_riesgo_arl is None:
        raise ReglaNegocio("La afiliación a ARL requiere el nivel de riesgo (I a V)")
    if entidad.tipo != TipoEntidadSS.ARL and datos.nivel_riesgo_arl is not None:
        raise ReglaNegocio("El nivel de riesgo solo aplica a la ARL")

    anterior = await session.scalar(
        select(Afiliacion).where(
            Afiliacion.colaborador_id == colaborador_id,
            Afiliacion.tipo == entidad.tipo,
            Afiliacion.fecha_retiro.is_(None),
        )
    )
    if anterior is not None:
        if datos.fecha_afiliacion <= anterior.fecha_afiliacion:
            raise ReglaNegocio("La nueva afiliación debe ser posterior a la vigente")
        anterior.fecha_retiro = datos.fecha_afiliacion - timedelta(days=1)

    afiliacion = Afiliacion(colaborador_id=colaborador_id, tipo=entidad.tipo, **datos.model_dump())
    session.add(afiliacion)
    await session.commit()
    return afiliacion
