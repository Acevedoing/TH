"""Comités: conformación legal, elecciones con voto secreto, miembros, reuniones, compromisos y casos de
convivencia (confidenciales)."""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.comites import schemas as s
from app.modules.comites.models import (
    Calidad,
    Candidato,
    CasoConvivencia,
    Comite,
    Compromiso,
    Eleccion,
    EstadoCaso,
    EstadoEleccion,
    Miembro,
    Representacion,
    Reunion,
    TipoComite,
    Votante,
)
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.tiempos.comun import nombres, numero, valor_vigente_o_error
from app.reglas_legales import comites as reglas
from app.reglas_legales.codigos import CodigoParametro as C
from app.shared import crud

NOMBRES = {
    TipoComite.COPASST: "Comité Paritario de Seguridad y Salud en el Trabajo (COPASST)",
    TipoComite.VIGIA_SST: "Vigía de Seguridad y Salud en el Trabajo",
    TipoComite.CONVIVENCIA: "Comité de Convivencia Laboral",
    TipoComite.BRIGADA: "Brigada de emergencias",
    TipoComite.OTRO: "Comité",
}
PARITARIOS = {TipoComite.COPASST, TipoComite.CONVIVENCIA}
ESTADOS_CERRADOS = {EstadoCaso.CONCILIADO, EstadoCaso.CERRADO_SIN_ACUERDO, EstadoCaso.REMITIDO}


_DE = {Representacion.EMPLEADOR: "del empleador", Representacion.TRABAJADORES: "de los trabajadores"}


def _cuantos(n: int, calidad: Calidad) -> str:
    if calidad == Calidad.PRINCIPAL:
        return f"{n} principal" if n == 1 else f"{n} principales"
    return f"{n} suplente" if n == 1 else f"{n} suplentes"


def _ve_convivencia(principal: Principal) -> bool:
    return principal.tiene("convivencia_caso:gestionar", Alcance.EMPRESA)


async def _trabajadores(session: AsyncSession, empresa_id: uuid.UUID) -> int:
    return (
        await session.scalar(
            select(func.count()).where(
                Colaborador.empresa_id == empresa_id, Colaborador.estado == EstadoColaborador.ACTIVO
            )
        )
        or 0
    )


async def _requeridos(session: AsyncSession, comite: Comite, hoy: date) -> tuple[int | None, str | None, int]:
    trabajadores = await _trabajadores(session, comite.empresa_id)
    if comite.tipo in (TipoComite.COPASST, TipoComite.VIGIA_SST):
        minimo = int(await numero(session, C.COPASST_MIN_TRABAJADORES, hoy))
        tabla = reglas.leer_tabla(
            (await valor_vigente_o_error(session, C.COPASST_REPRESENTANTES, hoy)).valor_texto
        )
        c = reglas.conformacion_copasst(trabajadores, minimo, tabla)
        return (None if c.requiere_vigia else c.por_parte), c.norma, trabajadores
    if comite.tipo == TipoComite.CONVIVENCIA:
        tabla = reglas.leer_tabla(
            (await valor_vigente_o_error(session, C.CONVIVENCIA_REPRESENTANTES, hoy)).valor_texto
        )
        c = reglas.conformacion_convivencia(trabajadores, tabla)
        return c.por_parte, c.norma, trabajadores
    return None, None, trabajadores


async def _reunion_dias(session: AsyncSession, tipo: TipoComite, hoy: date) -> int | None:
    if tipo in (TipoComite.COPASST, TipoComite.VIGIA_SST):
        return int(await numero(session, C.COPASST_REUNION_DIAS, hoy))
    if tipo == TipoComite.CONVIVENCIA:
        return int(await numero(session, C.CONVIVENCIA_REUNION_DIAS, hoy))
    return None


def _activos(miembros: list[Miembro], hoy: date) -> list[Miembro]:
    return [m for m in miembros if m.desde <= hoy and (m.hasta is None or m.hasta >= hoy)]


async def _conformacion(
    session: AsyncSession, comite: Comite, miembros: list[Miembro], hoy: date
) -> s.Conformacion:
    por_parte, norma, trabajadores = await _requeridos(session, comite, hoy)
    actual: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m in _activos(miembros, hoy):
        actual[m.representacion.value][m.calidad.value] += 1
    faltantes = []
    if comite.tipo == TipoComite.VIGIA_SST and not sum(actual[r]["principal"] for r in actual):
        faltantes.append("Falta designar el vigía de SST")
    if por_parte and comite.tipo in PARITARIOS:
        for rep in Representacion:
            for cal in Calidad:
                falta = por_parte - actual[rep.value][cal.value]
                if falta > 0:
                    faltantes.append(
                        f"{'Falta' if falta == 1 else 'Faltan'} {_cuantos(falta, cal)} {_DE[rep]}"
                    )
    return s.Conformacion(
        trabajadores=trabajadores,
        por_parte=por_parte,
        norma=norma,
        actual={k: dict(v) for k, v in actual.items()},
        faltantes=faltantes,
        completo=not faltantes,
    )


async def _comite_out(session: AsyncSession, comite: Comite, hoy: date) -> s.ComiteOut:
    miembros = list(
        await session.scalars(select(Miembro).where(Miembro.comite_id == comite.id).order_by(Miembro.desde))
    )
    mapa = await nombres(session, {m.colaborador_id for m in miembros})
    o = s.ComiteOut.model_validate(comite)
    o.vigente = comite.periodo_desde <= hoy <= comite.periodo_hasta
    o.ultima_reunion = await session.scalar(
        select(func.max(Reunion.fecha)).where(Reunion.comite_id == comite.id)
    )
    o.reunion_cada_dias = await _reunion_dias(session, comite.tipo, hoy)
    if o.reunion_cada_dias and o.vigente:
        o.reunion_atrasada = reglas.reunion_atrasada(
            o.ultima_reunion, comite.periodo_desde, hoy, o.reunion_cada_dias
        )
    o.conformacion = await _conformacion(session, comite, miembros, hoy)
    o.miembros = []
    for m in miembros:
        mo = s.MiembroOut.model_validate(m)
        mo.colaborador_nombre = mapa.get(m.colaborador_id, "")
        o.miembros.append(mo)
    return o


async def listar(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[s.ComiteOut]:
    comites = await crud.listar(
        session,
        Comite,
        Comite.empresa_id == empresa_id,
        Comite.deleted_at.is_(None),
        orden=Comite.periodo_desde.desc(),
    )
    return [await _comite_out(session, c, hoy) for c in comites]


async def obtener(session: AsyncSession, comite_id: uuid.UUID, hoy: date) -> s.ComiteOut:
    return await _comite_out(session, await crud.obtener(session, Comite, comite_id, "Comité"), hoy)


async def crear(session: AsyncSession, datos: s.ComiteIn, hoy: date) -> s.ComiteOut:
    anios = int(await numero(session, C.COMITE_VIGENCIA_ANIOS, datos.periodo_desde))
    comite = Comite(
        empresa_id=datos.empresa_id,
        tipo=datos.tipo,
        nombre=datos.nombre or NOMBRES[datos.tipo],
        periodo_desde=datos.periodo_desde,
        periodo_hasta=reglas.vigencia_hasta(datos.periodo_desde, anios),
    )
    if datos.tipo in (TipoComite.COPASST, TipoComite.VIGIA_SST):
        por_parte, _, trabajadores = await _requeridos(session, comite, datos.periodo_desde)
        if datos.tipo == TipoComite.COPASST and por_parte is None:
            raise ReglaNegocio(f"Con {trabajadores} trabajadores corresponde un vigía de SST, no un COPASST")
        if datos.tipo == TipoComite.VIGIA_SST and por_parte is not None:
            raise ReglaNegocio(
                f"Con {trabajadores} trabajadores corresponde un COPASST paritario, no un vigía"
            )
    if datos.tipo != TipoComite.OTRO:
        traslape = await session.scalar(
            select(Comite.id).where(
                Comite.empresa_id == datos.empresa_id,
                Comite.tipo == datos.tipo,
                Comite.deleted_at.is_(None),
                Comite.periodo_hasta >= comite.periodo_desde,
                Comite.periodo_desde <= comite.periodo_hasta,
            )
        )
        if traslape:
            raise Conflicto("Ya hay un comité de ese tipo en el periodo")
    session.add(comite)
    await session.commit()
    return await _comite_out(session, comite, hoy)


async def agregar_miembro(
    session: AsyncSession, comite_id: uuid.UUID, datos: s.MiembroIn, hoy: date
) -> s.ComiteOut:
    comite = await crud.obtener(session, Comite, comite_id, "Comité")
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if colaborador.empresa_id != comite.empresa_id or colaborador.estado != EstadoColaborador.ACTIVO:
        raise ReglaNegocio("El colaborador no está activo en la empresa del comité")
    miembros = list(await session.scalars(select(Miembro).where(Miembro.comite_id == comite.id)))
    activos = _activos(miembros, max(datos.desde, hoy))
    if any(m.colaborador_id == colaborador.id for m in activos):
        raise Conflicto("El colaborador ya es miembro del comité")
    por_parte, _, _ = await _requeridos(session, comite, hoy)
    if comite.tipo in PARITARIOS and por_parte:
        ocupados = sum(
            1 for m in activos if m.representacion == datos.representacion and m.calidad == datos.calidad
        )
        if ocupados >= por_parte:
            raise ReglaNegocio(
                f"Ya está completo el cupo: {_cuantos(por_parte, datos.calidad)} {_DE[datos.representacion]}",
                codigo="cupo_completo",
            )
    if comite.tipo == TipoComite.VIGIA_SST and datos.calidad == Calidad.PRINCIPAL:
        if any(m.calidad == Calidad.PRINCIPAL for m in activos):
            raise ReglaNegocio("El vigía de SST ya está designado")
    session.add(Miembro(comite_id=comite.id, **datos.model_dump()))
    await session.commit()
    return await _comite_out(session, comite, hoy)


async def retirar_miembro(
    session: AsyncSession, miembro_id: uuid.UUID, datos: s.RetiroIn, hoy: date
) -> s.ComiteOut:
    m = await crud.obtener(session, Miembro, miembro_id, "Miembro")
    if m.hasta is not None:
        raise ReglaNegocio("El miembro ya se retiró")
    if datos.hasta < m.desde:
        raise ReglaNegocio("La fecha de retiro es anterior al ingreso")
    m.hasta = datos.hasta
    await session.commit()
    return await obtener(session, m.comite_id, hoy)


# ======================= elecciones (voto secreto) =======================


async def _eleccion_out(session: AsyncSession, e: Eleccion) -> s.EleccionOut:
    candidatos = list(await session.scalars(select(Candidato).where(Candidato.eleccion_id == e.id)))
    mapa = await nombres(session, {c.colaborador_id for c in candidatos})
    o = s.EleccionOut.model_validate(e)
    o.votantes = await session.scalar(select(func.count()).where(Votante.eleccion_id == e.id)) or 0
    # Los votos solo se conocen después del escrutinio: antes no se muestran parciales.
    o.candidatos = sorted(
        (
            s.CandidatoOut(
                id=c.id,
                colaborador_id=c.colaborador_id,
                colaborador_nombre=mapa.get(c.colaborador_id, ""),
                votos=c.votos if e.estado == EstadoEleccion.ESCRUTADA else None,
            )
            for c in candidatos
        ),
        key=lambda x: (-(x.votos or 0), x.colaborador_nombre),
    )
    return o


async def listar_elecciones(session: AsyncSession, comite_id: uuid.UUID) -> list[s.EleccionOut]:
    elecciones = await crud.listar(
        session, Eleccion, Eleccion.comite_id == comite_id, orden=Eleccion.fecha_convocatoria.desc()
    )
    return [await _eleccion_out(session, e) for e in elecciones]


async def crear_eleccion(session: AsyncSession, comite_id: uuid.UUID, datos: s.EleccionIn) -> s.EleccionOut:
    comite = await crud.obtener(session, Comite, comite_id, "Comité")
    if comite.tipo not in PARITARIOS:
        raise ReglaNegocio(
            "Solo se eligen por votación los representantes de los trabajadores de comités paritarios"
        )
    abierta = await session.scalar(
        select(Eleccion.id).where(
            Eleccion.comite_id == comite.id, Eleccion.estado != EstadoEleccion.ESCRUTADA
        )
    )
    if abierta:
        raise Conflicto("El comité ya tiene una elección en curso")
    e = Eleccion(
        comite_id=comite.id, **datos.model_dump(), estado=EstadoEleccion.INSCRIPCION, votos_en_blanco=0
    )
    session.add(e)
    await session.commit()
    return await _eleccion_out(session, e)


async def inscribir(session: AsyncSession, eleccion_id: uuid.UUID, datos: s.CandidatoIn) -> s.EleccionOut:
    e = await crud.obtener(session, Eleccion, eleccion_id, "Elección")
    if e.estado != EstadoEleccion.INSCRIPCION:
        raise ReglaNegocio("Las inscripciones están cerradas")
    comite = await session.get(Comite, e.comite_id)
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if colaborador.empresa_id != comite.empresa_id or colaborador.estado != EstadoColaborador.ACTIVO:
        raise ReglaNegocio("El candidato debe ser un colaborador activo de la empresa")
    await crud.guardar(
        session, Candidato(eleccion_id=e.id, colaborador_id=colaborador.id, votos=0), "Ya está inscrito"
    )
    return await _eleccion_out(session, e)


async def abrir_votacion(session: AsyncSession, eleccion_id: uuid.UUID) -> s.EleccionOut:
    e = await crud.obtener(session, Eleccion, eleccion_id, "Elección")
    if e.estado != EstadoEleccion.INSCRIPCION:
        raise ReglaNegocio("La votación ya fue abierta")
    if not await session.scalar(select(func.count()).where(Candidato.eleccion_id == e.id)):
        raise ReglaNegocio("Inscriba al menos un candidato")
    e.estado = EstadoEleccion.VOTACION
    await session.commit()
    return await _eleccion_out(session, e)


async def mis_elecciones(session: AsyncSession, principal: Principal, hoy: date) -> list[s.MiEleccion]:
    if principal.colaborador_id is None:
        return []
    colaborador = await session.get(Colaborador, principal.colaborador_id)
    if colaborador is None or colaborador.estado != EstadoColaborador.ACTIVO:
        return []
    elecciones = (
        await session.execute(
            select(Eleccion, Comite.nombre)
            .join(Comite, Comite.id == Eleccion.comite_id)
            .where(
                Comite.empresa_id == colaborador.empresa_id,
                Eleccion.estado == EstadoEleccion.VOTACION,
                Eleccion.votacion_desde <= hoy,
                Eleccion.votacion_hasta >= hoy,
            )
        )
    ).all()
    salida = []
    for e, nombre in elecciones:
        o = await _eleccion_out(session, e)
        ya = await session.scalar(
            select(Votante.id).where(Votante.eleccion_id == e.id, Votante.colaborador_id == colaborador.id)
        )
        salida.append(
            s.MiEleccion(
                eleccion_id=e.id,
                comite_nombre=nombre,
                votacion_hasta=e.votacion_hasta,
                ya_voto=ya is not None,
                candidatos=o.candidatos,
            )
        )
    return salida


async def votar(
    session: AsyncSession, principal: Principal, eleccion_id: uuid.UUID, datos: s.VotoIn, hoy: date
) -> None:
    """El voto incrementa un contador; el votante queda registrado aparte, sin su voto y sin hora."""
    e = await crud.obtener(session, Eleccion, eleccion_id, "Elección")
    if e.estado != EstadoEleccion.VOTACION or not e.votacion_desde <= hoy <= e.votacion_hasta:
        raise ReglaNegocio("La votación no está abierta")
    comite = await session.get(Comite, e.comite_id)
    colaborador = (
        await session.get(Colaborador, principal.colaborador_id) if principal.colaborador_id else None
    )
    if (
        colaborador is None
        or colaborador.empresa_id != comite.empresa_id
        or colaborador.estado != EstadoColaborador.ACTIVO
    ):
        raise Prohibido("Solo votan los trabajadores activos de la empresa")
    if await session.scalar(
        select(Votante.id).where(Votante.eleccion_id == e.id, Votante.colaborador_id == colaborador.id)
    ):
        raise Conflicto("Usted ya votó en esta elección")
    if datos.candidato_id is not None:
        candidato = await session.get(Candidato, datos.candidato_id)
        if candidato is None or candidato.eleccion_id != e.id:
            raise NoEncontrado("Candidato no encontrado")
        await session.execute(
            update(Candidato).where(Candidato.id == candidato.id).values(votos=Candidato.votos + 1)
        )
    else:
        await session.execute(
            update(Eleccion).where(Eleccion.id == e.id).values(votos_en_blanco=Eleccion.votos_en_blanco + 1)
        )
    session.add(Votante(eleccion_id=e.id, colaborador_id=colaborador.id, fecha=hoy))
    await session.commit()


async def escrutar(session: AsyncSession, eleccion_id: uuid.UUID, hoy: date) -> s.EleccionOut:
    """Principales y suplentes de los trabajadores según los votos. Con empate en el corte no se asigna
    nadie: se resuelve según el reglamento y se registran los miembros a mano."""
    e = await crud.obtener(session, Eleccion, eleccion_id, "Elección")
    if e.estado != EstadoEleccion.VOTACION:
        raise ReglaNegocio("La elección no está en votación")
    # El escrutinio se hace desde el día de cierre y cierra la votación (ya no se puede votar).
    if hoy < e.votacion_hasta:
        raise ReglaNegocio(f"La votación cierra el {e.votacion_hasta}: el escrutinio es ese día o después")
    await session.refresh(e)
    comite = await session.get(Comite, e.comite_id)
    por_parte, _, _ = await _requeridos(session, comite, hoy)
    candidatos = list(await session.scalars(select(Candidato).where(Candidato.eleccion_id == e.id)))
    elegidos, empate = reglas.escrutinio([(c.id, c.votos) for c in candidatos], por_parte or 1)
    mapa = await nombres(session, {c.colaborador_id for c in candidatos})
    por_id = {c.id: c for c in candidatos}
    votantes = await session.scalar(select(func.count()).where(Votante.eleccion_id == e.id)) or 0
    e.resultado = {
        "votantes": votantes,
        "en_blanco": e.votos_en_blanco,
        "empate": empate,
        "elegidos": [
            {
                "colaborador": mapa.get(por_id[x.candidato_id].colaborador_id, ""),
                "votos": x.votos,
                "calidad": x.calidad,
            }
            for x in elegidos
        ],
    }
    e.estado = EstadoEleccion.ESCRUTADA
    if not empate:
        desde = max(hoy, comite.periodo_desde)
        # Los representantes anteriores de los trabajadores salen al posesionarse los nuevos.
        for m in _activos(
            list(await session.scalars(select(Miembro).where(Miembro.comite_id == comite.id))), desde
        ):
            if m.representacion == Representacion.TRABAJADORES:
                m.hasta = desde
        for x in elegidos:
            session.add(
                Miembro(
                    comite_id=comite.id,
                    colaborador_id=por_id[x.candidato_id].colaborador_id,
                    representacion=Representacion.TRABAJADORES,
                    calidad=Calidad(x.calidad),
                    desde=desde,
                )
            )
    await session.commit()
    return await _eleccion_out(session, e)


# ======================= reuniones y compromisos =======================


async def _comite_visible(session: AsyncSession, principal: Principal, comite_id: uuid.UUID) -> Comite:
    comite = await crud.obtener(session, Comite, comite_id, "Comité")
    if comite.tipo == TipoComite.CONVIVENCIA and not _ve_convivencia(principal):
        raise Prohibido("Las actas del Comité de Convivencia son confidenciales (Ley 1010/2006)")
    return comite


async def _comite_editable(session: AsyncSession, principal: Principal, comite_id: uuid.UUID) -> Comite:
    """Actas: las del Comité de Convivencia las lleva el propio comité; las demás, quien gestiona comités."""
    comite = await _comite_visible(session, principal, comite_id)
    if comite.tipo != TipoComite.CONVIVENCIA and not principal.tiene("comites:gestionar", Alcance.EMPRESA):
        raise Prohibido("No tiene permiso para registrar actas de este comité")
    return comite


async def _reuniones_out(session: AsyncSession, reuniones: list[Reunion]) -> list[s.ReunionOut]:
    compromisos = list(
        await session.scalars(select(Compromiso).where(Compromiso.reunion_id.in_([r.id for r in reuniones])))
    )
    mapa = await nombres(session, {c.responsable_id for c in compromisos if c.responsable_id})
    por_reunion: dict[uuid.UUID, list[s.CompromisoOut]] = defaultdict(list)
    for c in compromisos:
        o = s.CompromisoOut.model_validate(c)
        o.responsable_nombre = mapa.get(c.responsable_id) if c.responsable_id else None
        por_reunion[c.reunion_id].append(o)
    salida = []
    for r in reuniones:
        o = s.ReunionOut.model_validate(r)
        o.compromisos = sorted(por_reunion[r.id], key=lambda x: x.fecha_compromiso)
        salida.append(o)
    return salida


async def listar_reuniones(
    session: AsyncSession, principal: Principal, comite_id: uuid.UUID
) -> list[s.ReunionOut]:
    await _comite_visible(session, principal, comite_id)
    reuniones = await crud.listar(
        session, Reunion, Reunion.comite_id == comite_id, orden=Reunion.fecha.desc()
    )
    return await _reuniones_out(session, reuniones)


async def registrar_reunion(
    session: AsyncSession, principal: Principal, comite_id: uuid.UUID, datos: s.ReunionIn, hoy: date
) -> s.ReunionOut:
    comite = await _comite_editable(session, principal, comite_id)
    if datos.fecha > hoy:
        raise ReglaNegocio("Se registran reuniones ya realizadas")
    miembros = _activos(
        list(await session.scalars(select(Miembro).where(Miembro.comite_id == comite.id))), datos.fecha
    )
    ids = {m.id for m in miembros}
    presentes = set(datos.asistentes)
    if not presentes <= ids:
        raise ReglaNegocio("Hay asistentes que no son miembros del comité en esa fecha")
    principales = [m for m in miembros if m.calidad == Calidad.PRINCIPAL]
    # Quórum: la mitad más uno de los miembros principales (un suplente cuenta si asiste).
    asistentes_validos = len(presentes)
    quorum = bool(principales) and asistentes_validos >= len(principales) // 2 + 1
    reunion = Reunion(
        comite_id=comite.id,
        fecha=datos.fecha,
        extraordinaria=datos.extraordinaria,
        asistentes=[str(x) for x in datos.asistentes],
        quorum=quorum,
        acta=datos.acta,
    )
    session.add(reunion)
    await session.flush()
    for c in datos.compromisos:
        session.add(Compromiso(reunion_id=reunion.id, **c.model_dump()))
    await session.commit()
    return (await _reuniones_out(session, [reunion]))[0]


async def cumplir_compromiso(
    session: AsyncSession, principal: Principal, compromiso_id: uuid.UUID, datos: s.CumplirIn
) -> None:
    c = await crud.obtener(session, Compromiso, compromiso_id, "Compromiso")
    reunion = await session.get(Reunion, c.reunion_id)
    await _comite_editable(session, principal, reunion.comite_id)
    if c.cumplido_el:
        raise ReglaNegocio("El compromiso ya está cumplido")
    c.cumplido_el, c.evidencia = datos.cumplido_el, datos.evidencia
    await session.commit()


# ======================= casos de convivencia (Ley 1010/2006) =======================


async def listar_casos(session: AsyncSession, empresa_id: uuid.UUID) -> list[CasoConvivencia]:
    return list(
        await session.scalars(
            select(CasoConvivencia)
            .join(Comite, Comite.id == CasoConvivencia.comite_id)
            .where(Comite.empresa_id == empresa_id)
            .order_by(CasoConvivencia.fecha_recepcion.desc())
        )
    )


async def radicar(session: AsyncSession, datos: s.CasoIn) -> CasoConvivencia:
    comite = await crud.obtener(session, Comite, datos.comite_id, "Comité")
    if comite.tipo != TipoComite.CONVIVENCIA:
        raise ReglaNegocio("Los casos se radican ante el Comité de Convivencia Laboral")
    anio = datos.fecha_recepcion.year
    n = await session.scalar(
        select(func.count()).where(
            CasoConvivencia.comite_id == comite.id, CasoConvivencia.radicado.like(f"CCL-{anio}-%")
        )
    )
    caso = CasoConvivencia(
        comite_id=comite.id,
        radicado=f"CCL-{anio}-{(n or 0) + 1:03d}",
        fecha_recepcion=datos.fecha_recepcion,
        estado=EstadoCaso.RECIBIDO,
        descripcion=datos.descripcion,
        partes=datos.partes,
    )
    return await crud.guardar(session, caso, "Radicado duplicado, intente de nuevo")


async def actuar(session: AsyncSession, caso_id: uuid.UUID, datos: s.ActuacionIn) -> CasoConvivencia:
    caso = await crud.obtener(session, CasoConvivencia, caso_id, "Caso")
    if caso.estado in ESTADOS_CERRADOS:
        raise ReglaNegocio("El caso está cerrado")
    if datos.fecha < caso.fecha_recepcion:
        raise ReglaNegocio("La actuación es anterior a la recepción del caso")
    previo = f"{caso.actuaciones}\n\n" if caso.actuaciones else ""
    caso.actuaciones = f"{previo}[{datos.fecha}] {datos.estado.value}: {datos.actuacion}"
    caso.estado = datos.estado
    if datos.estado in ESTADOS_CERRADOS:
        caso.fecha_cierre = datos.fecha
    await session.commit()
    return caso
