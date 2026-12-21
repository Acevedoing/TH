"""Plantillas de Word de ejemplo: muestran cómo se marcan los campos. Las cláusulas las redacta Jurídica."""

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from app.modules.documentos.models import ClasePlantilla

AVISO = "[Ejemplo: reemplace este texto por las cláusulas aprobadas por el área jurídica de la empresa.]"

_CONTRATO = (
    "CONTRATO INDIVIDUAL DE TRABAJO A {{tipo_contrato}}",
    [
        ("Empleador", "{{empresa_nombre}}, NIT {{empresa_nit}}"),
        ("Representante legal", "{{otro_representante_legal}}, CC {{otro_cedula_representante}}"),
        ("Trabajador(a)", "{{nombre_completo}}, {{tipo_documento_en_letras}} No. {{documento}}"),
        ("Dirección", "{{direccion}}"),
        ("Cargo", "{{cargo}}"),
        ("Lugar de trabajo", "{{sede}}"),
        ("Salario mensual", "{{salario}} ({{salario_en_letras}})"),
        ("Jornada", "{{horas_semanales}} horas semanales, modalidad {{modalidad}}"),
        ("Fecha de inicio", "{{fecha_inicio_en_letras}}"),
        ("Periodo de prueba", "{{periodo_prueba_dias}} días"),
    ],
    "Entre el empleador y el trabajador(a) identificados arriba se celebra este contrato, "
    "que se rige por las cláusulas siguientes.",
)
_OTROSI = (
    "OTROSÍ AL CONTRATO DE TRABAJO {{numero_contrato}}",
    [
        ("Empleador", "{{empresa_nombre}}, NIT {{empresa_nit}}"),
        ("Representante legal", "{{otro_representante_legal}}, CC {{otro_cedula_representante}}"),
        ("Trabajador(a)", "{{nombre_completo}}, {{tipo_documento_en_letras}} No. {{documento}}"),
        ("Rige desde", "{{otrosi_fecha_en_letras}}"),
        ("Cambios", "{{otrosi_cambios}}"),
    ],
    "Las partes acuerdan modificar el contrato de trabajo en las condiciones indicadas arriba. "
    "Las demás condiciones no cambian.",
)


def crear(clase: ClasePlantilla) -> bytes:
    titulo, filas, intro = _OTROSI if clase == ClasePlantilla.OTROSI else _CONTRATO
    d = Document()
    d.styles["Normal"].font.name = "Arial"
    d.styles["Normal"].font.size = Pt(11)
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(titulo).bold = True
    tabla = d.add_table(rows=0, cols=2, style="Table Grid")
    for nombre, valor in filas:
        celdas = tabla.add_row().cells
        celdas[0].paragraphs[0].add_run(nombre).bold = True
        celdas[1].text = valor
    d.add_paragraph()
    d.add_paragraph(intro)
    d.add_paragraph(AVISO).runs[0].italic = True
    d.add_paragraph("Se firma el {{fecha_hoy_en_letras}}.")
    d.add_paragraph("\n\n______________________________\n{{otro_representante_legal}}\nPor el empleador")
    d.add_paragraph(
        "\n\n______________________________\n{{nombre_completo}}\n{{tipo_documento}} {{documento}}"
    )
    salida = io.BytesIO()
    d.save(salida)
    return salida.getvalue()
