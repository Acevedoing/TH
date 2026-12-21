"""Generación de contratos y otrosíes desde plantillas de Word.

Flujo: la plantilla se valida al subirla → se genera un borrador con los datos registrados → al aprobarlo
pasa a PDF, entra al expediente y, si se pide, a firma electrónica. Los datos que ya están registrados no
se pueden cambiar al generar: solo se completan los que faltan y los campos libres `otro_…`.
"""

import asyncio
import difflib
import io
import json
import re
import uuid
import zipfile
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import almacenamiento, plantilla_word
from app.core.errors import ErrorDominio, NoEncontrado, ReglaNegocio
from app.core.rbac import Principal
from app.modules.contratos import service as contratos
from app.modules.contratos.models import Contrato, EstadoContrato, Otrosi
from app.modules.documentos import schemas as ds
from app.modules.documentos import service as documentos
from app.modules.documentos.models import (
    ClasePlantilla,
    DocumentoGenerado,
    PlantillaDocumento,
    SolicitudFirma,
    TipoDocumento,
)
from app.modules.organizacion.models import Area, Cargo, CentroCosto, Empresa, Sede
from app.modules.personal.models import Colaborador
from app.reglas_legales.contratos import TipoContrato
from app.shared import crud
from app.shared.letras import fecha_en_letras, pesos, pesos_en_letras

PREFIJO_LIBRE = "otro_"
MAX_LOTE = 30
TIPO_ARCHIVO = {ClasePlantilla.CONTRATO: "CTR", ClasePlantilla.OTROSI: "OSI"}

TIPOS_CONTRATO = {
    "indefinido": "término indefinido", "fijo": "término fijo", "obra_labor": "obra o labor",
    "aprendizaje": "aprendizaje", "practica_laboral": "práctica laboral", "ocasional": "trabajo ocasional",
}  # fmt: skip
TIPOS_IDENTIFICACION = {
    "CC": "cédula de ciudadanía", "CE": "cédula de extranjería", "TI": "tarjeta de identidad", "PA": "pasaporte",
    "PPT": "permiso por protección temporal", "PEP": "permiso especial de permanencia",
}  # fmt: skip
MODALIDADES = {"presencial": "presencial", "remoto": "remota", "teletrabajo": "teletrabajo",
               "trabajo_en_casa": "trabajo en casa", "hibrido": "híbrida"}  # fmt: skip

# campo -> (grupo, descripción, solo para otrosí)
CAMPOS: dict[str, tuple[str, str, bool]] = {
    "empresa_nombre": ("Empresa", "Razón social", False),
    "empresa_nit": ("Empresa", "NIT con dígito de verificación", False),
    "nombre_completo": ("Colaborador", "Nombres y apellidos", False),
    "nombres": ("Colaborador", "Nombres", False),
    "apellidos": ("Colaborador", "Apellidos", False),
    "tipo_documento": ("Colaborador", "Tipo de documento abreviado (CC)", False),
    "tipo_documento_en_letras": ("Colaborador", "Tipo de documento (cédula de ciudadanía)", False),
    "documento": ("Colaborador", "Número de documento", False),
    "fecha_nacimiento": ("Colaborador", "Fecha de nacimiento", False),
    "direccion": ("Colaborador", "Dirección de residencia", False),
    "celular": ("Colaborador", "Celular", False),
    "correo_personal": ("Colaborador", "Correo personal", False),
    "correo_corporativo": ("Colaborador", "Correo corporativo", False),
    "numero_contrato": ("Contrato", "Número del contrato", False),
    "tipo_contrato": ("Contrato", "Tipo de contrato (término fijo)", False),
    "cargo": ("Contrato", "Cargo", False),
    "area": ("Contrato", "Área", False),
    "sede": ("Contrato", "Sede", False),
    "sede_direccion": ("Contrato", "Dirección de la sede", False),
    "jefe_inmediato": ("Contrato", "Jefe inmediato", False),
    "fecha_inicio": ("Contrato", "Fecha de inicio (01/08/2026)", False),
    "fecha_inicio_en_letras": ("Contrato", "Fecha de inicio (1 de agosto de 2026)", False),
    "fecha_fin": ("Contrato", "Fecha de terminación pactada (31/07/2027)", False),
    "fecha_fin_en_letras": ("Contrato", "Fecha de terminación pactada (31 de julio de 2027)", False),
    "salario": ("Contrato", "Salario mensual ($ 2.500.000)", False),
    "salario_en_letras": ("Contrato", "Salario mensual en letras", False),
    "tipo_salario": ("Contrato", "Ordinario o integral", False),
    "horas_semanales": ("Contrato", "Horas de trabajo a la semana", False),
    "modalidad": ("Contrato", "Modalidad de trabajo", False),
    "periodo_prueba_dias": ("Contrato", "Días de periodo de prueba", False),
    "descripcion_obra": ("Contrato", "Descripción de la obra o labor", False),
    "fecha_hoy": ("Documento", "Fecha en que se genera (21/12/2026)", False),
    "fecha_hoy_en_letras": ("Documento", "Fecha en que se genera (21 de diciembre de 2026)", False),
    "otrosi_fecha": ("Otrosí", "Vigencia del otrosí", True),
    "otrosi_fecha_en_letras": ("Otrosí", "Vigencia del otrosí en letras", True),
    "otrosi_descripcion": ("Otrosí", "Descripción registrada en el otrosí", True),
    "otrosi_cambios": ("Otrosí", "Lista de cambios: condición, valor anterior y nuevo", True),
}

# ---------- esquemas ----------


class CampoOut(BaseModel):
    campo: str
    grupo: str
    descripcion: str
    solo_otrosi: bool


class Catalogo(BaseModel):
    campos: list[CampoOut]
    prefijo_libre: str
    convierte_a_pdf: bool  # el servidor tiene LibreOffice


class PlantillaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    nombre: str
    clase: ClasePlantilla
    tipo_contrato: str | None
    numero_version: int
    nombre_original: str
    campos: list[str]
    valores_defecto: dict[str, str]


class ValoresIn(BaseModel):
    valores: dict[str, str] = Field(max_length=100)


class PrepararIn(BaseModel):
    plantilla_id: uuid.UUID
    contrato_id: uuid.UUID
    otrosi_id: uuid.UUID | None = None


class GenerarIn(PrepararIn):
    valores: dict[str, str] = Field(default_factory=dict, max_length=100)


class ValorCampo(BaseModel):
    campo: str
    descripcion: str
    valor: str | None
    editable: bool  # falta en el sistema o es un campo libre


class GeneradoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    contrato_id: uuid.UUID
    otrosi_id: uuid.UUID | None
    nombre: str
    plantilla: str = ""
    generado_el: date
    archivo_id: uuid.UUID | None  # ya está en el expediente
    estado_firma: str | None = None


class ArchivadoOut(BaseModel):
    documento: GeneradoOut
    aviso: str | None = None  # por qué no se pudo enviar a firma


class LoteIn(BaseModel):
    plantilla_id: uuid.UUID
    contrato_ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_LOTE)
    valores: dict[str, str] = Field(default_factory=dict, max_length=100)


class ResultadoLote(BaseModel):
    contrato_id: uuid.UUID
    colaborador: str
    documento_id: uuid.UUID | None = None
    error: str | None = None


# ---------- plantillas ----------


def catalogo() -> Catalogo:
    return Catalogo(
        campos=[CampoOut(campo=c, grupo=g, descripcion=d, solo_otrosi=o) for c, (g, d, o) in CAMPOS.items()],
        prefijo_libre=PREFIJO_LIBRE,
        convierte_a_pdf=plantilla_word.ruta_libreoffice() is not None,
    )


def _descripcion(campo: str) -> str:
    if campo in CAMPOS:
        return CAMPOS[campo][1]
    return campo.removeprefix(PREFIJO_LIBRE).replace("_", " ").capitalize()


def _validar_campos(campos: list[str], clase: ClasePlantilla) -> None:
    errores = []
    for c in campos:
        if c.startswith(PREFIJO_LIBRE) and len(c) > len(PREFIJO_LIBRE):
            continue
        if c not in CAMPOS:
            parecido = difflib.get_close_matches(c, CAMPOS, n=1, cutoff=0.6)
            sugerencia = f"¿quiso decir {{{{{parecido[0]}}}}}?" if parecido else f"si es un dato propio, use {{{{{PREFIJO_LIBRE}{c}}}}}"  # fmt: skip
            errores.append(f"{{{{{c}}}}} no existe: {sugerencia}")
        elif CAMPOS[c][2] and clase != ClasePlantilla.OTROSI:
            errores.append(f"{{{{{c}}}}} solo sirve en plantillas de otrosí")
    if errores:
        raise ReglaNegocio(
            "La plantilla tiene campos con errores", codigo="plantilla_invalida", detalle=errores
        )


async def listar_plantillas(session: AsyncSession, empresa_id: uuid.UUID) -> list[PlantillaDocumento]:
    return list(
        await session.scalars(
            select(PlantillaDocumento)
            .where(PlantillaDocumento.empresa_id == empresa_id, PlantillaDocumento.deleted_at.is_(None))
            .order_by(PlantillaDocumento.clase, PlantillaDocumento.nombre)
        )
    )


async def subir_plantilla(
    session: AsyncSession, principal: Principal, *, empresa_id: uuid.UUID, nombre: str, clase: ClasePlantilla,
    tipo_contrato: TipoContrato | None, contenido: bytes, nombre_original: str,
) -> PlantillaDocumento:  # fmt: skip
    """Subir otra vez el mismo nombre crea la versión siguiente y retira la anterior."""
    await crud.obtener(session, Empresa, empresa_id, "Empresa")
    nombre = " ".join(nombre.split())
    try:
        campos = await asyncio.to_thread(plantilla_word.campos, contenido)
    except plantilla_word.PlantillaInvalida as exc:
        raise ReglaNegocio(str(exc), codigo="plantilla_invalida") from exc
    if not campos:
        raise ReglaNegocio("La plantilla no tiene campos: márquelos así: {{nombre_completo}}", codigo="plantilla_invalida")  # fmt: skip
    _validar_campos(campos, clase)

    mismas = [PlantillaDocumento.empresa_id == empresa_id, PlantillaDocumento.clase == clase,
              func.lower(PlantillaDocumento.nombre) == nombre.lower()]  # fmt: skip
    version = await session.scalar(
        select(func.max(PlantillaDocumento.numero_version))
        .where(*mismas)
        .execution_options(incluir_borrados=True)
    )
    valores: dict[str, str] = {}
    for anterior in await session.scalars(select(PlantillaDocumento).where(*mismas, PlantillaDocumento.deleted_at.is_(None))):  # fmt: skip
        valores = {c: v for c, v in anterior.valores_defecto.items() if c in campos}
        anterior.marcar_borrado(principal.usuario_id)  # los documentos ya generados la conservan
    guardado = await asyncio.to_thread(almacenamiento.guardar_validado, contenido, plantilla_word.MIME_DOCX)
    plantilla = PlantillaDocumento(
        empresa_id=empresa_id, nombre=nombre, clase=clase, tipo_contrato=tipo_contrato.value if tipo_contrato else None,
        numero_version=(version or 0) + 1, nombre_original=nombre_original[:255], clave_almacenamiento=guardado.clave,
        sha256=guardado.sha256, campos=campos, valores_defecto=valores,
    )  # fmt: skip
    return await crud.guardar(
        session, plantilla, "Otra persona acaba de subir esta plantilla: recargue e intente de nuevo"
    )


async def guardar_valores(
    session: AsyncSession, plantilla_id: uuid.UUID, datos: ValoresIn
) -> PlantillaDocumento:
    """Valores que se repiten en todos los documentos, p. ej. el representante legal."""
    plantilla = await crud.obtener(session, PlantillaDocumento, plantilla_id, "Plantilla")
    libres = {c for c in plantilla.campos if c.startswith(PREFIJO_LIBRE)}
    if ajenos := set(datos.valores) - libres:
        raise ReglaNegocio(f"Solo los campos libres tienen valor por defecto: {', '.join(sorted(ajenos))}")
    plantilla.valores_defecto = {c: v.strip()[:2000] for c, v in datos.valores.items() if v.strip()}
    await session.commit()
    return plantilla


async def retirar_plantilla(session: AsyncSession, principal: Principal, plantilla_id: uuid.UUID) -> None:
    (await crud.obtener(session, PlantillaDocumento, plantilla_id, "Plantilla")).marcar_borrado(
        principal.usuario_id
    )
    await session.commit()


async def archivo_plantilla(session: AsyncSession, plantilla_id: uuid.UUID) -> tuple[str, bytes]:
    p = await crud.obtener(session, PlantillaDocumento, plantilla_id, "Plantilla")
    return p.nombre_original, await asyncio.to_thread(almacenamiento.leer, p.clave_almacenamiento)


# ---------- datos ----------


def _f(d: date | None) -> str | None:
    return d.strftime("%d/%m/%Y") if d else None


def _numero(v: Decimal) -> str:
    return f"{v.normalize():f}".replace(".", ",")


async def _nombre_de(session: AsyncSession, modelo, id_) -> str | None:
    if not id_:
        return None
    obj = await session.get(modelo, uuid.UUID(str(id_)))
    if obj is None:
        return None
    return f"{obj.nombres} {obj.apellidos}" if modelo is Colaborador else obj.nombre


async def _condiciones(session: AsyncSession, k: Contrato, otrosi: Otrosi | None) -> dict:
    """Condiciones que regían en el documento: las originales para el contrato, o las que dejó ese otrosí.

    El contrato guarda las condiciones actuales; se deshacen los otrosíes posteriores, del último al primero.
    """
    c = {campo: getattr(k, campo) for campo in (*contratos.CAMPOS_OTROSI, "tipo")}
    posteriores = await session.scalars(
        select(Otrosi).where(Otrosi.contrato_id == k.id).order_by(Otrosi.created_at.desc(), Otrosi.id.desc())
    )
    for o in posteriores:
        if otrosi and o.id == otrosi.id:
            break
        c.update(o.valor_anterior)
    return c


_CONDICIONES = {
    "tipo": "Tipo de contrato", "fecha_fin_vigente": "Fecha de terminación", "salario": "Salario", "cargo_id": "Cargo", "area_id": "Área", "sede_id": "Sede", "centro_costo_id": "Centro de costo",
    "jefe_inmediato_id": "Jefe inmediato", "horas_semanales": "Horas semanales", "modalidad": "Modalidad",
}  # fmt: skip
_MODELOS = {"cargo_id": Cargo, "area_id": Area, "sede_id": Sede, "centro_costo_id": CentroCosto,
            "jefe_inmediato_id": Colaborador}  # fmt: skip


async def _legible(session: AsyncSession, campo: str, valor) -> str:
    if valor is None:
        return "sin fecha" if campo == "fecha_fin_vigente" else "sin asignar"
    if campo == "tipo":
        return TIPOS_CONTRATO[valor]
    if campo == "fecha_fin_vigente":
        return fecha_en_letras(date.fromisoformat(valor))
    if campo in _MODELOS:
        return await _nombre_de(session, _MODELOS[campo], valor) or "sin asignar"
    if campo == "salario":
        return pesos(Decimal(str(valor)))
    if campo == "horas_semanales":
        return _numero(Decimal(str(valor)))
    return MODALIDADES.get(getattr(valor, "value", valor), str(valor))


async def _datos(
    session: AsyncSession, k: Contrato, c: dict, otrosi: Otrosi | None, hoy: date
) -> dict[str, str | None]:
    persona = await crud.obtener(session, Colaborador, k.colaborador_id, "Colaborador")
    empresa = await crud.obtener(session, Empresa, k.empresa_id, "Empresa")
    sede = await session.get(Sede, uuid.UUID(str(c["sede_id"]))) if c["sede_id"] else None
    salario = Decimal(str(c["salario"]))
    modalidad = getattr(c["modalidad"], "value", c["modalidad"])
    datos: dict[str, str | None] = {
        "empresa_nombre": empresa.razon_social,
        "empresa_nit": f"{empresa.nit}-{empresa.dv}",
        "nombre_completo": f"{persona.nombres} {persona.apellidos}",
        "nombres": persona.nombres,
        "apellidos": persona.apellidos,
        "tipo_documento": persona.tipo_documento.value,
        "tipo_documento_en_letras": TIPOS_IDENTIFICACION[persona.tipo_documento.value],
        "documento": persona.numero_documento,
        "fecha_nacimiento": _f(persona.fecha_nacimiento),
        "direccion": persona.direccion,
        "celular": persona.celular,
        "correo_personal": persona.email_personal,
        "correo_corporativo": persona.email_corporativo,
        "numero_contrato": k.numero,
        "tipo_contrato": TIPOS_CONTRATO[c["tipo"]],
        "cargo": await _nombre_de(session, Cargo, c["cargo_id"]),
        "area": await _nombre_de(session, Area, c["area_id"]),
        "sede": sede.nombre if sede else None,
        "sede_direccion": sede.direccion if sede else None,
        "jefe_inmediato": await _nombre_de(session, Colaborador, c["jefe_inmediato_id"]),
        "fecha_inicio": _f(k.fecha_inicio),
        "fecha_inicio_en_letras": fecha_en_letras(k.fecha_inicio),
        "fecha_fin": _f(k.fecha_fin_pactada),
        "fecha_fin_en_letras": fecha_en_letras(k.fecha_fin_pactada) if k.fecha_fin_pactada else None,
        "salario": pesos(salario),
        "salario_en_letras": pesos_en_letras(salario),
        "tipo_salario": k.tipo_salario.value,
        "horas_semanales": _numero(Decimal(str(c["horas_semanales"]))),
        "modalidad": MODALIDADES[modalidad],
        "periodo_prueba_dias": str(k.periodo_prueba_dias),
        "descripcion_obra": k.descripcion_obra,
        "fecha_hoy": _f(hoy),
        "fecha_hoy_en_letras": fecha_en_letras(hoy),
    }
    if otrosi:
        cambios = [
            f"{_CONDICIONES[campo]}: de {await _legible(session, campo, otrosi.valor_anterior.get(campo))} "
            f"a {await _legible(session, campo, nuevo)}"
            for campo, nuevo in otrosi.valor_nuevo.items()
        ]
        datos |= {
            "otrosi_fecha": _f(otrosi.vigente_desde),
            "otrosi_fecha_en_letras": fecha_en_letras(otrosi.vigente_desde),
            "otrosi_descripcion": otrosi.descripcion,
            "otrosi_cambios": "\n".join(cambios),
        }
    return datos


async def _contexto(
    session: AsyncSession, principal: Principal, datos: PrepararIn, hoy: date
) -> tuple[PlantillaDocumento, Contrato, Otrosi | None, list[ValorCampo]]:
    plantilla = await crud.obtener(session, PlantillaDocumento, datos.plantilla_id, "Plantilla")
    k = await contratos.obtener_visible(session, principal, datos.contrato_id)
    if plantilla.empresa_id != k.empresa_id:
        raise ReglaNegocio("La plantilla es de otra empresa")
    if k.estado == EstadoContrato.ANULADO:
        raise ReglaNegocio("El contrato está anulado")
    otrosi = None
    if plantilla.clase == ClasePlantilla.OTROSI:
        otrosi = await session.get(Otrosi, datos.otrosi_id) if datos.otrosi_id else None
        if otrosi is None or otrosi.contrato_id != k.id:
            raise ReglaNegocio("Elija el otrosí que va a documentar")
    condiciones = await _condiciones(session, k, otrosi)
    if plantilla.tipo_contrato and plantilla.tipo_contrato != condiciones["tipo"]:
        raise ReglaNegocio(
            f"La plantilla es para contratos de {TIPOS_CONTRATO[plantilla.tipo_contrato]} "
            f"y este es de {TIPOS_CONTRATO[condiciones['tipo']]}"
        )
    registrados = await _datos(session, k, condiciones, otrosi, hoy)
    valores = [
        ValorCampo(
            campo=c,
            descripcion=_descripcion(c),
            valor=registrados.get(c) or plantilla.valores_defecto.get(c),
            editable=not registrados.get(c),
        )
        for c in plantilla.campos
    ]
    return plantilla, k, otrosi, valores


# ---------- generar ----------


async def preparar(
    session: AsyncSession, principal: Principal, datos: PrepararIn, hoy: date
) -> list[ValorCampo]:
    return (await _contexto(session, principal, datos, hoy))[3]


async def generar(session: AsyncSession, principal: Principal, datos: GenerarIn, hoy: date) -> GeneradoOut:
    plantilla, k, otrosi, campos = await _contexto(session, principal, datos, hoy)
    escritos = {c: v.strip()[:5000] for c, v in datos.valores.items() if v.strip()}
    if fijos := [c.campo for c in campos if not c.editable and c.campo in escritos]:
        raise ReglaNegocio(
            f"Estos datos ya están registrados; corríjalos en la ficha o el contrato: {', '.join(fijos)}",
            codigo="dato_registrado",
        )
    valores = {c.campo: (escritos.get(c.campo) if c.editable else None) or c.valor for c in campos}
    if faltan := [c.descripcion for c in campos if not valores[c.campo]]:
        raise ReglaNegocio("Faltan datos para generar el documento", codigo="datos_faltantes", detalle=faltan)

    base = await asyncio.to_thread(almacenamiento.leer, plantilla.clave_almacenamiento)
    docx = await asyncio.to_thread(plantilla_word.llenar, base, valores)
    guardado = await asyncio.to_thread(almacenamiento.guardar_validado, docx, plantilla_word.MIME_DOCX)
    generado = DocumentoGenerado(
        plantilla_id=plantilla.id, contrato_id=k.id, otrosi_id=otrosi.id if otrosi else None, colaborador_id=k.colaborador_id,
        nombre=f"{plantilla.nombre} - {k.colaborador_nombre}"[:200], clave_almacenamiento=guardado.clave, sha256=guardado.sha256,
        valores=json.dumps(valores, ensure_ascii=False), generado_el=hoy,
    )  # fmt: skip
    session.add(generado)
    await session.commit()
    return (await _salida(session, [generado]))[0]


async def generar_lote(
    session: AsyncSession, principal: Principal, datos: LoteIn, hoy: date
) -> list[ResultadoLote]:
    """Un borrador por contrato; lo que falle en uno no detiene a los demás."""
    resultados = []
    for contrato_id in dict.fromkeys(datos.contrato_ids):
        r = ResultadoLote(contrato_id=contrato_id, colaborador="")
        try:
            r.colaborador = (
                await contratos.obtener_visible(session, principal, contrato_id)
            ).colaborador_nombre
            r.documento_id = (
                await generar(session, principal, GenerarIn(plantilla_id=datos.plantilla_id, contrato_id=contrato_id, valores=datos.valores), hoy)
            ).id  # fmt: skip
        except ErrorDominio as exc:
            r.error = exc.mensaje + (f": {', '.join(exc.detalle)}" if isinstance(exc.detalle, list) else "")
        resultados.append(r)
    return resultados


# ---------- consultar ----------


async def _salida(session: AsyncSession, docs: list[DocumentoGenerado]) -> list[GeneradoOut]:
    if not docs:
        return []
    plantillas = {
        p.id: f"{p.nombre} (versión {p.numero_version})"
        for p in await session.scalars(
            select(PlantillaDocumento)
            .where(PlantillaDocumento.id.in_({d.plantilla_id for d in docs}))
            .execution_options(incluir_borrados=True)
        )
    }
    firmas = dict(
        (
            await session.execute(
                select(SolicitudFirma.archivo_id, SolicitudFirma.estado)
                .where(SolicitudFirma.archivo_id.in_({d.archivo_id for d in docs if d.archivo_id}))
                .order_by(SolicitudFirma.created_at)
            )
        ).all()
    )
    salida = []
    for d in docs:
        o = GeneradoOut.model_validate(d)
        o.plantilla = plantillas.get(d.plantilla_id, "")
        o.estado_firma = firmas[d.archivo_id].value if d.archivo_id in firmas else None
        salida.append(o)
    return salida


async def listar(session: AsyncSession, principal: Principal, contrato_id: uuid.UUID) -> list[GeneradoOut]:
    await contratos.obtener_visible(session, principal, contrato_id)
    docs = await session.scalars(
        select(DocumentoGenerado)
        .where(DocumentoGenerado.contrato_id == contrato_id)
        .order_by(DocumentoGenerado.created_at.desc())
    )
    return await _salida(session, list(docs))


async def _generado(session: AsyncSession, principal: Principal, id_: uuid.UUID) -> DocumentoGenerado:
    d = await session.get(DocumentoGenerado, id_)
    if d is None:
        raise NoEncontrado("Documento no encontrado")
    await contratos.obtener_visible(session, principal, d.contrato_id)
    return d


async def _pdf(docx: bytes) -> bytes:
    try:
        return await asyncio.to_thread(plantilla_word.a_pdf, docx)
    except plantilla_word.ConversionNoDisponible as exc:
        raise ReglaNegocio(
            f"{exc}. Descargue el Word, guárdelo como PDF y súbalo aquí", codigo="sin_conversion_pdf"
        ) from exc


async def contenido(
    session: AsyncSession, principal: Principal, id_: uuid.UUID, formato: str
) -> tuple[str, str, bytes]:
    d = await _generado(session, principal, id_)
    docx = await asyncio.to_thread(almacenamiento.leer, d.clave_almacenamiento)
    if formato == "pdf":
        return f"{d.nombre}.pdf", "application/pdf", await _pdf(docx)
    return f"{d.nombre}.docx", plantilla_word.MIME_DOCX, docx


async def paquete(session: AsyncSession, principal: Principal, ids: list[uuid.UUID]) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for i, id_ in enumerate(dict.fromkeys(ids), start=1):
            nombre, _, docx = await contenido(session, principal, id_, "word")
            z.writestr(f"{i:02d} {re.sub(r'[^\w .()-]', '_', nombre)}", docx)
    return salida.getvalue()


# ---------- aprobar o descartar ----------


async def archivar(
    session: AsyncSession,
    principal: Principal,
    id_: uuid.UUID,
    *,
    pdf_manual: bytes | None,
    enviar_a_firma: bool,
) -> ArchivadoOut:
    """Lleva el PDF al expediente y, si se pide, lo envía a firma del colaborador."""
    d = await _generado(session, principal, id_)
    if d.archivo_id:
        raise ReglaNegocio("Este documento ya está en el expediente")
    if pdf_manual is not None and not pdf_manual.startswith(b"%PDF-"):
        raise ReglaNegocio("El archivo debe ser un PDF", codigo="archivo_invalido")
    pdf = pdf_manual or await _pdf(await asyncio.to_thread(almacenamiento.leer, d.clave_almacenamiento))
    clase = ClasePlantilla.OTROSI if d.otrosi_id else ClasePlantilla.CONTRATO
    tipo = await session.scalar(select(TipoDocumento).where(TipoDocumento.codigo == TIPO_ARCHIVO[clase]))
    archivo = await documentos.subir(
        session, principal, contenido=pdf, nombre_original=f"{d.nombre}.pdf", tipo_documento_id=tipo.id,
        colaborador_id=d.colaborador_id, empresa_id=None, entidad="contrato", entidad_id=d.contrato_id, vence_el=None,
        descripcion=d.nombre,
    )  # fmt: skip
    d.archivo_id = archivo.id
    await session.commit()
    aviso = None
    if enviar_a_firma:
        r = await documentos.solicitar_firmas(
            session, principal, archivo.id, ds.SolicitarFirmaIn(colaborador_ids=[d.colaborador_id], mensaje="Lea y firme el documento.")
        )  # fmt: skip
        aviso = r.omitidos[0]["motivo"] if r.omitidos else None
    return ArchivadoOut(documento=(await _salida(session, [d]))[0], aviso=aviso)


async def descartar(session: AsyncSession, principal: Principal, id_: uuid.UUID) -> None:
    d = await _generado(session, principal, id_)
    if d.archivo_id:
        raise ReglaNegocio("El documento ya está en el expediente: elimínelo desde allí")
    clave = d.clave_almacenamiento
    await session.delete(d)
    await session.commit()
    await asyncio.to_thread(almacenamiento.eliminar, clave)
