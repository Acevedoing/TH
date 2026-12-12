"""Selección: vacantes, portal público de empleo, embudo de candidatos y conversión en colaborador."""

import secrets
import uuid
from collections import Counter, defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import almacenamiento
from app.core.config import get_settings
from app.core.crypto import hash_busqueda
from app.core.errors import Conflicto, DemasiadasSolicitudes, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.contratos import schemas as contratos_schemas
from app.modules.contratos import service as contratos
from app.modules.documentos.models import Archivo, TipoDocumento
from app.modules.organizacion.models import Area, Cargo, Empresa, Sede
from app.modules.personal import schemas as personal_schemas
from app.modules.personal.models import Colaborador
from app.modules.personal.service import politica_vigente
from app.modules.seleccion import schemas as s
from app.modules.seleccion.models import (
    Candidato,
    EstadoPostulacion,
    EstadoVacante,
    NotaPostulacion,
    Postulacion,
    Vacante,
)
from app.reglas_legales.formacion import ALFABETO_CODIGO, sumar_meses
from app.shared import crud
from app.shared.types import ahora_utc

FINALES = {EstadoPostulacion.CONTRATADA, EstadoPostulacion.DESCARTADA, EstadoPostulacion.RETIRADA}
MESES_FUTURAS = 24  # quien autoriza conservar su hoja de vida para otras vacantes
TIPOS_CONTRATO = {
    "indefinido": "Término indefinido", "fijo": "Término fijo", "obra_labor": "Obra o labor",
    "aprendizaje": "Aprendizaje SENA", "practica_laboral": "Práctica laboral", "ocasional": "Ocasional",
}  # fmt: skip
MODALIDADES = {"presencial": "Presencial", "remoto": "Remoto", "teletrabajo": "Teletrabajo",
               "trabajo_en_casa": "Trabajo en casa", "hibrido": "Híbrido"}  # fmt: skip


def _gestiona(principal: Principal) -> bool:
    return principal.tiene("seleccion:gestionar", Alcance.EMPRESA)


def _pesos(valor) -> str:
    return f"${int(valor):,}".replace(",", ".")


# ---------- vacantes ----------


async def _validar_organizacion(session: AsyncSession, empresa_id: uuid.UUID, v: Vacante) -> None:
    for modelo, campo, nombre in (
        (Cargo, "cargo_id", "Cargo"),
        (Area, "area_id", "Área"),
        (Sede, "sede_id", "Sede"),
    ):
        ref = getattr(v, campo)
        if ref and (await crud.obtener(session, modelo, ref, nombre)).empresa_id != empresa_id:
            raise ReglaNegocio(f"{nombre} pertenece a otra empresa")
    if (
        v.responsable_id
        and (await crud.obtener(session, Colaborador, v.responsable_id, "Responsable")).empresa_id
        != empresa_id
    ):
        raise ReglaNegocio("El responsable pertenece a otra empresa")


async def _salida_vacantes(session: AsyncSession, vacantes: list[Vacante], hoy: date) -> list[s.VacanteOut]:
    ids = [v.id for v in vacantes]
    embudos: dict[uuid.UUID, Counter] = defaultdict(Counter)
    if ids:
        for vacante_id, estado, n in await session.execute(
            select(Postulacion.vacante_id, Postulacion.estado, func.count()).where(Postulacion.vacante_id.in_(ids))
            .group_by(Postulacion.vacante_id, Postulacion.estado)
        ):  # fmt: skip
            embudos[vacante_id][estado.value] = n
    cargos = {c.id: c.nombre for c in await session.scalars(select(Cargo).where(Cargo.id.in_({v.cargo_id for v in vacantes})))} if vacantes else {}  # fmt: skip
    responsables = {c.id: f"{c.nombres} {c.apellidos}" for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_({v.responsable_id for v in vacantes if v.responsable_id})))} if vacantes else {}  # fmt: skip
    salida = []
    for v in vacantes:
        o = s.VacanteOut.model_validate(v)
        o.cargo = cargos.get(v.cargo_id, "")
        o.responsable = responsables.get(v.responsable_id) if v.responsable_id else None
        o.embudo = dict(embudos[v.id])
        o.dias_abierta = (
            (hoy - v.publicada_el).days if v.publicada_el and v.estado == EstadoVacante.PUBLICADA else None
        )
        salida.append(o)
    return salida


async def _vacante_visible(session: AsyncSession, principal: Principal, vacante_id: uuid.UUID) -> Vacante:
    v = await session.get(Vacante, vacante_id)
    if v is None or v.deleted_at is not None:
        raise NoEncontrado("Vacante no encontrada")
    if _gestiona(principal):
        return v
    if (
        principal.tiene("seleccion:evaluar")
        and principal.colaborador_id
        and v.responsable_id == principal.colaborador_id
    ):
        return v
    raise NoEncontrado("Vacante no encontrada")


async def listar_vacantes(
    session: AsyncSession,
    principal: Principal,
    empresa_id: uuid.UUID,
    estado: EstadoVacante | None,
    hoy: date,
) -> list[s.VacanteOut]:
    consulta = select(Vacante).where(Vacante.empresa_id == empresa_id, Vacante.deleted_at.is_(None))
    if not _gestiona(principal):
        if not principal.colaborador_id:
            return []
        consulta = consulta.where(Vacante.responsable_id == principal.colaborador_id)
    if estado:
        consulta = consulta.where(Vacante.estado == estado)
    vacantes = list(await session.scalars(consulta.order_by(Vacante.created_at.desc())))
    return await _salida_vacantes(session, vacantes, hoy)


async def obtener_vacante(
    session: AsyncSession, principal: Principal, vacante_id: uuid.UUID, hoy: date
) -> s.VacanteOut:
    return (await _salida_vacantes(session, [await _vacante_visible(session, principal, vacante_id)], hoy))[0]


async def crear_vacante(session: AsyncSession, datos: s.VacanteIn, hoy: date) -> s.VacanteOut:
    await crud.obtener(session, Empresa, datos.empresa_id, "Empresa")
    v = Vacante(**datos.model_dump(), codigo="".join(secrets.choice(ALFABETO_CODIGO) for _ in range(8)))
    await _validar_organizacion(session, datos.empresa_id, v)
    session.add(v)
    await session.commit()
    return (await _salida_vacantes(session, [v], hoy))[0]


async def actualizar_vacante(session: AsyncSession, principal: Principal, vacante_id: uuid.UUID, datos: s.VacanteCambios, hoy: date) -> s.VacanteOut:  # fmt: skip
    v = await _vacante_visible(session, principal, vacante_id)
    crud.aplicar(v, datos)
    await _validar_organizacion(session, v.empresa_id, v)
    if v.salario_min and v.salario_max and v.salario_max < v.salario_min:
        raise ReglaNegocio("El salario máximo no puede ser menor que el mínimo")
    await session.commit()
    return (await _salida_vacantes(session, [v], hoy))[0]


async def cambiar_estado_vacante(session: AsyncSession, principal: Principal, vacante_id: uuid.UUID, estado: EstadoVacante, hoy: date) -> s.VacanteOut:  # fmt: skip
    v = await _vacante_visible(session, principal, vacante_id)
    if estado == EstadoVacante.PUBLICADA:
        if v.cierra_el and v.cierra_el < hoy:
            raise ReglaNegocio("La fecha de cierre ya pasó; cámbiela antes de publicar")
        v.publicada_el = v.publicada_el or hoy
    elif estado == EstadoVacante.BORRADOR:
        raise ReglaNegocio("Una vacante no vuelve a borrador")
    v.estado = estado
    await session.commit()
    return (await _salida_vacantes(session, [v], hoy))[0]


# ---------- portal público ----------


def _abierta(v: Vacante, hoy: date) -> bool:
    return (
        v.estado == EstadoVacante.PUBLICADA
        and v.deleted_at is None
        and (v.cierra_el is None or v.cierra_el >= hoy)
    )


async def _publico(session: AsyncSession, vacantes: list[Vacante]) -> list[s.EmpleoPublico]:
    empresas = {e.id: e.razon_social for e in await session.scalars(select(Empresa).where(Empresa.id.in_({v.empresa_id for v in vacantes})))} if vacantes else {}  # fmt: skip
    cargos = {c.id: c.nombre for c in await session.scalars(select(Cargo).where(Cargo.id.in_({v.cargo_id for v in vacantes})))} if vacantes else {}  # fmt: skip
    areas = {a.id: a.nombre for a in await session.scalars(select(Area).where(Area.id.in_({v.area_id for v in vacantes if v.area_id})))} if vacantes else {}  # fmt: skip
    sedes = {x.id: x.nombre for x in await session.scalars(select(Sede).where(Sede.id.in_({v.sede_id for v in vacantes if v.sede_id})))} if vacantes else {}  # fmt: skip
    salida = []
    for v in vacantes:
        salario = None
        if v.mostrar_salario and (v.salario_min or v.salario_max):
            salario = " a ".join(_pesos(x) for x in (v.salario_min, v.salario_max) if x)
        salida.append(
            s.EmpleoPublico(
                codigo=v.codigo, empresa=empresas.get(v.empresa_id, ""), titulo=v.titulo, cargo=cargos.get(v.cargo_id, ""),
                area=areas.get(v.area_id) if v.area_id else None, ciudad=sedes.get(v.sede_id) if v.sede_id else None,
                descripcion=v.descripcion, requisitos=v.requisitos,
                tipo_contrato=TIPOS_CONTRATO.get(v.tipo_contrato, v.tipo_contrato), modalidad=MODALIDADES.get(v.modalidad, v.modalidad),
                salario=salario, publicada_el=v.publicada_el, cierra_el=v.cierra_el,
            )
        )  # fmt: skip
    return salida


async def empleos(session: AsyncSession, hoy: date) -> list[s.EmpleoPublico]:
    vacantes = [
        v
        for v in await session.scalars(
            select(Vacante).where(Vacante.estado == EstadoVacante.PUBLICADA, Vacante.deleted_at.is_(None)).order_by(Vacante.publicada_el.desc())
        )
        if _abierta(v, hoy)
    ]  # fmt: skip
    return await _publico(session, vacantes)


async def _por_codigo(session: AsyncSession, codigo: str, hoy: date) -> Vacante:
    v = await session.scalar(select(Vacante).where(Vacante.codigo == codigo.upper()))
    if v is None or not _abierta(v, hoy):
        raise NoEncontrado("La vacante no existe o ya no recibe postulaciones")
    return v


async def empleo(session: AsyncSession, codigo: str, hoy: date) -> s.EmpleoPublico:
    return (await _publico(session, [await _por_codigo(session, codigo, hoy)]))[0]


async def politica(session: AsyncSession, hoy: date) -> s.PoliticaPublica:
    p = await politica_vigente(session, hoy)
    if p is None:
        raise NoEncontrado("La empresa aún no ha publicado su política de tratamiento de datos")
    return s.PoliticaPublica(numero_version=p.numero_version, texto=p.texto)


async def _limitar(session: AsyncSession, ip_hash: str | None) -> None:
    """Como máximo N postulaciones por hora desde una misma IP (contado en la BD: vale con varios procesos)."""
    if ip_hash is None:
        return
    maximo = get_settings().portal_max_postulaciones_ip_hora
    desde = ahora_utc() - timedelta(hours=1)
    recientes = list(
        await session.scalars(
            select(Postulacion.created_at)
            .where(Postulacion.ip_hash == ip_hash, Postulacion.created_at >= desde)
            .order_by(Postulacion.created_at)
        )
    )
    if len(recientes) >= maximo:
        espera = int((recientes[0] + timedelta(hours=1) - ahora_utc()).total_seconds()) + 1
        minutos = max(1, round(espera / 60))
        raise DemasiadasSolicitudes(
            f"Recibimos muchas postulaciones desde su conexión. Intente de nuevo en {minutos} minutos.",
            reintentar_en=max(espera, 1),
        )


async def postular(
    session: AsyncSession, codigo: str, datos: s.PostularIn, hoja_vida: bytes, ip: str | None, hoy: date
) -> s.Postulado:
    ip_hash = hash_busqueda(f"ip:{ip}") if ip else None
    await _limitar(session, ip_hash)
    v = await _por_codigo(session, codigo, hoy)
    if not datos.acepta_politica:
        raise ReglaNegocio("Debe autorizar el tratamiento de sus datos para postularse")
    p = await politica_vigente(session, hoy)
    if p is None:
        raise ReglaNegocio(
            "La empresa aún no recibe postulaciones: falta su política de tratamiento de datos"
        )
    try:
        if almacenamiento.detectar_mime(hoja_vida) != "application/pdf":
            raise ReglaNegocio("La hoja de vida debe ser un archivo PDF")
    except almacenamiento.ArchivoInvalido as exc:
        raise ReglaNegocio("La hoja de vida debe ser un archivo PDF") from exc

    hash_doc = hash_busqueda(datos.numero_documento)
    meses = MESES_FUTURAS if datos.acepta_futuras else get_settings().seleccion_retencion_meses
    conservar = sumar_meses(hoy, meses)
    c = await session.scalar(
        select(Candidato).where(
            Candidato.empresa_id == v.empresa_id, Candidato.numero_documento_hash == hash_doc
        )
    )
    if c is None:
        c = Candidato(empresa_id=v.empresa_id, numero_documento_hash=hash_doc, conservar_hasta=conservar)
        session.add(c)
    elif await session.scalar(
        select(Postulacion.id).where(Postulacion.vacante_id == v.id, Postulacion.candidato_id == c.id)
    ):
        raise Conflicto("Ya se postuló a esta vacante; le avisaremos cualquier novedad por correo")
    c.tipo_documento, c.numero_documento = datos.tipo_documento.value, datos.numero_documento
    c.nombres, c.apellidos, c.email, c.celular, c.ciudad = datos.nombres, datos.apellidos, str(datos.email), datos.celular, datos.ciudad  # fmt: skip
    c.politica_id, c.autorizado_at, c.ip, c.depurado_at = p.id, ahora_utc(), ip, None
    c.acepta_futuras = c.acepta_futuras or datos.acepta_futuras
    c.conservar_hasta = max(c.conservar_hasta or conservar, conservar)
    await session.flush()
    try:
        archivo = almacenamiento.guardar(hoja_vida)
    except almacenamiento.ArchivoInvalido as exc:
        raise ReglaNegocio(str(exc)) from exc
    session.add(
        Postulacion(
            vacante_id=v.id, candidato_id=c.id, fecha=hoy, estado=EstadoPostulacion.RECIBIDA, estado_desde=hoy,
            hoja_vida_clave=archivo.clave, hoja_vida_sha256=archivo.sha256, hoja_vida_tamano=archivo.tamano,
            presentacion=datos.presentacion, ip_hash=ip_hash,
        )
    )  # fmt: skip
    await session.commit()
    return s.Postulado(
        mensaje=f"Recibimos su postulación a «{v.titulo}». Si su perfil avanza, le escribiremos a {datos.email}."
    )


# ---------- postulaciones ----------


async def _salida_postulaciones(
    session: AsyncSession, postulaciones: list[Postulacion]
) -> list[s.PostulacionOut]:
    candidatos = {c.id: c for c in await session.scalars(select(Candidato).where(Candidato.id.in_({p.candidato_id for p in postulaciones})))} if postulaciones else {}  # fmt: skip
    otras = dict(
        (await session.execute(
            select(Postulacion.candidato_id, func.count()).where(Postulacion.candidato_id.in_(candidatos)).group_by(Postulacion.candidato_id)
        )).all()
    ) if candidatos else {}  # fmt: skip
    salida = []
    for p in postulaciones:
        c = candidatos[p.candidato_id]
        salida.append(
            s.PostulacionOut(
                id=p.id, vacante_id=p.vacante_id, candidato_id=c.id, nombre=f"{c.nombres} {c.apellidos}",
                documento=f"{c.tipo_documento} {c.numero_documento}" if c.numero_documento else None,
                email=c.email, celular=c.celular, ciudad=c.ciudad, fecha=p.fecha, estado=p.estado, estado_desde=p.estado_desde,
                puntaje=p.puntaje, motivo_descarte=p.motivo_descarte, tiene_hoja_vida=bool(p.hoja_vida_clave),
                presentacion=p.presentacion, acepta_futuras=c.acepta_futuras, otras_postulaciones=otras.get(c.id, 1) - 1,
                colaborador_id=p.colaborador_id,
            )
        )  # fmt: skip
    return salida


async def postulaciones(
    session: AsyncSession, principal: Principal, vacante_id: uuid.UUID
) -> list[s.PostulacionOut]:
    v = await _vacante_visible(session, principal, vacante_id)
    lista = list(
        await session.scalars(
            select(Postulacion).where(Postulacion.vacante_id == v.id).order_by(Postulacion.fecha.desc())
        )
    )
    return await _salida_postulaciones(session, lista)


async def _postulacion(session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID) -> Postulacion:
    p = await session.get(Postulacion, postulacion_id)
    if p is None:
        raise NoEncontrado("Postulación no encontrada")
    await _vacante_visible(session, principal, p.vacante_id)
    return p


async def detalle(
    session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID
) -> s.DetallePostulacion:
    p = await _postulacion(session, principal, postulacion_id)
    base = (await _salida_postulaciones(session, [p]))[0]
    notas = list(await session.scalars(select(NotaPostulacion).where(NotaPostulacion.postulacion_id == p.id).order_by(NotaPostulacion.created_at)))  # fmt: skip
    return s.DetallePostulacion(**base.model_dump(), notas=[s.NotaOut.model_validate(n) for n in notas])


async def hoja_vida(
    session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID
) -> tuple[bytes, str]:
    p = await _postulacion(session, principal, postulacion_id)
    if not p.hoja_vida_clave:
        raise NoEncontrado("La postulación no tiene hoja de vida")
    c = await session.get(Candidato, p.candidato_id)
    return almacenamiento.leer(p.hoja_vida_clave), f"hoja-de-vida-{c.nombres}-{c.apellidos}.pdf".replace(
        " ", "-"
    ).lower()


async def cambiar_estado(session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID, datos: s.CambioEstadoIn, hoy: date) -> s.DetallePostulacion:  # fmt: skip
    if not _gestiona(principal):
        raise Prohibido("Solo Talento Humano mueve a los candidatos en el proceso", codigo="sin_permiso")
    p = await _postulacion(session, principal, postulacion_id)
    if p.estado == EstadoPostulacion.CONTRATADA:
        raise ReglaNegocio("El candidato ya fue contratado")
    p.estado, p.estado_desde = datos.estado, hoy
    p.motivo_descarte = datos.motivo if datos.estado == EstadoPostulacion.DESCARTADA else None
    await session.commit()
    return await detalle(session, principal, p.id)


async def agregar_nota(session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID, datos: s.NotaIn) -> s.DetallePostulacion:  # fmt: skip
    p = await _postulacion(session, principal, postulacion_id)
    session.add(NotaPostulacion(postulacion_id=p.id, autor_usuario_id=principal.usuario_id, autor_nombre=principal.nombre, **datos.model_dump()))  # fmt: skip
    await session.flush()
    calificaciones = list(await session.scalars(
        select(NotaPostulacion.calificacion).where(NotaPostulacion.postulacion_id == p.id, NotaPostulacion.calificacion.is_not(None))
    ))  # fmt: skip
    if calificaciones:
        p.puntaje = round(sum(calificaciones) / len(calificaciones))
    await session.commit()
    return await detalle(session, principal, p.id)


async def convertir(session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID, datos: s.ConvertirIn) -> s.Convertido:  # fmt: skip
    """Crea el colaborador con los datos del candidato, su contrato (validación normativa y onboarding)
    y lleva la hoja de vida a su expediente, en una sola transacción."""
    for permiso in ("seleccion:gestionar", "colaboradores:gestionar", "contratos:gestionar"):
        if not principal.tiene(permiso, Alcance.EMPRESA):
            raise Prohibido(f"Convertir en colaborador requiere el permiso {permiso}", codigo="sin_permiso")
    p = await _postulacion(session, principal, postulacion_id)
    if p.estado in FINALES:
        raise ReglaNegocio("La postulación ya terminó")
    v = await session.get(Vacante, p.vacante_id)
    c = await session.get(Candidato, p.candidato_id)
    if c.depurado_at or not c.numero_documento:
        raise ReglaNegocio("Los datos del candidato fueron depurados")
    existente = await session.scalar(
        select(Colaborador.id).where(
            Colaborador.empresa_id == v.empresa_id, Colaborador.numero_documento_hash == c.numero_documento_hash, Colaborador.deleted_at.is_(None)
        )
    )  # fmt: skip
    if existente:
        raise Conflicto("Ya existe un colaborador con ese documento", detalle={"id": str(existente)})
    datos_colaborador = personal_schemas.ColaboradorCrear(
        empresa_id=v.empresa_id, tipo_documento=c.tipo_documento, numero_documento=c.numero_documento,
        nombres=c.nombres, apellidos=c.apellidos, fecha_nacimiento=datos.fecha_nacimiento, sexo=datos.sexo,
        email_corporativo=datos.email_corporativo, email_personal=c.email, celular=c.celular,
    )  # fmt: skip
    colaborador = Colaborador(**datos_colaborador.model_dump(), numero_documento_hash=c.numero_documento_hash)
    session.add(colaborador)
    await session.flush()
    contrato, resultado = await contratos.crear_sin_confirmar(
        session,
        contratos_schemas.ContratoCrear(
            colaborador_id=colaborador.id, tipo=v.tipo_contrato, cargo_id=v.cargo_id, area_id=v.area_id, sede_id=v.sede_id,
            jefe_inmediato_id=v.responsable_id, fecha_inicio=datos.fecha_inicio, fecha_fin_pactada=datos.fecha_fin_pactada,
            descripcion_obra=datos.descripcion_obra, salario=datos.salario, horas_semanales=datos.horas_semanales,
            modalidad=v.modalidad, periodo_prueba_dias=datos.periodo_prueba_dias, sabado_laboral=datos.sabado_laboral,
        ),
    )  # fmt: skip
    tipo_hv = await session.scalar(select(TipoDocumento).where(TipoDocumento.codigo == "HV"))
    if p.hoja_vida_clave and tipo_hv:
        session.add(
            Archivo(
                empresa_id=v.empresa_id, colaborador_id=colaborador.id, tipo_documento_id=tipo_hv.id, entidad="postulacion",
                entidad_id=p.id, nombre_original=f"Hoja de vida - {c.nombres} {c.apellidos}.pdf", mime="application/pdf",
                tamano=p.hoja_vida_tamano or 0, sha256=p.hoja_vida_sha256 or "", clave_almacenamiento=p.hoja_vida_clave,
                es_sensible=False, descripcion=f"Recibida en la vacante «{v.titulo}»",
            )
        )  # fmt: skip
    p.estado, p.estado_desde, p.colaborador_id = (
        EstadoPostulacion.CONTRATADA,
        datos.fecha_inicio,
        colaborador.id,
    )
    contratados = await session.scalar(
        select(func.count()).where(Postulacion.vacante_id == v.id, Postulacion.estado == EstadoPostulacion.CONTRATADA)
    )  # fmt: skip
    if (contratados or 0) >= v.cupos:
        v.estado = EstadoVacante.CUBIERTA
    await session.commit()
    return s.Convertido(
        colaborador_id=colaborador.id, contrato_id=contrato.id, advertencias=resultado.advertencias
    )


# ---------- habeas data: supresión y depuración ----------


async def _anonimizar(session: AsyncSession, c: Candidato) -> None:
    c.numero_documento, c.email, c.celular, c.ciudad = None, None, None, None
    c.nombres, c.apellidos = "Candidato", "depurado"
    c.numero_documento_hash = f"depurado:{uuid.uuid4().hex}"
    c.depurado_at = ahora_utc()
    for p in await session.scalars(select(Postulacion).where(Postulacion.candidato_id == c.id)):
        if p.estado == EstadoPostulacion.CONTRATADA:
            continue  # su hoja de vida ya está en el expediente del colaborador
        if p.hoja_vida_clave:
            almacenamiento.eliminar(p.hoja_vida_clave)
        p.hoja_vida_clave, p.presentacion, p.ip_hash = None, None, None
        if p.estado not in FINALES:
            p.estado = EstadoPostulacion.RETIRADA
        for n in await session.scalars(select(NotaPostulacion).where(NotaPostulacion.postulacion_id == p.id)):
            n.texto = "[depurado]"


async def suprimir(session: AsyncSession, principal: Principal, postulacion_id: uuid.UUID) -> None:
    """Derecho de supresión del candidato (Ley 1581, art. 8): borra sus datos personales y su hoja de vida."""
    if not _gestiona(principal):
        raise Prohibido("Solo Talento Humano atiende solicitudes de supresión", codigo="sin_permiso")
    p = await _postulacion(session, principal, postulacion_id)
    if p.estado == EstadoPostulacion.CONTRATADA:
        raise ReglaNegocio("Ya es colaborador: sus datos se gestionan en el expediente")
    await _anonimizar(session, await session.get(Candidato, p.candidato_id))
    await session.commit()


async def depurar(session: AsyncSession, hoy: date) -> int:
    """Depura a los candidatos cuyo plazo de conservación venció y sin procesos activos (lo corre el worker)."""
    total = 0
    for c in await session.scalars(
        select(Candidato).where(Candidato.depurado_at.is_(None), Candidato.conservar_hasta < hoy)
    ):
        estados = set(
            await session.scalars(select(Postulacion.estado).where(Postulacion.candidato_id == c.id))
        )
        if estados - FINALES or EstadoPostulacion.CONTRATADA in estados:
            continue
        await _anonimizar(session, c)
        total += 1
    await session.commit()
    return total


# ---------- bandeja ----------


async def pendientes(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID | None
) -> list[tuple[Vacante, int, str]]:
    """(vacante, cantidad, tipo): postulaciones nuevas para Talento Humano y entrevistas para el responsable."""
    salida = []
    if empresa_id and _gestiona(principal):
        for v, n in await session.execute(
            select(Vacante, func.count()).join(Postulacion, Postulacion.vacante_id == Vacante.id)
            .where(Vacante.empresa_id == empresa_id, Vacante.deleted_at.is_(None), Postulacion.estado == EstadoPostulacion.RECIBIDA)
            .group_by(Vacante.id)
        ):  # fmt: skip
            salida.append((v, n, "nuevas"))
    if principal.colaborador_id and principal.tiene("seleccion:evaluar"):
        for v, n in await session.execute(
            select(Vacante, func.count()).join(Postulacion, Postulacion.vacante_id == Vacante.id)
            .where(Vacante.responsable_id == principal.colaborador_id, Postulacion.estado == EstadoPostulacion.ENTREVISTA)
            .group_by(Vacante.id)
        ):  # fmt: skip
            salida.append((v, n, "entrevista"))
    return salida
