"""Desempeño: ciclos, lanzamiento 90/180/360, calificación, consolidación, calibración, brechas y
evaluación del periodo de prueba."""

import uuid
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.desempeno import calculo
from app.modules.desempeno import schemas as s
from app.modules.desempeno.models import (
    Brecha,
    Calificacion,
    Ciclo,
    Competencia,
    CompetenciaCargo,
    EstadoCiclo,
    EstadoEvaluacion,
    Evaluacion,
    EvaluacionEvaluador,
    Metodologia,
    Objetivo,
    Relacion,
    TipoCiclo,
)
from app.modules.formacion.models import Convocatoria, Curso, EstadoSesion, Sesion
from app.modules.organizacion.models import Cargo
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.tiempos.comun import nombres
from app.shared import crud
from app.shared.types import ahora_utc

MAX_PARES = 3
MAX_COLABORADORES = 3
DIAS_ALERTA_PERIODO_PRUEBA = 15

_RELACIONES_METODOLOGIA = {
    Metodologia.G90: {Relacion.JEFE},
    Metodologia.G180: {Relacion.JEFE, Relacion.AUTO},
    Metodologia.G360: {Relacion.JEFE, Relacion.AUTO, Relacion.PAR, Relacion.COLABORADOR},
}

# ======================= catálogo =======================


async def listar_competencias(session: AsyncSession, empresa_id: uuid.UUID) -> list[Competencia]:
    return await crud.listar(
        session,
        Competencia,
        Competencia.empresa_id == empresa_id,
        Competencia.deleted_at.is_(None),
        orden=Competencia.nombre,
    )


async def crear_competencia(session: AsyncSession, datos: s.CompetenciaIn) -> Competencia:
    return await crud.guardar(session, Competencia(**datos.model_dump()), "Competencia duplicada")


async def listar_matriz(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.CompetenciaCargoOut]:
    filas = await session.execute(
        select(CompetenciaCargo, Cargo.nombre, Competencia.nombre)
        .join(Cargo, Cargo.id == CompetenciaCargo.cargo_id)
        .join(Competencia, Competencia.id == CompetenciaCargo.competencia_id)
        .where(Competencia.empresa_id == empresa_id, Competencia.deleted_at.is_(None))
        .order_by(Cargo.nombre, Competencia.nombre)
    )
    return [
        s.CompetenciaCargoOut(
            id=m.id,
            cargo_id=m.cargo_id,
            cargo_nombre=cargo,
            competencia_id=m.competencia_id,
            competencia_nombre=comp,
            nivel_esperado=m.nivel_esperado,
        )
        for m, cargo, comp in filas
    ]


async def asignar_competencia(session: AsyncSession, datos: s.CompetenciaCargoIn) -> None:
    competencia = await crud.obtener(session, Competencia, datos.competencia_id, "Competencia")
    cargo = await crud.obtener(session, Cargo, datos.cargo_id, "Cargo")
    if cargo.empresa_id != competencia.empresa_id:
        raise ReglaNegocio("El cargo y la competencia son de empresas distintas")
    await crud.guardar(session, CompetenciaCargo(**datos.model_dump()), "El cargo ya tiene esa competencia")


async def quitar_competencia(session: AsyncSession, fila_id: uuid.UUID) -> None:
    await session.delete(await crud.obtener(session, CompetenciaCargo, fila_id, "Fila"))
    await session.commit()


async def _competencias_cargo(session: AsyncSession, cargo_id: uuid.UUID) -> list[tuple[Competencia, int]]:
    filas = await session.execute(
        select(Competencia, CompetenciaCargo.nivel_esperado)
        .join(CompetenciaCargo, CompetenciaCargo.competencia_id == Competencia.id)
        .where(CompetenciaCargo.cargo_id == cargo_id, Competencia.deleted_at.is_(None))
        .order_by(Competencia.nombre)
    )
    return [(c, n) for c, n in filas]


# ======================= ciclos =======================


def _pesos(datos: s.CicloIn) -> dict:
    if datos.peso_objetivos + datos.peso_competencias != 100:
        raise ReglaNegocio("Los pesos de objetivos y competencias deben sumar 100")
    return {
        "objetivos": float(datos.peso_objetivos),
        "competencias": float(datos.peso_competencias),
        "relaciones": calculo.PESOS_POR_METODOLOGIA[datos.metodologia.value],
    }


async def _ciclos_out(session: AsyncSession, ciclos: list[Ciclo]) -> list[s.CicloOut]:
    conteos = {
        c: (t, h)
        for c, t, h in await session.execute(
            select(
                Evaluacion.ciclo_id,
                func.count(),
                func.count().filter(Evaluacion.estado != EstadoEvaluacion.EN_CURSO),
            )
            .where(Evaluacion.ciclo_id.in_([c.id for c in ciclos]))
            .group_by(Evaluacion.ciclo_id)
        )
    }
    salida = []
    for c in ciclos:
        o = s.CicloOut.model_validate(c)
        o.evaluaciones, o.completadas = conteos.get(c.id, (0, 0))
        salida.append(o)
    return salida


async def listar_ciclos(session: AsyncSession, empresa_id: uuid.UUID) -> list[s.CicloOut]:
    ciclos = await crud.listar(
        session,
        Ciclo,
        Ciclo.empresa_id == empresa_id,
        Ciclo.tipo != TipoCiclo.PERIODO_PRUEBA,
        orden=Ciclo.desde.desc(),
    )
    return await _ciclos_out(session, ciclos)


async def crear_ciclo(session: AsyncSession, datos: s.CicloIn) -> s.CicloOut:
    if datos.hasta < datos.desde:
        raise ReglaNegocio("El ciclo termina antes de empezar")
    if datos.tipo == TipoCiclo.PERIODO_PRUEBA:
        raise ReglaNegocio("El periodo de prueba se evalúa desde la lista de periodos de prueba")
    ciclo = Ciclo(
        **datos.model_dump(exclude={"peso_objetivos", "peso_competencias"}),
        pesos=_pesos(datos),
        estado=EstadoCiclo.BORRADOR,
    )
    session.add(ciclo)
    await session.commit()
    return (await _ciclos_out(session, [ciclo]))[0]


async def _poblacion(
    session: AsyncSession, empresa_id: uuid.UUID, area_ids: list[uuid.UUID]
) -> list[tuple[Contrato, Colaborador]]:
    consulta = (
        select(Contrato, Colaborador)
        .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
        .where(
            Contrato.empresa_id == empresa_id,
            Contrato.estado == EstadoContrato.VIGENTE,
            Colaborador.estado == EstadoColaborador.ACTIVO,
        )
        .order_by(Colaborador.apellidos, Colaborador.nombres)
    )
    if area_ids:
        consulta = consulta.where(Contrato.area_id.in_(area_ids))
    return [(k, c) for k, c in await session.execute(consulta)]


async def lanzar(session: AsyncSession, ciclo_id: uuid.UUID, datos: s.LanzarIn) -> s.LanzarOut:
    ciclo = await crud.obtener(session, Ciclo, ciclo_id, "Ciclo")
    if ciclo.estado != EstadoCiclo.BORRADOR:
        raise ReglaNegocio("El ciclo ya fue lanzado")
    poblacion = await _poblacion(session, ciclo.empresa_id, datos.area_ids)
    # Jefes y equipos se toman de toda la empresa, aunque la población sea un área.
    todos = await _poblacion(session, ciclo.empresa_id, [])
    jefe_de = {c.id: k.jefe_inmediato_id for k, c in todos}
    relaciones = _RELACIONES_METODOLOGIA[ciclo.metodologia]
    omitidos: list[s.Omitido] = []
    creadas = 0
    for contrato, colaborador in poblacion:
        nombre = f"{colaborador.nombres} {colaborador.apellidos}"
        if not await _competencias_cargo(session, contrato.cargo_id):
            omitidos.append(
                s.Omitido(colaborador_nombre=nombre, motivo="Su cargo no tiene competencias asignadas")
            )
            continue
        jefe = contrato.jefe_inmediato_id
        if jefe is None or jefe not in jefe_de:
            omitidos.append(
                s.Omitido(colaborador_nombre=nombre, motivo="Sin jefe inmediato activo en el contrato")
            )
            continue
        evaluadores = {jefe: Relacion.JEFE}
        if Relacion.AUTO in relaciones:
            evaluadores.setdefault(colaborador.id, Relacion.AUTO)
        if Relacion.PAR in relaciones:
            pares = [c for c, j in jefe_de.items() if j == jefe and c != colaborador.id][:MAX_PARES]
            for p in pares:
                evaluadores.setdefault(p, Relacion.PAR)
        if Relacion.COLABORADOR in relaciones:
            equipo = [c for c, j in jefe_de.items() if j == colaborador.id][:MAX_COLABORADORES]
            for e in equipo:
                evaluadores.setdefault(e, Relacion.COLABORADOR)
        evaluacion = Evaluacion(
            ciclo_id=ciclo.id,
            evaluado_id=colaborador.id,
            contrato_id=contrato.id,
            cargo_id=contrato.cargo_id,
            jefe_id=jefe,
            estado=EstadoEvaluacion.EN_CURSO,
        )
        evaluacion.evaluadores = [
            EvaluacionEvaluador(evaluador_id=e, relacion=r, completada=False) for e, r in evaluadores.items()
        ]
        evaluacion.objetivos = []
        session.add(evaluacion)
        creadas += 1
    if not creadas:
        raise ReglaNegocio(
            "Nadie de la población puede ser evaluado",
            codigo="poblacion_vacia",
            detalle=[f"{o.colaborador_nombre}: {o.motivo}" for o in omitidos],
        )
    ciclo.estado = EstadoCiclo.ABIERTO
    await session.commit()
    return s.LanzarOut(evaluaciones=creadas, omitidos=omitidos)


async def cerrar_ciclo(session: AsyncSession, ciclo_id: uuid.UUID) -> s.CicloOut:
    ciclo = await crud.obtener(session, Ciclo, ciclo_id, "Ciclo")
    if ciclo.estado != EstadoCiclo.ABIERTO:
        raise ReglaNegocio("Solo se cierra un ciclo abierto")
    pendientes = await session.scalar(
        select(func.count()).where(
            Evaluacion.ciclo_id == ciclo.id, Evaluacion.estado == EstadoEvaluacion.EN_CURSO
        )
    )
    if pendientes:
        raise ReglaNegocio(
            f"Faltan {pendientes} evaluaciones por consolidar", codigo="evaluaciones_pendientes"
        )
    ciclo.estado = EstadoCiclo.CERRADO
    await session.commit()
    return (await _ciclos_out(session, [ciclo]))[0]


# ======================= evaluaciones =======================


async def _resumenes(session: AsyncSession, evaluaciones: list[Evaluacion]) -> list[s.EvaluacionResumen]:
    if not evaluaciones:
        return []
    ciclos = {
        c.id: c
        for c in await session.scalars(select(Ciclo).where(Ciclo.id.in_({e.ciclo_id for e in evaluaciones})))
    }
    nombres_col = await nombres(
        session, {e.evaluado_id for e in evaluaciones} | {e.jefe_id for e in evaluaciones if e.jefe_id}
    )
    cargos = dict(
        (
            await session.execute(
                select(Cargo.id, Cargo.nombre).where(Cargo.id.in_({e.cargo_id for e in evaluaciones}))
            )
        ).all()
    )
    return [
        s.EvaluacionResumen(
            id=e.id,
            ciclo_id=e.ciclo_id,
            ciclo_nombre=ciclos[e.ciclo_id].nombre,
            tipo=ciclos[e.ciclo_id].tipo,
            evaluado_id=e.evaluado_id,
            evaluado_nombre=nombres_col.get(e.evaluado_id, ""),
            cargo_nombre=cargos.get(e.cargo_id),
            jefe_nombre=nombres_col.get(e.jefe_id) if e.jefe_id else None,
            estado=e.estado,
            evaluadores_total=len(e.evaluadores),
            evaluadores_completos=sum(x.completada for x in e.evaluadores),
            puntaje_final=e.puntaje_final,
            decision=e.decision,
        )
        for e in evaluaciones
    ]


async def evaluaciones_ciclo(session: AsyncSession, ciclo_id: uuid.UUID) -> list[s.EvaluacionResumen]:
    await crud.obtener(session, Ciclo, ciclo_id, "Ciclo")
    evaluaciones = list(await session.scalars(select(Evaluacion).where(Evaluacion.ciclo_id == ciclo_id)))
    salida = await _resumenes(session, evaluaciones)
    return sorted(salida, key=lambda x: x.evaluado_nombre)


def _gestiona(principal: Principal) -> bool:
    return principal.tiene("desempeno:gestionar", Alcance.EMPRESA)


def _es_jefe(principal: Principal, e: Evaluacion) -> bool:
    return principal.colaborador_id is not None and principal.colaborador_id == e.jefe_id


async def _evaluacion_editable(
    session: AsyncSession, principal: Principal, evaluacion_id: uuid.UUID
) -> Evaluacion:
    e = await crud.obtener(session, Evaluacion, evaluacion_id, "Evaluación")
    if not (_gestiona(principal) or _es_jefe(principal, e)):
        raise Prohibido("Solo el jefe inmediato o Talento Humano gestionan esta evaluación")
    ciclo = await session.get(Ciclo, e.ciclo_id)
    if ciclo.estado != EstadoCiclo.ABIERTO or e.estado != EstadoEvaluacion.EN_CURSO:
        raise ReglaNegocio("La evaluación ya no se puede modificar")
    return e


async def _calcular(session: AsyncSession, e: Evaluacion, ciclo: Ciclo) -> calculo.ResultadoEvaluacion:
    esperados = {c.id: n for c, n in await _competencias_cargo(session, e.cargo_id)}
    notas = [
        calculo.Nota(ev.relacion.value, cal.competencia_id, cal.puntaje)
        for ev in e.evaluadores
        if ev.completada
        for cal in ev.calificaciones
    ]
    por_relacion = Counter(ev.relacion.value for ev in e.evaluadores if ev.completada)
    return calculo.calcular(
        notas,
        dict(por_relacion),
        esperados,
        ciclo.escala_max,
        ciclo.pesos["relaciones"],
        [(o.peso, o.cumplimiento_pct) for o in e.objetivos],
        Decimal(str(ciclo.pesos["objetivos"])),
        Decimal(str(ciclo.pesos["competencias"])),
    )


async def detalle(
    session: AsyncSession, principal: Principal, evaluacion_id: uuid.UUID
) -> s.EvaluacionDetalle:
    e = await crud.obtener(session, Evaluacion, evaluacion_id, "Evaluación")
    es_evaluado = principal.colaborador_id == e.evaluado_id
    if not (
        _gestiona(principal)
        or _es_jefe(principal, e)
        or (es_evaluado and e.estado != EstadoEvaluacion.EN_CURSO)
    ):
        raise Prohibido("No tiene acceso a esta evaluación")
    ciclo = await session.get(Ciclo, e.ciclo_id)
    resumen = (await _resumenes(session, [e]))[0]
    resultado = await _calcular(session, e, ciclo)
    competencias = {c.id: c.nombre for c in await listar_competencias(session, ciclo.empresa_id)}
    nombres_eval = await nombres(session, {x.evaluador_id for x in e.evaluadores})
    brechas = list(await session.scalars(select(Brecha).where(Brecha.evaluacion_id == e.id)))
    cursos = dict(
        (
            await session.execute(
                select(Curso.id, Curso.nombre).where(
                    Curso.id.in_({b.curso_sugerido_id for b in brechas if b.curso_sugerido_id})
                )
            )
        ).all()
    )
    brechas_out = []
    for b in brechas:
        o = s.BrechaOut.model_validate(b)
        o.competencia_nombre = competencias.get(b.competencia_id, "")
        o.curso_nombre = cursos.get(b.curso_sugerido_id)
        brechas_out.append(o)
    return s.EvaluacionDetalle(
        **resumen.model_dump(),
        escala_max=ciclo.escala_max,
        metodologia=ciclo.metodologia,
        pesos=ciclo.pesos,
        puntaje_competencias=e.puntaje_competencias
        if e.estado != EstadoEvaluacion.EN_CURSO
        else resultado.puntaje_competencias,
        puntaje_objetivos=e.puntaje_objetivos
        if e.estado != EstadoEvaluacion.EN_CURSO
        else resultado.puntaje_objetivos,
        puntaje_calculado=e.puntaje_calculado
        if e.estado != EstadoEvaluacion.EN_CURSO
        else resultado.puntaje_final,
        comentario_calibracion=e.comentario_calibracion,
        retroalimentacion=e.retroalimentacion,
        evaluadores=[
            s.EvaluadorOut(
                id=x.id,
                relacion=x.relacion,
                # Pares y colaboradores no se nombran: su calificación debe poder ser franca.
                evaluador_nombre=nombres_eval.get(x.evaluador_id)
                if x.relacion in (Relacion.JEFE, Relacion.AUTO)
                else None,
                completada=x.completada,
            )
            for x in sorted(e.evaluadores, key=lambda x: x.relacion.value)
        ],
        competencias=[
            s.CompetenciaResultado(
                competencia_id=c.competencia_id,
                nombre=competencias.get(c.competencia_id, ""),
                nivel_esperado=c.esperado,
                nivel=c.nivel,
                por_relacion=c.por_relacion,
                brecha=c.brecha,
            )
            for c in resultado.competencias
        ],
        objetivos=[s.ObjetivoOut.model_validate(o) for o in e.objetivos],
        brechas=brechas_out,
        puede_gestionar=_gestiona(principal) or _es_jefe(principal, e),
    )


async def definir_objetivos(
    session: AsyncSession, principal: Principal, evaluacion_id: uuid.UUID, datos: s.ObjetivosIn
) -> s.EvaluacionDetalle:
    e = await _evaluacion_editable(session, principal, evaluacion_id)
    if datos.objetivos and sum(o.peso for o in datos.objetivos) != 100:
        raise ReglaNegocio("Los pesos de los objetivos deben sumar 100")
    for o in list(e.objetivos):
        await session.delete(o)
    e.objetivos = [Objetivo(orden=i, **o.model_dump()) for i, o in enumerate(datos.objetivos, start=1)]
    await session.commit()
    await session.refresh(e)
    return await detalle(session, principal, e.id)


async def resultado_objetivo(
    session: AsyncSession, principal: Principal, objetivo_id: uuid.UUID, datos: s.ResultadoObjetivoIn
) -> None:
    o = await crud.obtener(session, Objetivo, objetivo_id, "Objetivo")
    await _evaluacion_editable(session, principal, o.evaluacion_id)
    o.resultado, o.cumplimiento_pct = datos.resultado, datos.cumplimiento_pct
    await session.commit()


async def consolidar(
    session: AsyncSession, principal: Principal, evaluacion_id: uuid.UUID, datos: s.ConsolidarIn
) -> s.EvaluacionDetalle:
    e = await _evaluacion_editable(session, principal, evaluacion_id)
    ciclo = await session.get(Ciclo, e.ciclo_id)
    pendientes = [x for x in e.evaluadores if not x.completada]
    jefe = next((x for x in e.evaluadores if x.relacion == Relacion.JEFE), None)
    if jefe is None or not jefe.completada:
        raise ReglaNegocio("Falta la calificación del jefe inmediato", codigo="falta_jefe")
    if pendientes and not (datos.forzar and _gestiona(principal)):
        raise ReglaNegocio(
            f"Faltan {len(pendientes)} evaluadores por calificar",
            codigo="evaluadores_pendientes",
        )
    if e.objetivos and any(o.cumplimiento_pct is None for o in e.objetivos):
        raise ReglaNegocio(
            "Registre el cumplimiento de todos los objetivos", codigo="objetivos_sin_resultado"
        )
    if ciclo.tipo == TipoCiclo.PERIODO_PRUEBA and datos.decision is None:
        raise ReglaNegocio(
            "Indique si el colaborador continúa después del periodo de prueba", codigo="falta_decision"
        )
    r = await _calcular(session, e, ciclo)
    e.puntaje_competencias, e.puntaje_objetivos = r.puntaje_competencias, r.puntaje_objetivos
    e.puntaje_calculado = e.puntaje_final = r.puntaje_final
    e.retroalimentacion = datos.retroalimentacion
    e.decision = datos.decision
    e.estado = EstadoEvaluacion.COMPLETADA
    for c in r.competencias:
        if c.brecha:
            session.add(
                Brecha(
                    evaluacion_id=e.id,
                    competencia_id=c.competencia_id,
                    nivel_esperado=c.esperado,
                    nivel_obtenido=c.nivel,
                )
            )
    await session.commit()
    return await detalle(session, principal, e.id)


async def calibrar(
    session: AsyncSession, principal: Principal, evaluacion_id: uuid.UUID, datos: s.CalibrarIn
) -> s.EvaluacionDetalle:
    e = await crud.obtener(session, Evaluacion, evaluacion_id, "Evaluación")
    if e.estado == EstadoEvaluacion.EN_CURSO:
        raise ReglaNegocio("Primero se consolida la evaluación")
    ciclo = await session.get(Ciclo, e.ciclo_id)
    if ciclo.estado == EstadoCiclo.CERRADO:
        raise ReglaNegocio("El ciclo está cerrado")
    e.puntaje_final = datos.puntaje_final.quantize(calculo.DOS)
    e.comentario_calibracion = datos.comentario
    e.estado = EstadoEvaluacion.CALIBRADA
    await session.commit()
    return await detalle(session, principal, e.id)


# ======================= brechas → formación =======================


async def actualizar_brecha(session: AsyncSession, brecha_id: uuid.UUID, datos: s.BrechaIn) -> None:
    b = await crud.obtener(session, Brecha, brecha_id, "Brecha")
    if datos.curso_sugerido_id:
        await crud.obtener(session, Curso, datos.curso_sugerido_id, "Curso")
    b.curso_sugerido_id = datos.curso_sugerido_id
    b.plan_accion = datos.plan_accion
    await session.commit()


async def convocar(session: AsyncSession, brecha_id: uuid.UUID, datos: s.ConvocarIn) -> None:
    """Inscribe al evaluado en una sesión programada del curso sugerido para cerrar la brecha."""
    b = await crud.obtener(session, Brecha, brecha_id, "Brecha")
    if b.curso_sugerido_id is None:
        raise ReglaNegocio("Asigne primero un curso a la brecha")
    if b.convocatoria_id is not None:
        raise Conflicto("La brecha ya tiene una convocatoria")
    sesion = await crud.obtener(session, Sesion, datos.sesion_id, "Sesión")
    if sesion.curso_id != b.curso_sugerido_id:
        raise ReglaNegocio("La sesión no es del curso sugerido")
    if sesion.estado != EstadoSesion.PROGRAMADA:
        raise ReglaNegocio("La sesión no está programada")
    e = await session.get(Evaluacion, b.evaluacion_id)
    convocatoria = await session.scalar(
        select(Convocatoria).where(
            Convocatoria.sesion_id == sesion.id, Convocatoria.colaborador_id == e.evaluado_id
        )
    )
    if convocatoria is None:
        convocatoria = Convocatoria(sesion_id=sesion.id, colaborador_id=e.evaluado_id)
        session.add(convocatoria)
        await session.flush()
    b.convocatoria_id = convocatoria.id
    await session.commit()


# ======================= evaluador =======================


async def mis_evaluaciones(session: AsyncSession, principal: Principal) -> list[s.MiEvaluacion]:
    if principal.colaborador_id is None:
        return []
    filas = (
        await session.execute(
            select(EvaluacionEvaluador, Evaluacion, Ciclo)
            .join(Evaluacion, Evaluacion.id == EvaluacionEvaluador.evaluacion_id)
            .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
            .where(
                EvaluacionEvaluador.evaluador_id == principal.colaborador_id,
                Ciclo.estado == EstadoCiclo.ABIERTO,
                Evaluacion.estado == EstadoEvaluacion.EN_CURSO,
            )
            .order_by(Ciclo.hasta)
        )
    ).all()
    nombres_col = await nombres(session, {e.evaluado_id for _, e, _ in filas})
    salida = []
    for fila, e, ciclo in filas:
        comps = await _competencias_cargo(session, e.cargo_id)
        salida.append(
            s.MiEvaluacion(
                fila_id=fila.id,
                evaluacion_id=e.id,
                ciclo_nombre=ciclo.nombre,
                hasta=ciclo.hasta,
                evaluado_nombre=nombres_col.get(e.evaluado_id, ""),
                relacion=fila.relacion,
                completada=fila.completada,
                escala_max=ciclo.escala_max,
                competencias=[
                    s.CompetenciaAEvaluar(
                        id=c.id, nombre=c.nombre, descripcion=c.descripcion, nivel_esperado=n
                    )
                    for c, n in comps
                ],
            )
        )
    return salida


async def calificar(
    session: AsyncSession, principal: Principal, fila_id: uuid.UUID, datos: s.CalificarIn
) -> None:
    fila = await crud.obtener(session, EvaluacionEvaluador, fila_id, "Evaluación")
    if principal.colaborador_id != fila.evaluador_id:
        raise Prohibido("Esta evaluación está asignada a otra persona")
    e = await session.get(Evaluacion, fila.evaluacion_id)
    ciclo = await session.get(Ciclo, e.ciclo_id)
    if ciclo.estado != EstadoCiclo.ABIERTO or e.estado != EstadoEvaluacion.EN_CURSO:
        raise ReglaNegocio("La evaluación ya está cerrada")
    if fila.completada:
        raise Conflicto("Ya envió esta evaluación")
    esperadas = {c.id for c, _ in await _competencias_cargo(session, e.cargo_id)}
    recibidas = {n.competencia_id for n in datos.calificaciones}
    if recibidas != esperadas or len(recibidas) != len(datos.calificaciones):
        raise ReglaNegocio(
            "Califique cada competencia del cargo una sola vez", codigo="competencias_incompletas"
        )
    if any(n.puntaje > ciclo.escala_max for n in datos.calificaciones):
        raise ReglaNegocio(f"La escala va de 1 a {ciclo.escala_max}")
    fila.calificaciones = [Calificacion(**n.model_dump()) for n in datos.calificaciones]
    fila.completada, fila.completada_at = True, ahora_utc()
    await session.commit()


async def mis_resultados(session: AsyncSession, principal: Principal) -> list[s.EvaluacionResumen]:
    if principal.colaborador_id is None:
        return []
    evaluaciones = list(
        await session.scalars(
            select(Evaluacion).where(
                Evaluacion.evaluado_id == principal.colaborador_id,
                Evaluacion.estado != EstadoEvaluacion.EN_CURSO,
            )
        )
    )
    return await _resumenes(session, evaluaciones)


async def a_cargo(session: AsyncSession, principal: Principal) -> list[s.EvaluacionResumen]:
    """Evaluaciones en curso de las que el usuario es jefe inmediato (objetivos, consolidación)."""
    if principal.colaborador_id is None:
        return []
    evaluaciones = list(
        await session.scalars(
            select(Evaluacion)
            .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
            .where(Evaluacion.jefe_id == principal.colaborador_id, Ciclo.estado == EstadoCiclo.ABIERTO)
        )
    )
    return await _resumenes(session, evaluaciones)


# ======================= periodo de prueba =======================


async def periodos_prueba(session: AsyncSession, empresa_id: uuid.UUID, hoy: date) -> list[s.PeriodoPrueba]:
    """Contratos vigentes cuyo periodo de prueba no ha terminado o terminó hace poco."""
    filas = (
        await session.execute(
            select(Contrato, Colaborador, Cargo.nombre)
            .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
            .join(Cargo, Cargo.id == Contrato.cargo_id)
            .where(
                Contrato.empresa_id == empresa_id,
                Contrato.estado == EstadoContrato.VIGENTE,
                Contrato.periodo_prueba_dias > 0,
            )
        )
    ).all()
    candidatos = []
    for k, c, cargo in filas:
        fin = calculo.fin_periodo_prueba(k.fecha_inicio, k.periodo_prueba_dias)
        if fin is not None and fin >= hoy - timedelta(days=30):
            candidatos.append((k, c, cargo, fin))
    evaluaciones = {
        e.contrato_id: e
        for e in await session.scalars(
            select(Evaluacion)
            .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
            .where(
                Ciclo.tipo == TipoCiclo.PERIODO_PRUEBA,
                Evaluacion.contrato_id.in_([k.id for k, *_ in candidatos]),
            )
        )
    }
    jefes = await nombres(session, {k.jefe_inmediato_id for k, *_ in candidatos if k.jefe_inmediato_id})
    salida = [
        s.PeriodoPrueba(
            contrato_id=k.id,
            contrato_numero=k.numero,
            colaborador_id=c.id,
            colaborador_nombre=f"{c.nombres} {c.apellidos}",
            cargo_nombre=cargo,
            jefe_nombre=jefes.get(k.jefe_inmediato_id),
            inicio=k.fecha_inicio,
            fin=fin,
            dias_restantes=(fin - hoy).days,
            evaluacion_id=evaluaciones[k.id].id if k.id in evaluaciones else None,
            estado=evaluaciones[k.id].estado if k.id in evaluaciones else None,
            decision=evaluaciones[k.id].decision if k.id in evaluaciones else None,
        )
        for k, c, cargo, fin in candidatos
    ]
    return sorted(salida, key=lambda x: x.fin)


async def evaluar_periodo_prueba(
    session: AsyncSession, contrato_id: uuid.UUID, hoy: date
) -> s.EvaluacionResumen:
    """Abre la evaluación del periodo de prueba (90°: la hace el jefe inmediato)."""
    contrato = await crud.obtener(session, Contrato, contrato_id, "Contrato")
    if contrato.estado != EstadoContrato.VIGENTE:
        raise ReglaNegocio("El contrato no está vigente")
    fin = calculo.fin_periodo_prueba(contrato.fecha_inicio, contrato.periodo_prueba_dias)
    if fin is None:
        raise ReglaNegocio("El contrato no tiene periodo de prueba")
    if contrato.jefe_inmediato_id is None:
        raise ReglaNegocio("El contrato no tiene jefe inmediato que evalúe", codigo="sin_jefe")
    if not await _competencias_cargo(session, contrato.cargo_id):
        raise ReglaNegocio("El cargo no tiene competencias asignadas", codigo="cargo_sin_competencias")
    existente = await session.scalar(
        select(Evaluacion)
        .join(Ciclo, Ciclo.id == Evaluacion.ciclo_id)
        .where(Ciclo.tipo == TipoCiclo.PERIODO_PRUEBA, Evaluacion.contrato_id == contrato.id)
    )
    if existente:
        raise Conflicto("El periodo de prueba ya tiene evaluación")
    colaborador = await session.get(Colaborador, contrato.colaborador_id)
    ciclo = Ciclo(
        empresa_id=contrato.empresa_id,
        nombre=f"Periodo de prueba — {colaborador.nombres} {colaborador.apellidos}",
        tipo=TipoCiclo.PERIODO_PRUEBA,
        metodologia=Metodologia.G90,
        desde=contrato.fecha_inicio,
        hasta=fin,
        escala_max=5,
        pesos={"objetivos": 0, "competencias": 100, "relaciones": calculo.PESOS_POR_METODOLOGIA["90"]},
        estado=EstadoCiclo.ABIERTO,
    )
    session.add(ciclo)
    await session.flush()
    evaluacion = Evaluacion(
        ciclo_id=ciclo.id,
        evaluado_id=contrato.colaborador_id,
        contrato_id=contrato.id,
        cargo_id=contrato.cargo_id,
        jefe_id=contrato.jefe_inmediato_id,
        estado=EstadoEvaluacion.EN_CURSO,
    )
    evaluacion.evaluadores = [
        EvaluacionEvaluador(evaluador_id=contrato.jefe_inmediato_id, relacion=Relacion.JEFE, completada=False)
    ]
    evaluacion.objetivos = []
    session.add(evaluacion)
    await session.commit()
    return (await _resumenes(session, [evaluacion]))[0]


async def alertas_periodo_prueba(
    session: AsyncSession, empresa_id: uuid.UUID, hoy: date
) -> list[s.PeriodoPrueba]:
    """Periodos de prueba que vencen en los próximos días sin evaluación consolidada."""
    return [
        p
        for p in await periodos_prueba(session, empresa_id, hoy)
        if 0 <= p.dias_restantes <= DIAS_ALERTA_PERIODO_PRUEBA
        and (p.estado is None or p.estado == EstadoEvaluacion.EN_CURSO)
    ]
