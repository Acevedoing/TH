"""Certificado laboral en autoservicio (CST art. 57 num. 7): el colaborador lo descarga sin pedirlo a Talento
Humano; lleva un código que cualquiera puede verificar en la página pública, con el documento enmascarado."""

import uuid
from datetime import date
from decimal import Decimal

from fpdf import FPDF
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NoEncontrado, ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos.models import Contrato, EstadoContrato
from app.modules.organizacion.models import Cargo, Empresa
from app.modules.personal.expediente_models import CertificadoLaboral
from app.modules.personal.models import Colaborador, EstadoColaborador
from app.modules.personal.service import obtener_visible
from app.reglas_legales.formacion import codigo_verificacion

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]  # fmt: skip
TIPOS = {
    "indefinido": "a término indefinido",
    "fijo": "a término fijo",
    "obra_labor": "por obra o labor",
    "aprendizaje": "de aprendizaje",
    "practica_laboral": "de práctica laboral",
    "ocasional": "ocasional",
}


class CertificadoIn(BaseModel):
    incluye_salario: bool = True
    dirigido_a: str = Field(default="A quien interese", min_length=3, max_length=150)


class CertificadoOut(BaseModel):
    id: uuid.UUID
    codigo: str
    emitido_el: date
    dirigido_a: str
    incluye_salario: bool


class VerificacionLaboral(BaseModel):
    valido: bool
    titular: str | None = None
    documento: str | None = None
    empresa: str | None = None
    cargo: str | None = None
    vinculado_desde: date | None = None
    vinculado_hasta: date | None = None
    salario: Decimal | None = None
    emitido_el: date | None = None


def _fecha(f: date) -> str:
    return f"{f.day} de {MESES[f.month - 1]} de {f.year}"


def _pesos(v: Decimal) -> str:
    return "$ " + f"{v:,.0f}".replace(",", ".")


async def _puede(session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID) -> Colaborador:
    """El titular expide el suyo; Talento Humano, el de quien esté en su alcance."""
    if principal.colaborador_id == colaborador_id:
        colaborador = await session.get(Colaborador, colaborador_id)
        if colaborador is None:
            raise NoEncontrado("Colaborador no encontrado")
        return colaborador
    return await obtener_visible(session, principal, colaborador_id, "colaboradores:gestionar")


async def expedir(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, datos: CertificadoIn, hoy: date
) -> CertificadoOut:
    colaborador = await _puede(session, principal, colaborador_id)
    contratos = list(
        await session.scalars(
            select(Contrato)
            .where(Contrato.colaborador_id == colaborador.id, Contrato.estado != EstadoContrato.ANULADO)
            .order_by(Contrato.fecha_inicio.desc())
        )
    )
    if not contratos:
        raise ReglaNegocio("No hay contratos para certificar", codigo="sin_contrato")
    actual = next((c for c in contratos if c.estado == EstadoContrato.VIGENTE), contratos[0])
    cargo = await session.get(Cargo, actual.cargo_id)
    empresa = await session.get(Empresa, colaborador.empresa_id)
    retirado = colaborador.estado == EstadoColaborador.RETIRADO or actual.estado != EstadoContrato.VIGENTE
    contenido = {
        "empresa": empresa.razon_social,
        "nit": f"{empresa.nit}-{empresa.dv}",
        "titular": f"{colaborador.nombres} {colaborador.apellidos}",
        "tipo_documento": colaborador.tipo_documento.value,
        "documento": colaborador.numero_documento,
        "cargo": cargo.nombre if cargo else "",
        "tipo_contrato": actual.tipo.value,
        "desde": str(colaborador.fecha_ingreso_empresa or contratos[-1].fecha_inicio),
        "hasta": str(actual.terminacion.fecha) if retirado and actual.terminacion else None,
        "salario": str(actual.salario) if datos.incluye_salario else None,
        "salario_integral": actual.tipo_salario.value == "integral",
    }
    certificado = CertificadoLaboral(
        colaborador_id=colaborador.id,
        codigo=codigo_verificacion(),
        emitido_el=hoy,
        dirigido_a=datos.dirigido_a,
        incluye_salario=datos.incluye_salario,
        contenido=contenido,
    )
    session.add(certificado)
    await session.commit()
    return CertificadoOut.model_validate(certificado, from_attributes=True)


async def listar(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID
) -> list[CertificadoOut]:
    await _puede(session, principal, colaborador_id)
    filas = await session.scalars(
        select(CertificadoLaboral)
        .where(CertificadoLaboral.colaborador_id == colaborador_id)
        .order_by(CertificadoLaboral.created_at.desc())
    )
    return [CertificadoOut.model_validate(f, from_attributes=True) for f in filas]


async def pdf(session: AsyncSession, principal: Principal, certificado_id: uuid.UUID) -> tuple[str, bytes]:
    certificado = await session.get(CertificadoLaboral, certificado_id)
    if certificado is None:
        raise NoEncontrado("Certificado no encontrado")
    await _puede(session, principal, certificado.colaborador_id)
    return f"certificado-laboral-{certificado.codigo}.pdf", generar_pdf(certificado)


async def verificar(session: AsyncSession, codigo: str) -> VerificacionLaboral:
    certificado = await session.scalar(
        select(CertificadoLaboral).where(CertificadoLaboral.codigo == codigo.strip().upper())
    )
    if certificado is None:
        return VerificacionLaboral(valido=False)
    c = certificado.contenido
    return VerificacionLaboral(
        valido=True,
        titular=c["titular"],
        documento=f"{c['tipo_documento']} ****{c['documento'][-4:]}",  # nunca el número completo en público
        empresa=c["empresa"],
        cargo=c["cargo"],
        vinculado_desde=date.fromisoformat(c["desde"]),
        vinculado_hasta=date.fromisoformat(c["hasta"]) if c.get("hasta") else None,
        salario=Decimal(c["salario"]) if c.get("salario") else None,  # para que un banco confirme el monto
        emitido_el=certificado.emitido_el,
    )


def generar_pdf(certificado: CertificadoLaboral) -> bytes:
    c = certificado.contenido
    url = f"{get_settings().url_publica.rstrip('/')}/verificar-laboral/{certificado.codigo}"
    desde = _fecha(date.fromisoformat(c["desde"]))
    if c.get("hasta"):
        vinculo = (
            f"laboró en esta empresa desde el {desde} hasta el {_fecha(date.fromisoformat(c['hasta']))}, "
            f"mediante contrato de trabajo {TIPOS.get(c['tipo_contrato'], '')}, y su último cargo fue {c['cargo']}"
        )
        verbo_salario = "devengó como último salario mensual"
    else:
        vinculo = (
            f"labora en esta empresa desde el {desde}, mediante contrato de trabajo "
            f"{TIPOS.get(c['tipo_contrato'], '')}, desempeñando el cargo de {c['cargo']}"
        )
        verbo_salario = "devenga un salario mensual"
    texto = f"Que {c['titular']}, identificado(a) con {c['tipo_documento']} No. {c['documento']}, {vinculo}"
    if c.get("salario"):
        integral = " integral" if c.get("salario_integral") else ""
        texto += f", y {verbo_salario}{integral} de {_pesos(Decimal(c['salario']))}"
    texto += "."

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(False)
    pdf.set_title(f"Certificado laboral {certificado.codigo}")
    pdf.set_author(c["empresa"])
    pdf.add_page()
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(20, 30)
    pdf.cell(170, 8, c["empresa"].upper(), align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(20, 38)
    pdf.cell(170, 6, f"NIT {c['nit']}", align="C")
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_xy(20, 62)
    pdf.cell(170, 8, "CERTIFICA:", align="C")
    pdf.set_font("Helvetica", "", 12)
    pdf.set_xy(25, 80)
    pdf.multi_cell(160, 7, texto, align="J")
    pdf.set_x(25)
    pdf.ln(6)
    pdf.set_x(25)
    pdf.multi_cell(
        160,
        7,
        f"La presente se expide a solicitud del interesado, con destino a {certificado.dirigido_a}, "
        f"el {_fecha(certificado.emitido_el)}.",
        align="J",
    )
    pdf.set_draw_color(203, 213, 225)
    pdf.line(25, 250, 185, 250)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(20, 254)
    pdf.cell(170, 6, f"Código de verificación: {certificado.codigo}", align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100, 116, 139)
    pdf.set_xy(20, 261)
    pdf.cell(170, 5, f"Verifique la autenticidad en {url}", align="C", link=url)
    pdf.set_xy(20, 267)
    pdf.cell(170, 5, "Documento generado electrónicamente por la plataforma de Talento Humano.", align="C")
    return bytes(pdf.output())
