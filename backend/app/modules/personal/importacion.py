"""Carga masiva de colaboradores desde Excel, con contrato y afiliaciones opcionales.

Flujo: plantilla descargable → vista previa (valida todo sin guardar y reporta errores por fila) →
importación atómica (si una sola fila falla no se guarda nada). Los contratos pasan por la misma
validación normativa y crean el mismo onboarding que la creación individual.
"""

import io
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import hash_busqueda
from app.core.errors import ErrorDominio, Prohibido, ReglaNegocio
from app.core.rbac import Alcance, Principal
from app.modules.contratos import schemas as contratos_schemas
from app.modules.contratos import service as contratos
from app.modules.organizacion.models import Area, Cargo, Empresa, Sede
from app.modules.personal import schemas
from app.modules.personal.models import Afiliacion, Colaborador, EntidadSS, TipoDocumento, TipoEntidadSS
from app.shared import crud

MAX_BYTES = 2 * 1024 * 1024
MAX_FILAS = 1000

# (clave, encabezado, obligatorio, ayuda)
COLUMNAS: list[tuple[str, str, bool, str]] = [
    ("tipo_documento", "Tipo de documento", True, "CC, CE, TI, PA, PPT o PEP"),
    ("numero_documento", "Número de documento", True, "Sin puntos ni espacios"),
    ("nombres", "Nombres", True, ""),
    ("apellidos", "Apellidos", True, ""),
    ("fecha_nacimiento", "Fecha de nacimiento", True, "dd/mm/aaaa"),
    ("sexo", "Sexo", True, "F, M o I (según el documento)"),
    ("email_corporativo", "Correo corporativo", False, ""),
    ("celular", "Celular", False, "Solo números"),
    ("municipio_dane", "Municipio (código DANE)", False, "5 dígitos, p. ej. 11001"),
    (
        "cargo",
        "Cargo",
        False,
        "Nombre exacto de un cargo de la hoja Listas. Si se llena, se crea el contrato",
    ),
    (
        "tipo_contrato",
        "Tipo de contrato",
        False,
        "indefinido (por defecto), fijo, obra_labor, aprendizaje, practica_laboral u ocasional",
    ),
    ("area", "Área", False, "Nombre exacto de la hoja Listas"),
    ("sede", "Sede", False, "Nombre exacto de la hoja Listas"),
    (
        "jefe_documento",
        "Documento del jefe inmediato",
        False,
        "De un colaborador ya registrado o de otra fila del archivo",
    ),
    ("fecha_inicio", "Fecha de inicio", False, "dd/mm/aaaa. Obligatoria si hay contrato"),
    ("fecha_fin", "Fecha de terminación pactada", False, "Obligatoria en término fijo"),
    ("salario", "Salario mensual", False, "Sin puntos de miles. Obligatorio si hay contrato"),
    ("horas_semanales", "Horas semanales", False, "Obligatorio si hay contrato"),
    (
        "modalidad",
        "Modalidad",
        False,
        "presencial (por defecto), remoto, teletrabajo, trabajo_en_casa o hibrido",
    ),
    ("periodo_prueba_dias", "Periodo de prueba (días)", False, "Por escrito; máximo el vigente"),
    ("sabado_laboral", "Sábado laboral", False, "SI o NO (define si el sábado es día hábil)"),
    ("descripcion_obra", "Descripción de la obra", False, "Obligatoria en obra o labor"),
    ("eps_nit", "NIT de la EPS", False, "De la hoja Listas"),
    ("afp_nit", "NIT del fondo de pensiones", False, "De la hoja Listas"),
    ("arl_nit", "NIT de la ARL", False, "De la hoja Listas"),
    ("nivel_riesgo_arl", "Nivel de riesgo ARL", False, "1 a 5; si se omite, el del cargo"),
    ("ccf_nit", "NIT de la caja de compensación", False, "De la hoja Listas"),
]
ETIQUETAS = {c: e for c, e, _, _ in COLUMNAS}
_AFILIACIONES = (("eps_nit", TipoEntidadSS.EPS), ("afp_nit", TipoEntidadSS.AFP), ("arl_nit", TipoEntidadSS.ARL), ("ccf_nit", TipoEntidadSS.CCF))  # fmt: skip
_CAMPOS_CONTRATO = ("cargo", "tipo_contrato", "area", "sede", "jefe_documento", "fecha_inicio", "fecha_fin", "salario", "horas_semanales", "periodo_prueba_dias", "descripcion_obra")  # fmt: skip


class FilaResultado(BaseModel):
    fila: int
    nombre: str | None
    con_contrato: bool
    afiliaciones: int
    errores: list[str]
    advertencias: list[str]


class ResultadoImportacion(BaseModel):
    total: int
    validas: int
    con_errores: int
    importadas: int
    filas: list[FilaResultado]


@dataclass
class _Fila:
    numero: int
    valores: dict[str, object]
    errores: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)
    colaborador: schemas.ColaboradorCrear | None = None
    contrato: contratos_schemas.ContratoCrear | None = None
    jefe_doc: str | None = None
    afiliaciones: list[tuple[EntidadSS, int | None]] = field(default_factory=list)


# ---------- plantilla ----------


def _normalizar(texto: str) -> str:
    return " ".join(str(texto).replace("*", "").strip().lower().split())


async def plantilla(session: AsyncSession, empresa_id: uuid.UUID) -> bytes:
    await crud.obtener(session, Empresa, empresa_id, "Empresa")
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Colaboradores"
    negrita = Font(bold=True, color="FFFFFF")
    for i, (_, etiqueta, obligatorio, _ayuda) in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(row=1, column=i, value=f"{etiqueta}{' *' if obligatorio else ''}")
        celda.font = negrita
        celda.fill = PatternFill("solid", fgColor="0F766E" if obligatorio else "64748B")
        hoja.column_dimensions[celda.column_letter].width = max(16, len(etiqueta) + 4)
    hoja.freeze_panes = "A2"
    for clave, opciones in (
        ("tipo_documento", [t.value for t in TipoDocumento]),
        ("sexo", ["F", "M", "I"]),
        ("tipo_contrato", [t.value for t in contratos_schemas.TipoContrato]),
        ("modalidad", [m.value for m in contratos_schemas.Modalidad]),
        ("sabado_laboral", ["SI", "NO"]),
    ):
        letra = hoja.cell(row=1, column=[c for c, *_ in COLUMNAS].index(clave) + 1).column_letter
        validacion = DataValidation(type="list", formula1=f'"{",".join(opciones)}"', allow_blank=True)
        validacion.add(f"{letra}2:{letra}{MAX_FILAS + 1}")
        hoja.add_data_validation(validacion)

    instrucciones = libro.create_sheet("Instrucciones")
    instrucciones.append(["Columna", "Obligatoria", "Indicaciones"])
    for _, etiqueta, obligatorio, ayuda in COLUMNAS:
        instrucciones.append([etiqueta, "Sí" if obligatorio else "No", ayuda])
    instrucciones.append([])
    instrucciones.append(["Una fila por colaborador. Si llena el cargo se crea el contrato con la misma validación normativa que en la plataforma."])  # fmt: skip
    instrucciones.append(
        ["Si una sola fila tiene errores no se importa nada: la vista previa le indica qué corregir."]
    )
    instrucciones.append([f"Máximo {MAX_FILAS} filas por archivo."])
    for celda in instrucciones[1]:
        celda.font = Font(bold=True)
    instrucciones.column_dimensions["A"].width = 34
    instrucciones.column_dimensions["C"].width = 90

    listas = libro.create_sheet("Listas")
    listas.append(["Cargos", "Áreas", "Sedes", "", "Entidad", "Tipo", "NIT"])
    for celda in listas[1]:
        celda.font = Font(bold=True)

    async def nombres(modelo) -> list[str]:
        return list(
            await session.scalars(
                select(modelo.nombre)
                .where(modelo.empresa_id == empresa_id, modelo.deleted_at.is_(None))
                .order_by(modelo.nombre)
            )
        )

    columnas = [await nombres(Cargo), await nombres(Area), await nombres(Sede)]
    entidades = list(
        await session.scalars(
            select(EntidadSS).where(EntidadSS.activa.is_(True)).order_by(EntidadSS.tipo, EntidadSS.nombre)
        )
    )
    for i in range(max([len(c) for c in columnas] + [len(entidades)])):
        fila = [c[i] if i < len(c) else None for c in columnas] + [None]
        if i < len(entidades):
            e = entidades[i]
            fila += [e.nombre, e.tipo.value, e.nit]
        listas.append(fila)
    for letra, ancho in (("A", 36), ("B", 28), ("C", 24), ("E", 40), ("G", 14)):
        listas.column_dimensions[letra].width = ancho

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


# ---------- lectura ----------


def _texto(valor: object) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip()
    return texto or None


def _fecha(valor: object, etiqueta: str, errores: list[str]) -> date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    errores.append(f"{etiqueta}: «{texto}» no es una fecha válida (use dd/mm/aaaa)")
    return None


def _decimal(valor: object, etiqueta: str, errores: list[str]) -> Decimal | None:
    texto = _texto(valor)
    if texto is None:
        return None
    try:
        return Decimal(texto.replace(" ", "").replace("$", ""))
    except InvalidOperation:
        errores.append(f"{etiqueta}: «{texto}» no es un número")
        return None


def leer(contenido: bytes) -> list[_Fila]:
    if len(contenido) > MAX_BYTES:
        raise ReglaNegocio("El archivo supera 2 MB")
    if not contenido.startswith(b"PK\x03\x04"):
        raise ReglaNegocio("El archivo debe ser un Excel (.xlsx) generado a partir de la plantilla")
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 — archivo corrupto o de otro formato
        raise ReglaNegocio("No se pudo leer el archivo de Excel") from exc
    hoja = libro["Colaboradores"] if "Colaboradores" in libro.sheetnames else libro.worksheets[0]
    filas = hoja.iter_rows(values_only=True)
    encabezados = next(filas, None)
    if not encabezados:
        raise ReglaNegocio("El archivo está vacío")
    por_nombre = {_normalizar(e): c for c, e, _, _ in COLUMNAS} | {c: c for c, *_ in COLUMNAS}
    indices = {
        por_nombre[_normalizar(h)]: i for i, h in enumerate(encabezados) if h and _normalizar(h) in por_nombre
    }
    faltantes = [ETIQUETAS[c] for c, _, obligatorio, _ in COLUMNAS if obligatorio and c not in indices]
    if faltantes:
        raise ReglaNegocio("Faltan columnas obligatorias: " + ", ".join(faltantes), detalle=faltantes)
    salida: list[_Fila] = []
    for numero, fila in enumerate(filas, start=2):
        valores = {c: fila[i] if i < len(fila) else None for c, i in indices.items()}
        if all(_texto(v) is None for v in valores.values()):
            continue
        salida.append(_Fila(numero=numero, valores=valores))
        if len(salida) > MAX_FILAS:
            raise ReglaNegocio(f"El archivo supera el máximo de {MAX_FILAS} filas")
    if not salida:
        raise ReglaNegocio("El archivo no tiene filas con datos")
    return salida


# ---------- validación ----------


def _errores_pydantic(exc: ValidationError) -> list[str]:
    salida = []
    for e in exc.errors():
        campo = str(e["loc"][0]) if e["loc"] else ""
        etiqueta = ETIQUETAS.get(campo, ETIQUETAS.get({"tipo": "tipo_contrato", "fecha_fin_pactada": "fecha_fin"}.get(campo, ""), campo))  # fmt: skip
        salida.append(f"{etiqueta}: {_mensaje(e)}" if etiqueta else _mensaje(e))
    return salida


_FORMATOS = {
    "sexo": "use F, M o I",
    "numero_documento": "solo letras y números, de 3 a 20 caracteres",
    "celular": "solo números, de 7 a 15 dígitos",
    "municipio_dane": "debe tener 5 dígitos",
}


def _mensaje(e: dict) -> str:
    """Traduce los errores de validación más comunes; los de las reglas propias ya vienen en español."""
    tipo, ctx = e["type"], e.get("ctx") or {}
    if "valid email" in e["msg"]:
        return "correo no válido"
    if tipo == "value_error":
        return e["msg"].removeprefix("Value error, ")
    if tipo == "enum":
        return (
            f"valor no permitido (use: {ctx.get('expected', '').replace(' or ', ', ').replace(chr(39), '')})"
        )
    if tipo in ("string_too_short", "missing"):
        return "es obligatorio" if e.get("input") in ("", None) else "es demasiado corto"
    if tipo == "string_too_long":
        return "es demasiado largo"
    if tipo == "string_pattern_mismatch":
        return _FORMATOS.get(str(e["loc"][0]) if e["loc"] else "", "formato no válido")
    if tipo in ("greater_than", "greater_than_equal"):
        return "debe ser mayor que cero" if str(ctx.get("gt", "")) == "0" else "valor demasiado bajo"
    if tipo.startswith(("decimal", "int", "float")):
        return "debe ser un número"
    if tipo.startswith("date"):
        return "fecha no válida"
    return e["msg"]


async def _validar(session: AsyncSession, empresa_id: uuid.UUID, filas: list[_Fila]) -> None:
    async def por_nombre(modelo) -> dict[str, object]:
        registros = await session.scalars(
            select(modelo).where(modelo.empresa_id == empresa_id, modelo.deleted_at.is_(None))
        )
        return {_normalizar(r.nombre): r for r in registros}

    cargos, areas, sedes = await por_nombre(Cargo), await por_nombre(Area), await por_nombre(Sede)
    entidades = {
        (e.tipo, e.nit): e for e in await session.scalars(select(EntidadSS).where(EntidadSS.activa.is_(True)))
    }
    documentos_archivo: dict[str, int] = {}

    for f in filas:
        v = f.valores
        datos = {c: _texto(v.get(c)) for c, *_ in COLUMNAS}
        nacimiento = _fecha(v.get("fecha_nacimiento"), ETIQUETAS["fecha_nacimiento"], f.errores)
        if nacimiento is None and not any(e.startswith(ETIQUETAS["fecha_nacimiento"]) for e in f.errores):
            f.errores.append(f"{ETIQUETAS['fecha_nacimiento']}: es obligatoria")
        try:
            f.colaborador = schemas.ColaboradorCrear(
                empresa_id=empresa_id,
                tipo_documento=(datos["tipo_documento"] or "").upper(),
                numero_documento=datos["numero_documento"] or "",
                nombres=datos["nombres"] or "",
                apellidos=datos["apellidos"] or "",
                fecha_nacimiento=nacimiento or date(1900, 1, 1),  # la fila ya tiene el error
                sexo=(datos["sexo"] or "").upper(),
                email_corporativo=datos["email_corporativo"],
                celular=datos["celular"],
                municipio_dane=datos["municipio_dane"],
            )
        except ValidationError as exc:
            f.errores += _errores_pydantic(exc)

        documento = datos["numero_documento"]
        if documento:
            if documento in documentos_archivo:
                f.errores.append(f"Documento repetido en el archivo (fila {documentos_archivo[documento]})")
            else:
                documentos_archivo[documento] = f.numero
            existente = await session.scalar(
                select(Colaborador.id).where(
                    Colaborador.empresa_id == empresa_id,
                    Colaborador.numero_documento_hash == hash_busqueda(documento),
                    Colaborador.deleted_at.is_(None),
                )
            )
            if existente:
                f.errores.append("Ya existe un colaborador con ese número de documento")

        if any(datos[c] for c in _CAMPOS_CONTRATO):
            cargo = cargos.get(_normalizar(datos["cargo"] or ""))
            if not datos["cargo"]:
                f.errores.append(f"{ETIQUETAS['cargo']}: es obligatorio para crear el contrato")
            elif cargo is None:
                f.errores.append(f"{ETIQUETAS['cargo']}: «{datos['cargo']}» no existe en la empresa")
            area = sede = None
            if datos["area"] and (area := areas.get(_normalizar(datos["area"]))) is None:
                f.errores.append(f"{ETIQUETAS['area']}: «{datos['area']}» no existe en la empresa")
            if datos["sede"] and (sede := sedes.get(_normalizar(datos["sede"]))) is None:
                f.errores.append(f"{ETIQUETAS['sede']}: «{datos['sede']}» no existe en la empresa")
            inicio = _fecha(v.get("fecha_inicio"), ETIQUETAS["fecha_inicio"], f.errores)
            fin = _fecha(v.get("fecha_fin"), ETIQUETAS["fecha_fin"], f.errores)
            salario = _decimal(v.get("salario"), ETIQUETAS["salario"], f.errores)
            horas = _decimal(v.get("horas_semanales"), ETIQUETAS["horas_semanales"], f.errores)
            prueba = _decimal(v.get("periodo_prueba_dias"), ETIQUETAS["periodo_prueba_dias"], f.errores)
            for clave, valor in (("fecha_inicio", inicio), ("salario", salario), ("horas_semanales", horas)):
                if valor is None and not any(e.startswith(ETIQUETAS[clave]) for e in f.errores):
                    f.errores.append(f"{ETIQUETAS[clave]}: es obligatorio para crear el contrato")
            f.jefe_doc = datos["jefe_documento"]
            if cargo is not None and inicio and salario and horas:
                try:
                    f.contrato = contratos_schemas.ContratoCrear(
                        colaborador_id=uuid.uuid4(),  # se asigna al guardar
                        tipo=(datos["tipo_contrato"] or "indefinido").lower(),
                        cargo_id=cargo.id,
                        area_id=area.id if area else None,
                        sede_id=sede.id if sede else None,
                        fecha_inicio=inicio,
                        fecha_fin_pactada=fin,
                        descripcion_obra=datos["descripcion_obra"],
                        salario=salario,
                        horas_semanales=horas,
                        modalidad=(datos["modalidad"] or "presencial").lower(),
                        periodo_prueba_dias=int(prueba or 0),
                        sabado_laboral=(datos["sabado_laboral"] or "NO").upper()
                        in ("SI", "SÍ", "S", "TRUE", "1"),
                    )
                    f.advertencias += await contratos.validar_normativa(session, f.contrato)
                except ValidationError as exc:
                    f.errores += _errores_pydantic(exc)
                    f.contrato = None
                except ErrorDominio as exc:
                    f.errores += (
                        [str(d) for d in exc.detalle] if isinstance(exc.detalle, list) else [exc.mensaje]
                    )
                    f.contrato = None

            for clave, tipo in _AFILIACIONES:
                nit = datos[clave]
                if not nit:
                    continue
                entidad = entidades.get((tipo, nit))
                if entidad is None:
                    f.errores.append(f"{ETIQUETAS[clave]}: no hay una {tipo.value} activa con NIT {nit}")
                    continue
                nivel = None
                if tipo == TipoEntidadSS.ARL:
                    nivel_texto = datos["nivel_riesgo_arl"]
                    nivel = int(nivel_texto) if nivel_texto and nivel_texto.isdigit() else (cargo.nivel_riesgo_arl if cargo else None)  # fmt: skip
                    if nivel is None or not 1 <= nivel <= 5:
                        f.errores.append(f"{ETIQUETAS['nivel_riesgo_arl']}: debe ser de 1 a 5")
                f.afiliaciones.append((entidad, nivel))
        elif any(datos[c] for c, _ in _AFILIACIONES):
            f.errores.append("Las afiliaciones requieren el contrato (cargo y fecha de inicio)")

    # El jefe puede estar registrado o venir en otra fila del archivo.
    for f in filas:
        if not f.jefe_doc:
            continue
        if f.jefe_doc == _texto(f.valores.get("numero_documento")):
            f.errores.append("Un colaborador no puede ser su propio jefe inmediato")
        elif f.jefe_doc in documentos_archivo:
            jefe = next(x for x in filas if x.numero == documentos_archivo[f.jefe_doc])
            if jefe.errores:
                f.errores.append(f"El jefe inmediato (fila {jefe.numero}) tiene errores")
        elif not await session.scalar(
            select(Colaborador.id).where(
                Colaborador.empresa_id == empresa_id,
                Colaborador.numero_documento_hash == hash_busqueda(f.jefe_doc),
                Colaborador.deleted_at.is_(None),
            )
        ):
            f.errores.append(f"{ETIQUETAS['jefe_documento']}: no existe un colaborador con ese documento")


def _resultado(filas: list[_Fila], importadas: int) -> ResultadoImportacion:
    salida = [
        FilaResultado(
            fila=f.numero,
            nombre=" ".join(
                x for x in (_texto(f.valores.get("nombres")), _texto(f.valores.get("apellidos"))) if x
            )
            or None,
            con_contrato=f.contrato is not None,
            afiliaciones=len(f.afiliaciones),
            errores=f.errores,
            advertencias=f.advertencias,
        )
        for f in filas
    ]
    con_errores = sum(1 for f in filas if f.errores)
    return ResultadoImportacion(
        total=len(filas),
        validas=len(filas) - con_errores,
        con_errores=con_errores,
        importadas=importadas,
        filas=salida,
    )


def _verificar_permisos(principal: Principal, filas: list[_Fila]) -> None:
    if any(f.contrato or f.jefe_doc for f in filas) and not principal.tiene(
        "contratos:gestionar", Alcance.EMPRESA
    ):
        raise Prohibido("Importar contratos requiere el permiso contratos:gestionar", codigo="sin_permiso")


async def vista_previa(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID, contenido: bytes
) -> ResultadoImportacion:
    await crud.obtener(session, Empresa, empresa_id, "Empresa")
    filas = leer(contenido)
    await _validar(session, empresa_id, filas)
    _verificar_permisos(principal, filas)
    return _resultado(filas, 0)


async def importar(
    session: AsyncSession, principal: Principal, empresa_id: uuid.UUID, contenido: bytes
) -> ResultadoImportacion:
    """Todo o nada: si alguna fila tiene errores no se guarda ninguna."""
    await crud.obtener(session, Empresa, empresa_id, "Empresa")
    filas = leer(contenido)
    await _validar(session, empresa_id, filas)
    _verificar_permisos(principal, filas)
    previo = _resultado(filas, 0)
    if previo.con_errores:
        raise ReglaNegocio(
            f"{previo.con_errores} filas tienen errores; corríjalas y vuelva a cargar el archivo",
            codigo="importacion_con_errores",
            detalle=previo.model_dump(mode="json"),
        )

    ids: dict[str, uuid.UUID] = {}
    for f in filas:
        datos = f.colaborador
        if datos is None:  # imposible: una fila sin colaborador válido tiene errores
            raise ReglaNegocio(f"Fila {f.numero}: datos del colaborador inválidos")
        colaborador = Colaborador(
            **datos.model_dump(), numero_documento_hash=hash_busqueda(datos.numero_documento)
        )
        session.add(colaborador)
        await session.flush()
        ids[datos.numero_documento] = colaborador.id

    try:
        for f in filas:
            if f.contrato is None:
                continue
            colaborador_id = ids[f.colaborador.numero_documento]
            jefe_id = None
            if f.jefe_doc:
                jefe_id = ids.get(f.jefe_doc) or await session.scalar(
                    select(Colaborador.id).where(
                        Colaborador.empresa_id == empresa_id,
                        Colaborador.numero_documento_hash == hash_busqueda(f.jefe_doc),
                        Colaborador.deleted_at.is_(None),
                    )
                )
            await contratos.crear_sin_confirmar(
                session,
                f.contrato.model_copy(
                    update={"colaborador_id": colaborador_id, "jefe_inmediato_id": jefe_id}
                ),
            )
            for entidad, nivel in f.afiliaciones:
                session.add(
                    Afiliacion(
                        colaborador_id=colaborador_id,
                        tipo=entidad.tipo,
                        entidad_id=entidad.id,
                        fecha_afiliacion=f.contrato.fecha_inicio,
                        nivel_riesgo_arl=nivel,
                    )
                )
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    total = await session.scalar(select(func.count()).where(Colaborador.id.in_(ids.values())))
    return _resultado(filas, total or 0)
