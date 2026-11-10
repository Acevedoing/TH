import json
import secrets
import uuid
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.encuestas import analitica
from app.modules.encuestas import schemas as s
from app.modules.encuestas.models import (
    Aplicacion,
    Encuesta,
    EstadoAplicacion,
    ItemRespuestaAnonima,
    Participacion,
    RespuestaAnonima,
    RespuestaIdentificada,
    RespuestaPendiente,
)
from app.modules.encuestas.plantillas import PLANTILLAS
from app.modules.organizacion.models import Area, Empresa, Sede
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.tiempos.comun import nombres
from app.shared import crud

TAMANO_LOTE = 5
_azar = secrets.SystemRandom()


def plantillas() -> dict:
    return PLANTILLAS


# ======================= encuestas y aplicaciones =======================


async def crear_encuesta(session: AsyncSession, datos: s.EncuestaIn) -> Encuesta:
    await crud.obtener(session, Empresa, datos.empresa_id, "Empresa")
    preguntas = [p.model_dump(exclude_none=True) for p in datos.preguntas]
    try:
        analitica.validar_preguntas(preguntas)
    except analitica.RespuestaInvalida as exc:
        raise ReglaNegocio(str(exc)) from exc
    encuesta = Encuesta(**datos.model_dump(exclude={"preguntas"}), preguntas=preguntas)
    session.add(encuesta)
    await session.commit()
    return encuesta


async def listar_encuestas(session: AsyncSession, empresa_id: uuid.UUID) -> list[Encuesta]:
    return await crud.listar(
        session, Encuesta, Encuesta.empresa_id == empresa_id, orden=Encuesta.created_at.desc()
    )


async def _aplicaciones_out(session: AsyncSession, aplicaciones: list[Aplicacion]) -> list[s.AplicacionOut]:
    conteos: dict[uuid.UUID, list[int]] = defaultdict(lambda: [0, 0])
    if aplicaciones:
        filas = await session.execute(
            select(Participacion.aplicacion_id, Participacion.completada, func.count())
            .where(Participacion.aplicacion_id.in_([a.id for a in aplicaciones]))
            .group_by(Participacion.aplicacion_id, Participacion.completada)
        )
        for aid, completada, n in filas:
            conteos[aid][0] += n
            if completada:
                conteos[aid][1] += n
    salida = []
    for a in aplicaciones:
        o = s.AplicacionOut.model_validate(a)
        o.encuesta_nombre = a.encuesta.nombre
        o.tipo = a.encuesta.tipo
        o.invitados, o.respondieron = conteos[a.id]
        salida.append(o)
    return salida


async def listar_aplicaciones(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.AplicacionOut]:
    aplicaciones = list(
        await session.scalars(
            select(Aplicacion)
            .join(Encuesta, Encuesta.id == Aplicacion.encuesta_id)
            .where(Encuesta.empresa_id == empresa_id)
            .order_by(Aplicacion.desde.desc())
        )
    )
    return await _aplicaciones_out(session, aplicaciones)


async def lanzar(session: AsyncSession, encuesta_id: uuid.UUID, datos: s.LanzarIn) -> s.AplicacionOut:
    encuesta = await crud.obtener(session, Encuesta, encuesta_id, "Encuesta")
    if datos.colaborador_ids:
        candidatos = set(datos.colaborador_ids)
    else:
        consulta = select(Contrato.colaborador_id).where(
            Contrato.empresa_id == encuesta.empresa_id, Contrato.estado == EstadoContrato.VIGENTE
        )
        if datos.area_ids:
            consulta = consulta.where(Contrato.area_id.in_(datos.area_ids))
        if datos.sede_ids:
            consulta = consulta.where(Contrato.sede_id.in_(datos.sede_ids))
        candidatos = set(await session.scalars(consulta))
    activos = set(
        await session.scalars(
            select(Colaborador.id).where(
                Colaborador.id.in_(candidatos),
                Colaborador.empresa_id == encuesta.empresa_id,
                Colaborador.estado == EstadoColaborador.ACTIVO,
            )
        )
    )
    if datos.colaborador_ids and encuesta.tipo.value == "retiro":
        # La entrevista de retiro se aplica a quien se va, aunque ya figure como retirado.
        activos = set(
            await session.scalars(
                select(Colaborador.id).where(
                    Colaborador.id.in_(candidatos), Colaborador.empresa_id == encuesta.empresa_id
                )
            )
        )
    if not activos:
        raise ReglaNegocio("La población seleccionada no tiene colaboradores")
    if encuesta.anonima and len(activos) < datos.umbral_minimo_reporte:
        raise ReglaNegocio(
            f"Una encuesta anónima necesita al menos {datos.umbral_minimo_reporte} invitados: con menos, el anonimato no es real",
            codigo="poblacion_insuficiente",
        )
    aplicacion = Aplicacion(
        encuesta_id=encuesta.id,
        encuesta=encuesta,
        desde=datos.desde,
        hasta=datos.hasta,
        estado=EstadoAplicacion.ABIERTA,
        anonima=encuesta.anonima,
        preguntas=encuesta.preguntas,
        umbral_minimo_reporte=datos.umbral_minimo_reporte,
        poblacion={
            "area_ids": [str(x) for x in datos.area_ids],
            "sede_ids": [str(x) for x in datos.sede_ids],
            "colaboradores": len(activos),
        },
    )
    session.add(aplicacion)
    await session.flush()
    for cid in activos:
        session.add(Participacion(aplicacion_id=aplicacion.id, colaborador_id=cid, completada=False))
    await session.commit()
    return (await _aplicaciones_out(session, [aplicacion]))[0]


async def cerrar(session: AsyncSession, aplicacion_id: uuid.UUID) -> s.AplicacionOut:
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Aplicación")
    if aplicacion.estado == EstadoAplicacion.CERRADA:
        raise ReglaNegocio("La encuesta ya está cerrada")
    await _publicar(session, aplicacion.id, todas=True)
    aplicacion.estado = EstadoAplicacion.CERRADA
    await session.commit()
    return (await _aplicaciones_out(session, [aplicacion]))[0]


# ======================= responder =======================


async def mis_encuestas(session: AsyncSession, principal: Principal, hoy: date) -> list[s.EncuestaPendiente]:
    if principal.colaborador_id is None:
        return []
    filas = await session.scalars(
        select(Aplicacion)
        .join(Participacion, Participacion.aplicacion_id == Aplicacion.id)
        .where(
            Participacion.colaborador_id == principal.colaborador_id,
            Participacion.completada.is_(False),
            Aplicacion.estado == EstadoAplicacion.ABIERTA,
            Aplicacion.desde <= hoy,
            Aplicacion.hasta >= hoy,
        )
        .order_by(Aplicacion.hasta)
    )
    return [
        s.EncuestaPendiente(
            aplicacion_id=a.id,
            nombre=a.encuesta.nombre,
            descripcion=a.encuesta.descripcion,
            anonima=a.anonima,
            hasta=a.hasta,
            preguntas=a.preguntas,
        )
        for a in filas
    ]


async def _segmento(session: AsyncSession, colaborador: Colaborador, hoy: date) -> dict:
    """Atributos amplios para segmentar; nunca el cargo ni datos que identifiquen a una persona."""
    contrato = await session.scalar(
        select(Contrato).where(
            Contrato.colaborador_id == colaborador.id, Contrato.estado == EstadoContrato.VIGENTE
        )
    )
    area = await session.get(Area, contrato.area_id) if contrato and contrato.area_id else None
    sede = await session.get(Sede, contrato.sede_id) if contrato and contrato.sede_id else None
    return {
        "area": area.nombre if area else "sin dato",
        "sede": sede.nombre if sede else "sin dato",
        "antiguedad": analitica.rango_antiguedad(colaborador.fecha_ingreso_empresa, hoy),
    }


async def responder(
    session: AsyncSession, principal: Principal, aplicacion_id: uuid.UUID, datos: s.ResponderIn, hoy: date
) -> None:
    if principal.colaborador_id is None:
        raise Prohibido("Su usuario no está vinculado a un colaborador")
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Encuesta")
    participacion = await session.scalar(
        select(Participacion).where(
            Participacion.aplicacion_id == aplicacion.id,
            Participacion.colaborador_id == principal.colaborador_id,
        )
    )
    if participacion is None:
        raise NoEncontrado("No está invitado a esta encuesta")
    if participacion.completada:
        raise Conflicto("Ya respondió esta encuesta")
    if aplicacion.estado != EstadoAplicacion.ABIERTA or not (aplicacion.desde <= hoy <= aplicacion.hasta):
        raise ReglaNegocio("La encuesta no está abierta")
    try:
        respuestas = analitica.validar_respuestas(aplicacion.preguntas, datos.respuestas)
    except analitica.RespuestaInvalida as exc:
        raise ReglaNegocio(str(exc)) from exc

    participacion.completada = True
    participacion.completada_fecha = hoy
    if aplicacion.anonima:
        colaborador = await crud.obtener(session, Colaborador, principal.colaborador_id, "Colaborador")
        contenido = {
            "fecha": hoy.isoformat(),
            "segmento": await _segmento(session, colaborador, hoy),
            "respuestas": respuestas,
        }
        session.add(RespuestaPendiente(aplicacion_id=aplicacion.id, contenido=json.dumps(contenido)))
        await session.flush()
        await _publicar(session, aplicacion.id, todas=False)
    else:
        session.add(
            RespuestaIdentificada(
                aplicacion_id=aplicacion.id,
                colaborador_id=principal.colaborador_id,
                fecha=hoy,
                respuestas=respuestas,
            )
        )
    await session.commit()


def _item(respuesta_id: uuid.UUID, pregunta_id: str, tipo: str, valor) -> ItemRespuestaAnonima:
    item = ItemRespuestaAnonima(respuesta_id=respuesta_id, pregunta_id=pregunta_id)
    if tipo in ("likert5", "enps"):
        item.valor_num = valor
    elif tipo == "abierta":
        item.texto = valor
    else:
        item.opciones = valor if isinstance(valor, list) else [valor]
    return item


async def _publicar(session: AsyncSession, aplicacion_id: uuid.UUID, todas: bool) -> int:
    """Mueve las respuestas en espera al esquema anónimo, en orden aleatorio, solo por lotes completos."""
    pendientes = list(
        await session.scalars(
            select(RespuestaPendiente).where(RespuestaPendiente.aplicacion_id == aplicacion_id)
        )
    )
    if not pendientes or (len(pendientes) < TAMANO_LOTE and not todas):
        return 0
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Aplicación")
    tipos = {p["id"]: p["tipo"] for p in aplicacion.preguntas}
    _azar.shuffle(pendientes)
    for p in pendientes:
        contenido = json.loads(p.contenido)
        respuesta = RespuestaAnonima(
            aplicacion_id=aplicacion_id,
            fecha=date.fromisoformat(contenido["fecha"]),
            segmento=contenido["segmento"],
        )
        session.add(respuesta)
        await session.flush()
        for pregunta_id, valor in contenido["respuestas"].items():
            session.add(_item(respuesta.id, pregunta_id, tipos[pregunta_id], valor))
    await session.execute(
        delete(RespuestaPendiente).where(RespuestaPendiente.id.in_([p.id for p in pendientes]))
    )
    return len(pendientes)


# ======================= resultados =======================


def _a_dict(items: list[ItemRespuestaAnonima]) -> dict:
    respuesta = {}
    for i in items:
        if i.valor_num is not None:
            respuesta[i.pregunta_id] = i.valor_num
        elif i.texto is not None:
            respuesta[i.pregunta_id] = i.texto
        elif i.opciones is not None:
            respuesta[i.pregunta_id] = i.opciones
    return respuesta


def _normalizar(preguntas: list[dict], respuesta: dict) -> dict:
    tipos = {p["id"]: p["tipo"] for p in preguntas}
    salida = {}
    for k, v in respuesta.items():
        if tipos.get(k) == "seleccion_unica" and isinstance(v, list):
            salida[k] = v[0] if v else None
        else:
            salida[k] = v
    return salida


async def resultados(
    session: AsyncSession, aplicacion_id: uuid.UUID, segmentar_por: str | None
) -> s.Resultados:
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Aplicación")
    info = (await _aplicaciones_out(session, [aplicacion]))[0]
    umbral = aplicacion.umbral_minimo_reporte
    en_espera = 0

    if aplicacion.anonima:
        if segmentar_por not in (None, "area", "sede", "antiguedad"):
            raise ReglaNegocio("Segmento no válido")
        en_espera = (
            await session.scalar(
                select(func.count()).where(RespuestaPendiente.aplicacion_id == aplicacion.id)
            )
            or 0
        )
        respuestas_db = list(
            await session.scalars(
                select(RespuestaAnonima).where(RespuestaAnonima.aplicacion_id == aplicacion.id)
            )
        )
        items: dict[uuid.UUID, list] = defaultdict(list)
        if respuestas_db:
            for i in await session.scalars(
                select(ItemRespuestaAnonima).where(
                    ItemRespuestaAnonima.respuesta_id.in_([r.id for r in respuestas_db])
                )
            ):
                items[i.respuesta_id].append(i)
        registros = [
            (r.segmento, _normalizar(aplicacion.preguntas, _a_dict(items[r.id]))) for r in respuestas_db
        ]
    else:
        segmentar_por = None
        registros = [
            ({}, r.respuestas)
            for r in await session.scalars(
                select(RespuestaIdentificada).where(RespuestaIdentificada.aplicacion_id == aplicacion.id)
            )
        ]

    grupos_map: dict[str, list[dict]] = defaultdict(list)
    for segmento, respuesta in registros:
        clave = segmento.get(segmentar_por, "sin dato") if segmentar_por else "Total"
        grupos_map[clave].append(respuesta)

    grupos = []
    for clave, lista in sorted(grupos_map.items()):
        suprimido = aplicacion.anonima and len(lista) < umbral
        agregados = []
        if not suprimido:
            # Las respuestas abiertas solo se muestran en el total, nunca por segmento.
            agregados = [
                s.AgregadoOut(**asdict(a))
                for a in analitica.agregar(aplicacion.preguntas, lista, incluir_textos=segmentar_por is None)
            ]
        grupos.append(
            s.GrupoResultado(segmento=clave, n=len(lista), suprimido=suprimido, preguntas=agregados)
        )

    aviso = None
    if aplicacion.anonima and len(registros) < umbral:
        aviso = (
            f"Aún no hay {umbral} respuestas publicadas: los resultados se muestran al superar ese mínimo."
        )
    tasa = (
        (Decimal(info.respondieron) * 100 / info.invitados).quantize(Decimal("0.01"))
        if info.invitados
        else None
    )
    return s.Resultados(
        aplicacion=info,
        tasa_respuesta=tasa,
        publicadas=len(registros),
        en_espera=en_espera,
        segmentado_por=segmentar_por,
        grupos=grupos,
        aviso=aviso,
    )


async def respuestas_identificadas(
    session: AsyncSession, aplicacion_id: uuid.UUID
) -> list[s.RespuestaIdentificadaOut]:
    aplicacion = await crud.obtener(session, Aplicacion, aplicacion_id, "Aplicación")
    if aplicacion.anonima:
        raise Prohibido("Una encuesta anónima no tiene respuestas individuales", codigo="encuesta_anonima")
    filas = list(
        await session.scalars(
            select(RespuestaIdentificada).where(RespuestaIdentificada.aplicacion_id == aplicacion.id)
        )
    )
    mapa = await nombres(session, {f.colaborador_id for f in filas})
    return [
        s.RespuestaIdentificadaOut(
            colaborador_id=f.colaborador_id,
            colaborador_nombre=mapa.get(f.colaborador_id, ""),
            fecha=f.fecha,
            respuestas=f.respuestas,
        )
        for f in filas
    ]
