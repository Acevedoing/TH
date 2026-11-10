"""Certificado de formación en PDF (A4 horizontal) con código y enlace de verificación."""

from datetime import date
from decimal import Decimal

from fpdf import FPDF

MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
VERDE = (15, 118, 110)
GRIS = (100, 116, 139)


def _fecha_larga(f: date) -> str:
    return f"{f.day} de {MESES[f.month - 1]} de {f.year}"


def _horas(h: Decimal) -> str:
    return f"{h.normalize():f}".replace(".", ",")


def generar(
    *,
    empresa: str,
    nit: str,
    titular: str,
    documento: str,
    curso: str,
    horas: Decimal,
    emitido_el: date,
    vence_el: date | None,
    puntaje: Decimal | None,
    codigo: str,
    url_verificacion: str,
) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(False)
    pdf.set_title(f"Certificado {codigo}")
    pdf.set_author(empresa)
    pdf.add_page()

    # Marco
    pdf.set_draw_color(*VERDE)
    pdf.set_line_width(1.2)
    pdf.rect(10, 10, 277, 190)
    pdf.set_line_width(0.3)
    pdf.rect(14, 14, 269, 182)

    pdf.set_text_color(*VERDE)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(14, 26)
    pdf.cell(269, 8, empresa.upper(), align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*GRIS)
    pdf.set_xy(14, 34)
    pdf.cell(269, 6, f"NIT {nit}", align="C")

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_xy(14, 52)
    pdf.cell(269, 14, "CERTIFICADO DE FORMACIÓN", align="C")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_xy(14, 74)
    pdf.cell(269, 8, "Certifica que", align="C")
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_xy(14, 84)
    pdf.cell(269, 12, titular, align="C")
    pdf.set_font("Helvetica", "", 12)
    pdf.set_xy(14, 97)
    pdf.cell(269, 7, documento, align="C")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_xy(34, 110)
    texto = f"cursó y aprobó «{curso}», con una intensidad de {_horas(horas)} horas"
    if puntaje is not None:
        texto += f" y una calificación de {puntaje.normalize():f}/100"
    pdf.multi_cell(229, 7, texto + ".", align="C")

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*GRIS)
    pdf.set_xy(14, 134)
    vigencia = f"Vigente hasta el {_fecha_larga(vence_el)}" if vence_el else "Sin fecha de vencimiento"
    pdf.cell(269, 6, f"Expedido el {_fecha_larga(emitido_el)}  ·  {vigencia}", align="C")

    # Verificación
    pdf.set_draw_color(203, 213, 225)
    pdf.line(60, 160, 237, 160)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_xy(14, 165)
    pdf.cell(269, 7, f"Código de verificación: {codigo}", align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*GRIS)
    pdf.set_xy(14, 173)
    pdf.cell(269, 5, f"Verifique la autenticidad en {url_verificacion}", align="C", link=url_verificacion)
    return bytes(pdf.output())
