import asyncio
import unicodedata
import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import almacenamiento
from app.core.audit import AccesoSensible
from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.documentos import schemas as s
from app.modules.documentos.models import Archivo, EstadoFirma, SolicitudFirma, TipoDocumento
from app.modules.organizacion.models import Empresa
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.personal.service import obtener_visible
from app.modules.tiempos.comun import nombres
from app.shared import crud
from app.shared.types import ahora_utc

MARCO_LEGAL = (
    "Firma electrónica simple: Ley 527 de 1999 y Decreto 2364 de 2012 (compilado en el Decreto 1074 de 2015). "
    "Identificación por sesión autenticada y nombre declarado; integridad por huella SHA-256 del documento."
)

# ======================= documentos =======================


async def listar_tipos(session: AsyncSession) -> list[TipoDocumento]:
    return await crud.listar(session, TipoDocumento, orden=TipoDocumento.nombre)


def _es_titular(principal: Principal, colaborador_id: uuid.UUID | None) -> bool:
    return colaborador_id is not None and principal.colaborador_id == colaborador_id


async def subir(
    session: AsyncSession,
    principal: Principal,
    *,
    contenido: bytes,
    nombre_original: str,
    tipo_documento_id: uuid.UUID,
    colaborador_id: uuid.UUID | None,
    empresa_id: uuid.UUID | None,
    entidad: str | None,
    entidad_id: uuid.UUID | None,
    vence_el: date | None,
    descripcion: str | None,
) -> Archivo:
    tipo = await crud.obtener(session, TipoDocumento, tipo_documento_id, "Tipo de documento")
    if colaborador_id:
        if _es_titular(principal, colaborador_id) and tipo.titular_puede_cargar:
            colaborador = await obtener_visible(session, principal, colaborador_id)
        else:
            colaborador = await obtener_visible(session, principal, colaborador_id, "colaboradores:gestionar")
            if tipo.es_sensible and not principal.tiene("datos_sensibles:gestionar"):
                raise Prohibido("Este tipo de documento contiene datos sensibles", codigo="sin_permiso")
        empresa_id = colaborador.empresa_id
    else:
        if not principal.tiene("colaboradores:gestionar", Alcance.EMPRESA):
            raise Prohibido("Solo Talento Humano carga documentos de la empresa", codigo="sin_permiso")
        if empresa_id is None:
            raise ReglaNegocio("Indique la empresa o el colaborador del documento")
        await crud.obtener(session, Empresa, empresa_id, "Empresa")
    if tipo.controla_vencimiento and vence_el is None:
        raise ReglaNegocio(f"'{tipo.nombre}' requiere fecha de vencimiento")

    try:
        guardado = await asyncio.to_thread(almacenamiento.guardar, contenido)
    except almacenamiento.ArchivoInvalido as exc:
        raise ReglaNegocio(str(exc), codigo="archivo_invalido") from exc

    archivo = Archivo(
        empresa_id=empresa_id,
        colaborador_id=colaborador_id,
        tipo_documento_id=tipo.id,
        tipo=tipo,
        entidad=entidad,
        entidad_id=entidad_id,
        nombre_original=nombre_original[:255],
        mime=guardado.mime,
        tamano=guardado.tamano,
        sha256=guardado.sha256,
        clave_almacenamiento=guardado.clave,
        es_sensible=tipo.es_sensible,
        vence_el=vence_el,
        descripcion=descripcion,
    )
    session.add(archivo)
    await session.commit()
    return archivo


async def _puede_ver(session: AsyncSession, principal: Principal, archivo: Archivo) -> bool:
    if await session.scalar(
        select(SolicitudFirma.id).where(
            SolicitudFirma.archivo_id == archivo.id,
            SolicitudFirma.colaborador_id == principal.colaborador_id,
            SolicitudFirma.estado != EstadoFirma.ANULADA,
        )
    ):
        return True  # quien debe firmar un documento siempre puede leerlo
    if archivo.colaborador_id is None:
        return principal.tiene("colaboradores:gestionar", Alcance.EMPRESA)
    if _es_titular(principal, archivo.colaborador_id):
        return True
    try:
        await obtener_visible(session, principal, archivo.colaborador_id)
    except (NoEncontrado, Prohibido):
        return False
    return not archivo.es_sensible or principal.tiene("datos_sensibles:leer")


async def listar(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID | None,
    empresa_id: uuid.UUID | None,
) -> list[Archivo]:
    if colaborador_id:
        if not _es_titular(principal, colaborador_id):
            await obtener_visible(session, principal, colaborador_id)
        consulta = select(Archivo).where(Archivo.colaborador_id == colaborador_id)
    else:
        if not principal.tiene("colaboradores:gestionar", Alcance.EMPRESA):
            raise Prohibido("Solo Talento Humano consulta los documentos de la empresa", codigo="sin_permiso")
        consulta = select(Archivo).where(Archivo.colaborador_id.is_(None))
        if empresa_id:
            consulta = consulta.where(Archivo.empresa_id == empresa_id)
    archivos = list(await session.scalars(consulta.order_by(Archivo.created_at.desc())))
    return [a for a in archivos if await _puede_ver(session, principal, a)]


async def contenido(
    session: AsyncSession, principal: Principal, archivo_id: uuid.UUID, finalidad: str | None
) -> tuple[Archivo, bytes]:
    archivo = await crud.obtener(session, Archivo, archivo_id, "Documento")
    if not await _puede_ver(session, principal, archivo):
        raise NoEncontrado("Documento no encontrado")
    titular = _es_titular(principal, archivo.colaborador_id)
    if archivo.es_sensible and not titular:
        if not finalidad or len(finalidad.strip()) < 5:
            raise ReglaNegocio(
                "Indique la finalidad de la consulta de un documento sensible", codigo="finalidad_requerida"
            )
        session.add(
            AccesoSensible(
                usuario_id=principal.usuario_id,
                colaborador_id=archivo.colaborador_id,
                recurso=f"documento:{archivo.tipo.codigo}",
                finalidad=finalidad.strip(),
                ip=session.info.get("ip"),
            )
        )
    # Trazabilidad de lectura: la primera apertura por el firmante queda registrada.
    pendientes = await session.scalars(
        select(SolicitudFirma).where(
            SolicitudFirma.archivo_id == archivo.id,
            SolicitudFirma.colaborador_id == principal.colaborador_id,
            SolicitudFirma.estado == EstadoFirma.PENDIENTE,
            SolicitudFirma.visto_at.is_(None),
        )
    )
    for p in pendientes:
        p.visto_at = ahora_utc()
    await session.commit()
    return archivo, await asyncio.to_thread(almacenamiento.leer, archivo.clave_almacenamiento)


async def eliminar(session: AsyncSession, principal: Principal, archivo_id: uuid.UUID) -> None:
    archivo = await crud.obtener(session, Archivo, archivo_id, "Documento")
    if archivo.colaborador_id:
        await obtener_visible(session, principal, archivo.colaborador_id, "colaboradores:gestionar")
    elif not principal.tiene("colaboradores:gestionar", Alcance.EMPRESA):
        raise Prohibido("Sin permiso para eliminar documentos de la empresa", codigo="sin_permiso")
    if await session.scalar(
        select(SolicitudFirma.id).where(
            SolicitudFirma.archivo_id == archivo.id, SolicitudFirma.estado == EstadoFirma.FIRMADA
        )
    ):
        raise ReglaNegocio("Un documento firmado no se puede eliminar: es evidencia de la firma")
    archivo.marcar_borrado(principal.usuario_id)
    await session.commit()


async def por_vencer(
    session: AsyncSession, empresa_id: uuid.UUID, dias: int, hoy: date
) -> list[s.PorVencerOut]:
    archivos = list(
        await session.scalars(
            select(Archivo)
            .where(
                Archivo.empresa_id == empresa_id,
                Archivo.vence_el.is_not(None),
                Archivo.vence_el <= hoy + timedelta(days=dias),
            )
            .order_by(Archivo.vence_el)
        )
    )
    mapa = await nombres(session, {a.colaborador_id for a in archivos if a.colaborador_id})
    return [
        s.PorVencerOut(
            archivo=s.ArchivoOut.model_validate(a),
            colaborador_nombre=mapa.get(a.colaborador_id),
            dias_para_vencer=(a.vence_el - hoy).days,
        )
        for a in archivos
    ]


# ======================= firma electrónica =======================


async def _salida_firmas(session: AsyncSession, firmas: list[SolicitudFirma]) -> list[s.SolicitudFirmaOut]:
    mapa = await nombres(session, {f.colaborador_id for f in firmas})
    salida = []
    for f in firmas:
        o = s.SolicitudFirmaOut.model_validate(f)
        o.colaborador_nombre = mapa.get(f.colaborador_id)
        o.archivo_nombre = f.archivo.nombre_original
        o.tipo_documento = f.archivo.tipo.nombre
        salida.append(o)
    return salida


async def solicitar_firmas(
    session: AsyncSession, principal: Principal, archivo_id: uuid.UUID, datos: s.SolicitarFirmaIn
) -> s.ResultadoSolicitud:
    archivo = await crud.obtener(session, Archivo, archivo_id, "Documento")
    if datos.vence_el and datos.vence_el < date.today():
        raise ReglaNegocio("La fecha límite de firma ya pasó")
    colaboradores = {
        c.id: c
        for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(datos.colaborador_ids)))
    }
    existentes = set(
        await session.scalars(
            select(SolicitudFirma.colaborador_id).where(
                SolicitudFirma.archivo_id == archivo.id,
                SolicitudFirma.estado.in_((EstadoFirma.PENDIENTE, EstadoFirma.FIRMADA)),
            )
        )
    )
    creadas, omitidos = [], []
    for cid in dict.fromkeys(datos.colaborador_ids):
        c = colaboradores.get(cid)
        if c is None or c.empresa_id != archivo.empresa_id:
            omitidos.append({"colaborador_id": str(cid), "motivo": "No pertenece a la empresa del documento"})
        elif c.estado != EstadoColaborador.ACTIVO:
            omitidos.append({"colaborador_id": str(cid), "motivo": "No está activo"})
        elif cid in existentes:
            omitidos.append(
                {"colaborador_id": str(cid), "motivo": "Ya tiene una firma pendiente o realizada"}
            )
        elif archivo.colaborador_id and archivo.colaborador_id != cid:
            omitidos.append(
                {"colaborador_id": str(cid), "motivo": "El documento pertenece a otro colaborador"}
            )
        else:
            firma = SolicitudFirma(
                archivo_id=archivo.id,
                archivo=archivo,
                colaborador_id=cid,
                hash_documento=archivo.sha256,
                mensaje=datos.mensaje,
                estado=EstadoFirma.PENDIENTE,
                solicitada_por=principal.usuario_id,
                vence_el=datos.vence_el,
            )
            session.add(firma)
            creadas.append(firma)
    await session.commit()
    return s.ResultadoSolicitud(creadas=await _salida_firmas(session, creadas), omitidos=omitidos)


async def firmas_de_archivo(session: AsyncSession, archivo_id: uuid.UUID) -> list[s.SolicitudFirmaOut]:
    await crud.obtener(session, Archivo, archivo_id, "Documento")
    firmas = list(
        await session.scalars(
            select(SolicitudFirma)
            .where(SolicitudFirma.archivo_id == archivo_id)
            .order_by(SolicitudFirma.created_at)
        )
    )
    return await _salida_firmas(session, firmas)


async def mis_firmas(session: AsyncSession, principal: Principal) -> list[s.SolicitudFirmaOut]:
    if principal.colaborador_id is None:
        return []
    firmas = list(
        await session.scalars(
            select(SolicitudFirma)
            .where(
                SolicitudFirma.colaborador_id == principal.colaborador_id,
                SolicitudFirma.estado != EstadoFirma.ANULADA,
            )
            .order_by(SolicitudFirma.created_at.desc())
        )
    )
    return await _salida_firmas(session, firmas)


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


async def _firma_propia_pendiente(
    session: AsyncSession, principal: Principal, firma_id: uuid.UUID
) -> SolicitudFirma:
    firma = await crud.obtener(session, SolicitudFirma, firma_id, "Solicitud de firma")
    if firma.colaborador_id != principal.colaborador_id:
        raise NoEncontrado("Solicitud de firma no encontrada")
    if firma.estado != EstadoFirma.PENDIENTE:
        raise ReglaNegocio(f"La solicitud ya está {firma.estado.value}")
    if firma.vence_el and firma.vence_el < date.today():
        raise ReglaNegocio("Venció el plazo para firmar este documento")
    return firma


async def firmar(
    session: AsyncSession,
    principal: Principal,
    firma_id: uuid.UUID,
    datos: s.FirmarIn,
    ip: str | None,
    user_agent: str | None,
) -> s.SolicitudFirmaOut:
    firma = await _firma_propia_pendiente(session, principal, firma_id)
    if not datos.acepto:
        raise ReglaNegocio("Debe aceptar el contenido del documento para firmarlo")
    if firma.visto_at is None:
        raise ReglaNegocio("Debe abrir y leer el documento antes de firmarlo", codigo="documento_no_leido")
    colaborador = await crud.obtener(session, Colaborador, firma.colaborador_id, "Colaborador")
    if _normalizar(datos.nombre_declarado) != _normalizar(f"{colaborador.nombres} {colaborador.apellidos}"):
        raise ReglaNegocio("El nombre escrito no coincide con el del firmante", codigo="nombre_no_coincide")
    actual = almacenamiento.sha256(
        await asyncio.to_thread(almacenamiento.leer, firma.archivo.clave_almacenamiento)
    )
    if actual != firma.hash_documento:
        raise Conflicto("El documento cambió después de enviarse a firma", codigo="documento_alterado")

    firma.estado = EstadoFirma.FIRMADA
    firma.firmado_at = ahora_utc()
    firma.firmado_por_usuario = principal.usuario_id
    firma.nombre_declarado = datos.nombre_declarado.strip()
    firma.firma_imagen = datos.firma_imagen
    firma.ip = ip
    firma.user_agent = (user_agent or "")[:255] or None
    await session.commit()
    return (await _salida_firmas(session, [firma]))[0]


async def rechazar(
    session: AsyncSession, principal: Principal, firma_id: uuid.UUID, motivo: str
) -> s.SolicitudFirmaOut:
    firma = await _firma_propia_pendiente(session, principal, firma_id)
    firma.estado = EstadoFirma.RECHAZADA
    firma.motivo_rechazo = motivo
    await session.commit()
    return (await _salida_firmas(session, [firma]))[0]


async def anular_firma(session: AsyncSession, firma_id: uuid.UUID) -> s.SolicitudFirmaOut:
    firma = await crud.obtener(session, SolicitudFirma, firma_id, "Solicitud de firma")
    if firma.estado != EstadoFirma.PENDIENTE:
        raise ReglaNegocio("Solo se anulan solicitudes pendientes; una firma realizada es evidencia")
    firma.estado = EstadoFirma.ANULADA
    await session.commit()
    return (await _salida_firmas(session, [firma]))[0]


async def constancia(session: AsyncSession, principal: Principal, firma_id: uuid.UUID) -> s.Constancia:
    firma = await crud.obtener(session, SolicitudFirma, firma_id, "Solicitud de firma")
    if firma.colaborador_id != principal.colaborador_id and not principal.tiene(
        "colaboradores:gestionar", Alcance.EMPRESA
    ):
        raise NoEncontrado("Solicitud de firma no encontrada")
    colaborador = await crud.obtener(session, Colaborador, firma.colaborador_id, "Colaborador")
    actual = almacenamiento.sha256(
        await asyncio.to_thread(almacenamiento.leer, firma.archivo.clave_almacenamiento)
    )
    return s.Constancia(
        solicitud_id=firma.id,
        estado=firma.estado,
        documento={
            "id": str(firma.archivo.id),
            "nombre": firma.archivo.nombre_original,
            "tipo": firma.archivo.tipo.nombre,
        },
        firmante={
            "nombre": f"{colaborador.nombres} {colaborador.apellidos}",
            "documento": f"{colaborador.tipo_documento.value} {colaborador.numero_documento}",
        },
        solicitada_at=firma.created_at,
        visto_at=firma.visto_at,
        firmado_at=firma.firmado_at,
        nombre_declarado=firma.nombre_declarado,
        ip=firma.ip,
        user_agent=firma.user_agent,
        hash_al_solicitar=firma.hash_documento,
        hash_actual=actual,
        integro=actual == firma.hash_documento,
        firma_imagen=firma.firma_imagen,
        marco_legal=MARCO_LEGAL,
    )
