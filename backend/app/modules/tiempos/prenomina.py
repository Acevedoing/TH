"""Pre-nómina: consolidado de novedades del periodo listo para el software de nómina.

No liquida valores (eso lo hace el software contable): reporta cantidades por concepto
— días de novedad, días de incapacidad por pagador, horas por tipo de recargo/extra,
ingresos y retiros. Al cerrar el corte se guarda una fotografía que no se recalcula.
"""

import csv
import io
import json
import uuid
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflicto, ReglaNegocio
from app.core.rbac import Principal
from app.modules.bienestar.models import Beneficio, BeneficioOtorgado, TipoBeneficio
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.organizacion.models import CentroCosto, Empresa
from app.modules.personal.models import Colaborador
from app.modules.tiempos import comun
from app.modules.tiempos import schemas as s
from app.modules.tiempos.models import (
    EstadoCorte,
    EstadoSolicitud,
    Incapacidad,
    PrenominaCorte,
    PrenominaItem,
    RegistroHoras,
    SolicitudNovedad,
    Unidad,
)
from app.reglas_legales import incapacidades as reglas_inc
from app.reglas_legales.festivos import dias_habiles
from app.reglas_legales.jornada import Concepto
from app.shared import crud
from app.shared.types import ahora_utc


@dataclass
class Item:
    colaborador_id: uuid.UUID
    concepto: str
    cantidad: Decimal
    unidad: str
    detalle: str
    origen_tipo: str
    origen_id: uuid.UUID | None = None


async def crear_corte(session: AsyncSession, datos: s.CorteIn) -> PrenominaCorte:
    await crud.obtener(session, Empresa, datos.empresa_id, "Empresa")
    solapado = await session.scalar(
        select(PrenominaCorte).where(
            PrenominaCorte.empresa_id == datos.empresa_id,
            PrenominaCorte.periodo_desde <= datos.periodo_hasta,
            PrenominaCorte.periodo_hasta >= datos.periodo_desde,
        )
    )
    if solapado:
        raise Conflicto(f"Se cruza con el corte {solapado.periodo_desde} – {solapado.periodo_hasta}")
    corte = PrenominaCorte(**datos.model_dump(), estado=EstadoCorte.ABIERTO)
    return await crud.guardar(session, corte, "Ya existe un corte para ese periodo")


async def listar_cortes(session: AsyncSession, empresa_id: uuid.UUID) -> list[PrenominaCorte]:
    return await crud.listar(
        session,
        PrenominaCorte,
        PrenominaCorte.empresa_id == empresa_id,
        orden=PrenominaCorte.periodo_desde.desc(),
    )


async def _consolidar(session: AsyncSession, corte: PrenominaCorte) -> list[Item]:
    desde, hasta = corte.periodo_desde, corte.periodo_hasta
    contratos = [
        c
        for c in await session.scalars(select(Contrato).where(Contrato.empresa_id == corte.empresa_id))
        if c.estado != EstadoContrato.ANULADO
        and c.fecha_inicio <= hasta
        and (comun.fin_contrato(c) is None or comun.fin_contrato(c) >= desde)
    ]
    sabado = {c.colaborador_id: c.sabado_laboral for c in contratos}
    ids = set(sabado)
    if not ids:
        return []
    festivos = await comun.festivos(session, desde, hasta)
    items: list[Item] = []

    for c in contratos:
        if desde <= c.fecha_inicio <= hasta:
            items.append(
                Item(
                    c.colaborador_id,
                    "INGRESO",
                    Decimal(1),
                    "evento",
                    f"Ingreso {c.fecha_inicio}",
                    "contrato",
                    c.id,
                )
            )
        if c.terminacion and desde <= c.terminacion.fecha <= hasta:
            detalle = f"Retiro {c.terminacion.fecha} ({c.terminacion.causal.value})"
            items.append(Item(c.colaborador_id, "RETIRO", Decimal(1), "evento", detalle, "contrato", c.id))

    novedades = await session.scalars(
        select(SolicitudNovedad).where(
            SolicitudNovedad.colaborador_id.in_(ids),
            SolicitudNovedad.estado == EstadoSolicitud.APROBADA,
            SolicitudNovedad.fecha_inicio <= hasta,
            SolicitudNovedad.fecha_fin >= desde,
        )
    )
    for n in novedades:
        a, b = comun.interseccion(n.fecha_inicio, n.fecha_fin, desde, hasta)
        if n.tipo.unidad == Unidad.HORAS:
            cantidad = n.horas or Decimal(0)
        elif n.tipo.unidad == Unidad.DIAS_HABILES:
            cantidad = Decimal(dias_habiles(a, b, festivos, sabado.get(n.colaborador_id, False)))
        else:
            cantidad = Decimal((b - a).days + 1)
        if cantidad:
            detalle = f"{n.tipo.nombre} {n.fecha_inicio} a {n.fecha_fin}"
            items.append(
                Item(
                    n.colaborador_id,
                    n.tipo.codigo_exportacion,
                    cantidad,
                    n.tipo.unidad.value,
                    detalle,
                    "novedad",
                    n.id,
                )
            )

    incapacidades = await session.scalars(
        select(Incapacidad).where(
            Incapacidad.colaborador_id.in_(ids),
            Incapacidad.anulada.is_(False),
            Incapacidad.fecha_inicio <= hasta,
            Incapacidad.fecha_fin >= desde,
        )
    )
    for inc in incapacidades:
        params = await comun.params_incapacidad(session, inc.fecha_inicio)
        for t in reglas_inc.distribuir(inc.origen, inc.fecha_inicio, inc.dias, inc.dias_previos, params):
            tramo = comun.interseccion(t.fecha_desde, t.fecha_hasta, desde, hasta)
            if tramo:
                dias = Decimal((tramo[1] - tramo[0]).days + 1)
                detalle = (
                    f"Incapacidad {inc.origen.value} {tramo[0]} a {tramo[1]} ({t.porcentaje * 100:.2f} %)"
                )
                items.append(
                    Item(
                        inc.colaborador_id,
                        f"INC_{t.pagador.value.upper()}",
                        dias,
                        "dias_calendario",
                        detalle,
                        "incapacidad",
                        inc.id,
                    )
                )

    horas: dict[tuple[uuid.UUID, str], Decimal] = defaultdict(Decimal)
    registros = await session.scalars(
        select(RegistroHoras).where(
            RegistroHoras.colaborador_id.in_(ids),
            RegistroHoras.anulado.is_(False),
            RegistroHoras.fecha >= desde,
            RegistroHoras.fecha <= hasta,
        )
    )
    for r in registros:
        for concepto, cantidad in r.calculo["horas"].items():
            if concepto != Concepto.HOD:  # la hora ordinaria diurna no es novedad
                horas[(r.colaborador_id, concepto)] += Decimal(cantidad)
    for (colaborador_id, concepto), cantidad in horas.items():
        items.append(Item(colaborador_id, concepto, cantidad, "horas", "Horas del periodo", "horas"))

    # Beneficios de bienestar marcados para prenómina, con su naturaleza salarial explícita (CST art. 128).
    otorgados = await session.execute(
        select(BeneficioOtorgado, Beneficio)
        .join(Beneficio, Beneficio.id == BeneficioOtorgado.beneficio_id)
        .where(
            BeneficioOtorgado.colaborador_id.in_(ids),
            BeneficioOtorgado.genera_novedad_prenomina.is_(True),
            BeneficioOtorgado.anulado.is_(False),
            BeneficioOtorgado.fecha >= desde,
            BeneficioOtorgado.fecha <= hasta,
        )
    )
    for o, b in otorgados:
        if b.tipo == TipoBeneficio.AUXILIO_CONECTIVIDAD:
            concepto = "AUX_CONECTIVIDAD"
        else:
            concepto = "BENEF_SALARIAL" if b.constituye_salario else "BENEF_NO_SALARIAL"
        items.append(
            Item(
                o.colaborador_id,
                concepto,
                o.valor or Decimal(0),
                "pesos",
                f"{b.nombre}: {o.motivo}"[:200],
                "beneficio",
                o.id,
            )
        )

    return sorted(items, key=lambda i: (str(i.colaborador_id), i.concepto))


async def _enriquecer(
    session: AsyncSession, corte: PrenominaCorte, items: list[Item]
) -> list[s.ItemPrenomina]:
    ids = {i.colaborador_id for i in items}
    colaboradores = {
        c.id: c for c in await session.scalars(select(Colaborador).where(Colaborador.id.in_(ids)))
    }
    centros = {
        c.id: c.codigo
        for c in await session.scalars(select(CentroCosto).where(CentroCosto.empresa_id == corte.empresa_id))
    }
    centro_por_colaborador: dict[uuid.UUID, str | None] = {}
    for c in await session.scalars(select(Contrato).where(Contrato.colaborador_id.in_(ids))):
        if c.fecha_inicio <= corte.periodo_hasta:
            centro_por_colaborador[c.colaborador_id] = (
                centros.get(c.centro_costo_id) if c.centro_costo_id else None
            )
    salida = []
    for i in items:
        col = colaboradores[i.colaborador_id]
        salida.append(
            s.ItemPrenomina(
                colaborador_id=i.colaborador_id,
                documento=f"{col.tipo_documento.value} {col.numero_documento}",
                nombre=f"{col.apellidos} {col.nombres}",
                centro_costo=centro_por_colaborador.get(i.colaborador_id),
                concepto=i.concepto,
                cantidad=i.cantidad,
                unidad=i.unidad,
                detalle=i.detalle,
            )
        )
    return sorted(salida, key=lambda x: (x.nombre, x.concepto))


async def items(session: AsyncSession, corte_id: uuid.UUID) -> tuple[PrenominaCorte, list[s.ItemPrenomina]]:
    corte = await crud.obtener(session, PrenominaCorte, corte_id, "Corte")
    if corte.estado == EstadoCorte.CERRADO:
        guardados = await session.scalars(select(PrenominaItem).where(PrenominaItem.corte_id == corte.id))
        lista = [
            Item(g.colaborador_id, g.concepto, g.cantidad, g.unidad, g.detalle, g.origen_tipo, g.origen_id)
            for g in guardados
        ]
    else:
        lista = await _consolidar(session, corte)
    return corte, await _enriquecer(session, corte, lista)


async def cerrar(session: AsyncSession, principal: Principal, corte_id: uuid.UUID) -> PrenominaCorte:
    corte = await crud.obtener(session, PrenominaCorte, corte_id, "Corte")
    if corte.estado == EstadoCorte.CERRADO:
        raise ReglaNegocio("El corte ya está cerrado")
    for i in await _consolidar(session, corte):
        session.add(PrenominaItem(corte_id=corte.id, **asdict(i)))
    corte.estado = EstadoCorte.CERRADO
    corte.cerrado_at = ahora_utc()
    corte.cerrado_por = principal.usuario_id
    await session.commit()
    return corte


COLUMNAS = ["documento", "nombre", "centro_costo", "concepto", "cantidad", "unidad", "detalle"]


def exportar(corte: PrenominaCorte, filas: list[s.ItemPrenomina], formato: str) -> tuple[bytes, str, str]:
    """Devuelve (contenido, media type, nombre de archivo)."""
    nombre = f"prenomina_{corte.periodo_desde}_{corte.periodo_hasta}"
    registros = [{c: getattr(f, c) for c in COLUMNAS} for f in filas]
    if formato == "json":
        cuerpo = {
            "periodo_desde": corte.periodo_desde.isoformat(),
            "periodo_hasta": corte.periodo_hasta.isoformat(),
            "estado": corte.estado.value,
            "items": [{**r, "cantidad": str(r["cantidad"])} for r in registros],
        }
        return (
            json.dumps(cuerpo, ensure_ascii=False, indent=2).encode("utf-8"),
            "application/json",
            f"{nombre}.json",
        )
    if formato == "xlsx":
        from openpyxl import Workbook

        libro = Workbook()
        hoja = libro.active
        hoja.title = "Prenomina"
        hoja.append(COLUMNAS)
        for r in registros:
            hoja.append([float(r[c]) if c == "cantidad" else r[c] for c in COLUMNAS])
        buffer = io.BytesIO()
        libro.save(buffer)
        tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return buffer.getvalue(), tipo, f"{nombre}.xlsx"
    # CSV con ';' y BOM: Excel en español lo abre con columnas y tildes correctas.
    texto = io.StringIO()
    escritor = csv.DictWriter(texto, fieldnames=COLUMNAS, delimiter=";")
    escritor.writeheader()
    for r in registros:
        escritor.writerow({**r, "cantidad": str(r["cantidad"]).replace(".", ",")})
    return ("﻿" + texto.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", f"{nombre}.csv"


def periodo_valido(desde: date, hasta: date) -> None:
    if (hasta - desde).days > 62:
        raise ReglaNegocio("Un corte de pre-nómina no puede superar dos meses")
