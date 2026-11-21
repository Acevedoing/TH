import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, NoEncontrado, ReglaNegocio
from app.core.rbac import Principal
from app.modules.ciclo_vida import service as ciclo_vida
from app.modules.contratos import schemas
from app.modules.contratos.models import Contrato, EstadoContrato, Otrosi, Prorroga, Terminacion
from app.modules.organizacion.models import Area, Cargo, CentroCosto, Sede
from app.modules.parametros.models import Smlmv
from app.modules.parametros.service import valor_vigente
from app.modules.personal.alcance import con_filtro
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.reglas_legales import contratos as reglas
from app.reglas_legales.codigos import CodigoParametro as C
from app.reglas_legales.contratos import CausalTerminacion, Periodo, TipoContrato
from app.shared import crud

_TIPOS_APRENDIZ = (TipoContrato.APRENDIZAJE, TipoContrato.PRACTICA_LABORAL)


# ---------- parámetros ----------


async def _num(session: AsyncSession, codigo: C, fecha: date) -> Decimal:
    return (await valor_vigente(session, codigo, fecha)).valor


async def _smlmv(session: AsyncSession, anio: int) -> Decimal:
    fila = await session.scalar(select(Smlmv).where(Smlmv.anio == anio))
    if fila is None:
        raise ReglaNegocio(f"No está registrado el SMLMV de {anio}", codigo="smlmv_no_registrado")
    return fila.valor


async def _params(session: AsyncSession, fecha: date) -> reglas.ParamsContrato:
    try:
        tope = int(await _num(session, C.CONTRATO_FIJO_MAX_ANIOS, fecha))
    except NoEncontrado:
        tope = None
    try:
        return reglas.ParamsContrato(
            smlmv=await _smlmv(session, fecha.year),
            salario_integral_min_smlmv=await _num(session, C.SALARIO_INTEGRAL_MIN_SMLMV, fecha),
            jornada_max_semanal=await _num(session, C.JORNADA_MAX_SEMANAL_H, fecha),
            periodo_prueba_max_dias=int(await _num(session, C.PERIODO_PRUEBA_MAX_DIAS, fecha)),
            contrato_fijo_max_anios=tope,
        )
    except NoEncontrado as exc:
        # Contrato histórico anterior a la carga de parámetros: es un dato faltante, no un recurso inexistente.
        raise ReglaNegocio(exc.mensaje, codigo="parametro_sin_vigencia") from exc


def _validar(contrato: Contrato, params: reglas.ParamsContrato) -> reglas.ResultadoValidacion:
    try:
        return reglas.validar_contrato(
            reglas.DatosContrato(
                tipo=contrato.tipo,
                fecha_inicio=contrato.fecha_inicio,
                fecha_fin=contrato.fecha_fin_pactada,
                descripcion_obra=contrato.descripcion_obra,
                salario=contrato.salario,
                tipo_salario=contrato.tipo_salario,
                horas_semanales=contrato.horas_semanales,
                periodo_prueba_dias=contrato.periodo_prueba_dias,
            ),
            params,
        )
    except reglas.ErrorContrato as exc:
        raise ReglaNegocio(
            "El contrato no cumple la normativa", codigo="contrato_invalido", detalle=exc.errores
        ) from exc


# ---------- consultas ----------


async def obtener_visible(session: AsyncSession, principal: Principal, contrato_id: uuid.UUID) -> Contrato:
    consulta = con_filtro(
        select(Contrato)
        .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
        .where(Contrato.id == contrato_id),
        principal,
        "contratos:leer",
    )
    contrato = await session.scalar(consulta)
    if contrato is None:
        raise NoEncontrado("Contrato no encontrado")
    return contrato


async def listar(
    session: AsyncSession,
    principal: Principal,
    colaborador_id: uuid.UUID | None,
    estado: EstadoContrato | None,
    tipo: TipoContrato | None,
) -> list[Contrato]:
    consulta = con_filtro(
        select(Contrato).join(Colaborador, Colaborador.id == Contrato.colaborador_id),
        principal,
        "contratos:leer",
    )
    if colaborador_id:
        consulta = consulta.where(Contrato.colaborador_id == colaborador_id)
    if estado:
        consulta = consulta.where(Contrato.estado == estado)
    if tipo:
        consulta = consulta.where(Contrato.tipo == tipo)
    return list(await session.scalars(consulta.order_by(Contrato.fecha_inicio.desc())))


async def _tope_fijo(session: AsyncSession, contrato: Contrato) -> int | None:
    """Tope acumulado (años) aplicable al contrato fijo según su fecha de inicio. None si el contrato
    inició antes de la primera vigencia registrada (régimen de transición sin parametrizar)."""
    try:
        return int(await _num(session, C.CONTRATO_FIJO_MAX_ANIOS, contrato.fecha_inicio))
    except NoEncontrado:
        return None


async def _tope_fijo_exigible(session: AsyncSession, contrato: Contrato) -> int:
    tope = await _tope_fijo(session, contrato)
    if tope is None:
        raise ReglaNegocio(
            f"No hay tope legal de duración parametrizado para contratos fijos iniciados el {contrato.fecha_inicio}. "
            "Defina el régimen de transición aplicable (vigencia de CONTRATO_FIJO_MAX_ANIOS) antes de prorrogar.",
            codigo="regimen_transicion_sin_definir",
        )
    return tope


def _vigente_fijo(contrato: Contrato) -> None:
    if contrato.estado != EstadoContrato.VIGENTE:
        raise ReglaNegocio("El contrato no está vigente")
    if contrato.tipo != TipoContrato.FIJO:
        raise ReglaNegocio("La operación solo aplica a contratos a término fijo")


def _periodos(contrato: Contrato) -> tuple[Periodo, list[Periodo]]:
    inicial = Periodo(contrato.fecha_inicio, contrato.fecha_fin_pactada)
    return inicial, [Periodo(p.fecha_inicio, p.fecha_fin) for p in contrato.prorrogas]


# ---------- creación ----------


async def _validar_organizacion(session: AsyncSession, empresa_id: uuid.UUID, contrato: Contrato) -> None:
    for modelo, campo, nombre in (
        (Cargo, "cargo_id", "Cargo"),
        (Area, "area_id", "Área"),
        (Sede, "sede_id", "Sede"),
        (CentroCosto, "centro_costo_id", "Centro de costo"),
    ):
        ref = getattr(contrato, campo)
        if ref is not None and (await crud.obtener(session, modelo, ref, nombre)).empresa_id != empresa_id:
            raise ReglaNegocio(f"{nombre} pertenece a otra empresa")
    if contrato.jefe_inmediato_id is not None:
        if contrato.jefe_inmediato_id == contrato.colaborador_id:
            raise ReglaNegocio("Un colaborador no puede ser su propio jefe inmediato")
        jefe = await crud.obtener(session, Colaborador, contrato.jefe_inmediato_id, "Jefe inmediato")
        if jefe.empresa_id != empresa_id:
            raise ReglaNegocio("El jefe inmediato pertenece a otra empresa")


async def _siguiente_numero(session: AsyncSession, empresa_id: uuid.UUID, anio: int) -> str:
    prefijo = f"CT-{anio}-"
    total = await session.scalar(
        select(func.count()).where(Contrato.empresa_id == empresa_id, Contrato.numero.like(f"{prefijo}%"))
    )
    return f"{prefijo}{(total or 0) + 1:05d}"


async def crear(session: AsyncSession, datos: schemas.ContratoCrear) -> schemas.ContratoOut:
    contrato, resultado = await crear_sin_confirmar(session, datos)
    await session.commit()
    salida = schemas.ContratoOut.model_validate(contrato)
    salida.advertencias = resultado.advertencias
    return salida


async def crear_sin_confirmar(
    session: AsyncSession, datos: schemas.ContratoCrear
) -> tuple[Contrato, reglas.ResultadoValidacion]:
    """Crea el contrato y el onboarding sin confirmar la transacción (la importación masiva confirma al final)."""
    colaborador = await crud.obtener(session, Colaborador, datos.colaborador_id, "Colaborador")
    if await session.scalar(
        select(Contrato.id).where(
            Contrato.colaborador_id == colaborador.id, Contrato.estado == EstadoContrato.VIGENTE
        )
    ):
        raise Conflicto("El colaborador ya tiene un contrato vigente; use un otrosí o termine el actual")

    contrato = Contrato(
        **datos.model_dump(),
        empresa_id=colaborador.empresa_id,
        fecha_fin_vigente=datos.fecha_fin_pactada,
        estado=EstadoContrato.VIGENTE,
    )
    await _validar_organizacion(session, colaborador.empresa_id, contrato)
    resultado = _validar(contrato, await _params(session, datos.fecha_inicio))
    contrato.numero = await _siguiente_numero(session, colaborador.empresa_id, datos.fecha_inicio.year)

    if colaborador.estado != EstadoColaborador.ACTIVO:
        colaborador.estado = EstadoColaborador.ACTIVO
        colaborador.fecha_ingreso_empresa = datos.fecha_inicio
        colaborador.fecha_retiro_empresa = None
    contrato.colaborador = colaborador
    contrato.prorrogas = []
    contrato.terminacion = None  # colecciones iniciales: evita carga perezosa al serializar
    session.add(contrato)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise Conflicto("Número de contrato duplicado, intente de nuevo") from exc
    await ciclo_vida.iniciar_onboarding(session, contrato)  # misma transacción que el contrato
    return contrato, resultado


# ---------- término fijo ----------


async def prorrogar(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID, fecha_fin: date
) -> Contrato:
    contrato = await obtener_visible(session, principal, contrato_id)
    _vigente_fijo(contrato)
    inicial, prorrogas = _periodos(contrato)
    max_anios = await _tope_fijo_exigible(session, contrato)
    try:
        nueva = reglas.validar_prorroga(inicial, prorrogas, fecha_fin, max_anios)
    except reglas.ErrorContrato as exc:
        raise ReglaNegocio("Prórroga no permitida", codigo="prorroga_invalida", detalle=exc.errores) from exc
    _agregar_prorroga(contrato, nueva, "pactada")
    await session.commit()
    return contrato


def _agregar_prorroga(contrato: Contrato, periodo: Periodo, origen: str) -> None:
    contrato.prorrogas.append(
        Prorroga(
            numero=len(contrato.prorrogas) + 1,
            fecha_inicio=periodo.inicio,
            fecha_fin=periodo.fin,
            origen=origen,
        )
    )
    contrato.fecha_fin_vigente = periodo.fin
    contrato.preaviso_notificado_el = None


async def registrar_preaviso(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID, fecha: date
) -> Contrato:
    contrato = await obtener_visible(session, principal, contrato_id)
    _vigente_fijo(contrato)
    if fecha > contrato.fecha_fin_vigente:
        raise ReglaNegocio("El preaviso no puede ser posterior al vencimiento")
    contrato.preaviso_notificado_el = fecha
    await session.commit()
    return contrato


async def procesar_vencimiento(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID, hoy: date
) -> Contrato:
    """Contrato fijo vencido sin preaviso oportuno: se prorroga automáticamente (CST art. 46) o,
    si superaría el tope acumulado, se convierte en indefinido."""
    contrato = await obtener_visible(session, principal, contrato_id)
    _vigente_fijo(contrato)
    if hoy <= contrato.fecha_fin_vigente:
        raise ReglaNegocio("El contrato aún no ha vencido")
    preaviso_dias = int(await _num(session, C.PREAVISO_FIJO_DIAS, contrato.fecha_fin_vigente))
    if reglas.preaviso_oportuno(contrato.preaviso_notificado_el, contrato.fecha_fin_vigente, preaviso_dias):
        raise ReglaNegocio("Hubo preaviso oportuno: registre la terminación por vencimiento del plazo")

    inicial, prorrogas = _periodos(contrato)
    max_anios = await _tope_fijo_exigible(session, contrato)
    propuesta = reglas.prorroga_automatica(inicial, prorrogas, max_anios)
    if propuesta.convertir_en_indefinido:
        session.add(
            Otrosi(
                contrato_id=contrato.id,
                vigente_desde=contrato.fecha_fin_vigente + timedelta(days=1),
                valor_anterior={
                    "tipo": contrato.tipo.value,
                    "fecha_fin_vigente": str(contrato.fecha_fin_vigente),
                },
                valor_nuevo={"tipo": TipoContrato.INDEFINIDO.value, "fecha_fin_vigente": None},
                descripcion=f"Conversión automática a término indefinido: se supera el tope de {max_anios} años",
            )
        )
        contrato.tipo = TipoContrato.INDEFINIDO
        contrato.fecha_fin_vigente = None
        contrato.preaviso_notificado_el = None
    else:
        _agregar_prorroga(contrato, propuesta.periodo, "automatica")
    await session.commit()
    return contrato


async def alertas(
    session: AsyncSession, principal: Principal, hoy: date, dias: int
) -> list[schemas.AlertaVencimiento]:
    consulta = con_filtro(
        select(Contrato)
        .join(Colaborador, Colaborador.id == Contrato.colaborador_id)
        .where(
            Contrato.tipo == TipoContrato.FIJO,
            Contrato.estado == EstadoContrato.VIGENTE,
            Contrato.fecha_fin_vigente <= hoy + timedelta(days=dias),
        ),
        principal,
        "contratos:leer",
    )
    resultado = []
    for contrato in await session.scalars(consulta.order_by(Contrato.fecha_fin_vigente)):
        fin = contrato.fecha_fin_vigente
        preaviso_dias = int(await _num(session, C.PREAVISO_FIJO_DIAS, fin))
        max_anios = await _tope_fijo(session, contrato)
        limite = reglas.fecha_limite_preaviso(fin, preaviso_dias)
        oportuno = reglas.preaviso_oportuno(contrato.preaviso_notificado_el, fin, preaviso_dias)
        inicial, prorrogas = _periodos(contrato)
        a_indefinido = (
            max_anios is not None
            and reglas.prorroga_automatica(inicial, prorrogas, max_anios).convertir_en_indefinido
        )
        if fin < hoy:
            accion = "Vencido: registrar terminación o procesar la prórroga automática"
        elif oportuno:
            accion = "Preaviso notificado: preparar terminación por vencimiento y offboarding"
        elif hoy <= limite:
            accion = f"Decidir y notificar preaviso a más tardar el {limite}"
        else:
            accion = "Venció el plazo de preaviso: el contrato se prorrogará automáticamente"
        if max_anios is None:
            accion += " (iniciado antes del tope legal vigente: verificar régimen de transición)"
        elif a_indefinido and not oportuno:
            accion += " (sin preaviso pasará a término indefinido)"
        resultado.append(
            schemas.AlertaVencimiento(
                contrato_id=contrato.id,
                numero=contrato.numero,
                colaborador_id=contrato.colaborador_id,
                colaborador_nombre=contrato.colaborador_nombre,
                fecha_fin_vigente=fin,
                dias_para_vencer=(fin - hoy).days,
                fecha_limite_preaviso=limite,
                preaviso_notificado_el=contrato.preaviso_notificado_el,
                preaviso_oportuno=oportuno,
                prorrogas_realizadas=len(contrato.prorrogas),
                sin_preaviso_pasaria_a_indefinido=a_indefinido,
                accion_sugerida=accion,
            )
        )
    return resultado


# ---------- otrosí y terminación ----------

_CAMPOS_OTROSI = (
    "salario",
    "cargo_id",
    "area_id",
    "sede_id",
    "centro_costo_id",
    "jefe_inmediato_id",
    "horas_semanales",
    "modalidad",
)


def _json(valor):
    return None if valor is None else (valor.value if hasattr(valor, "value") else str(valor))


async def registrar_otrosi(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID, datos: schemas.OtrosiIn
) -> Otrosi:
    contrato = await obtener_visible(session, principal, contrato_id)
    if contrato.estado != EstadoContrato.VIGENTE:
        raise ReglaNegocio("Solo se modifican contratos vigentes")
    if datos.vigente_desde < contrato.fecha_inicio:
        raise ReglaNegocio("El otrosí no puede regir antes del inicio del contrato")
    cambios = {c: getattr(datos, c) for c in _CAMPOS_OTROSI if c in datos.model_fields_set}
    cambios = {c: v for c, v in cambios.items() if v != getattr(contrato, c)}
    if not cambios:
        raise ReglaNegocio("El otrosí no modifica ninguna condición del contrato")

    anterior = {c: _json(getattr(contrato, c)) for c in cambios}
    for campo, valor in cambios.items():
        setattr(contrato, campo, valor)
    await _validar_organizacion(session, contrato.empresa_id, contrato)
    _validar(contrato, await _params(session, datos.vigente_desde))

    otrosi = Otrosi(
        contrato_id=contrato.id,
        vigente_desde=datos.vigente_desde,
        valor_anterior=anterior,
        valor_nuevo={c: _json(v) for c, v in cambios.items()},
        descripcion=datos.descripcion,
    )
    session.add(otrosi)
    await session.commit()
    return otrosi


async def listar_otrosies(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID
) -> list[Otrosi]:
    await obtener_visible(session, principal, contrato_id)
    return await crud.listar(session, Otrosi, Otrosi.contrato_id == contrato_id, orden=Otrosi.vigente_desde)


async def terminar(
    session: AsyncSession, principal: Principal, contrato_id: uuid.UUID, datos: schemas.TerminacionIn
) -> Contrato:
    contrato = await obtener_visible(session, principal, contrato_id)
    if contrato.estado != EstadoContrato.VIGENTE:
        raise ReglaNegocio("El contrato no está vigente")
    if datos.fecha < contrato.fecha_inicio:
        raise ReglaNegocio("La terminación no puede ser anterior al inicio del contrato")

    if datos.causal == CausalTerminacion.VENCIMIENTO_PLAZO:
        if contrato.fecha_fin_vigente is None:
            raise ReglaNegocio("El vencimiento del plazo solo aplica a contratos con fecha de terminación")
        if datos.fecha != contrato.fecha_fin_vigente:
            raise ReglaNegocio(f"El plazo vence el {contrato.fecha_fin_vigente}")
        if contrato.tipo == TipoContrato.FIJO:
            preaviso_dias = int(await _num(session, C.PREAVISO_FIJO_DIAS, contrato.fecha_fin_vigente))
            if not reglas.preaviso_oportuno(
                contrato.preaviso_notificado_el, contrato.fecha_fin_vigente, preaviso_dias
            ):
                raise ReglaNegocio(
                    f"Sin preaviso de {preaviso_dias} días el contrato se prorroga automáticamente (CST art. 46)",
                    codigo="sin_preaviso",
                )
    if datos.causal == CausalTerminacion.FIN_OBRA and contrato.tipo != TipoContrato.OBRA_LABOR:
        raise ReglaNegocio("La terminación por fin de obra solo aplica a contratos por obra o labor")
    if datos.causal == CausalTerminacion.PERIODO_PRUEBA and (
        datos.fecha >= contrato.fecha_inicio + timedelta(days=contrato.periodo_prueba_dias)
    ):
        raise ReglaNegocio("La fecha está fuera del periodo de prueba pactado")

    contrato.terminacion = Terminacion(
        fecha=datos.fecha,
        causal=datos.causal,
        clasificacion=reglas.clasificar_causal(datos.causal),
        observaciones=datos.observaciones,
    )
    contrato.estado = EstadoContrato.TERMINADO

    colaborador = await crud.obtener(session, Colaborador, contrato.colaborador_id, "Colaborador")
    otro_vigente = await session.scalar(
        select(Contrato.id).where(
            Contrato.colaborador_id == colaborador.id,
            Contrato.estado == EstadoContrato.VIGENTE,
            Contrato.id != contrato.id,
        )
    )
    if otro_vigente is None:
        colaborador.estado = EstadoColaborador.RETIRADO
        colaborador.fecha_retiro_empresa = datos.fecha
    await ciclo_vida.iniciar_offboarding(session, contrato, datos.fecha)
    await session.commit()
    return contrato


# ---------- cuota SENA ----------


async def cuota_sena(session: AsyncSession, empresa_id: uuid.UUID, fecha: date) -> schemas.CuotaSena:
    vigentes = select(Contrato.tipo).where(
        Contrato.empresa_id == empresa_id,
        Contrato.fecha_inicio <= fecha,
        Contrato.estado != EstadoContrato.ANULADO,
        (Contrato.estado == EstadoContrato.VIGENTE) | (Contrato.terminacion.has(Terminacion.fecha >= fecha)),
    )
    tipos = list(await session.scalars(vigentes))
    aprendices = sum(1 for t in tipos if t in _TIPOS_APRENDIZ)
    base = len(tipos) - aprendices
    requeridos = reglas.aprendices_requeridos(
        base,
        por_aprendiz=int(await _num(session, C.CUOTA_SENA_TRABAJADORES_POR_APRENDIZ, fecha)),
        minimo_trabajadores=int(await _num(session, C.CUOTA_SENA_MINIMO_TRABAJADORES, fecha)),
        fraccion=int(await _num(session, C.CUOTA_SENA_FRACCION_ADICIONAL, fecha)),
    )
    return schemas.CuotaSena(
        empresa_id=empresa_id,
        fecha=fecha,
        trabajadores_base=base,
        aprendices_requeridos=requeridos,
        aprendices_vinculados=aprendices,
        faltantes=max(requeridos - aprendices, 0),
        criterio="Base: contratos laborales vigentes a la fecha, sin contar aprendices ni practicantes",
    )


async def validar_normativa(session: AsyncSession, datos: schemas.ContratoCrear) -> list[str]:
    """Valida un contrato sin guardarlo (vista previa de la importación). Devuelve las advertencias."""
    contrato = Contrato(**datos.model_dump(), fecha_fin_vigente=datos.fecha_fin_pactada)
    return _validar(contrato, await _params(session, datos.fecha_inicio)).advertencias
