"""Entorno local de demostración sin PostgreSQL: `python -m scripts.dev_sqlite`.

- Crea backend/.env (si no existe) con secretos aleatorios, base SQLite y un ADMIN_TH de prueba.
- Crea las tablas, aplica la semilla y carga datos ficticios de demostración.

Solo para desarrollo: en SQLite no existen las restricciones exclusivas de PostgreSQL
(EXCLUDE de vigencias, índices parciales). Producción usa PostgreSQL + Alembic.
"""

import asyncio
import base64
import os
import secrets
import unicodedata
from datetime import UTC, date, timedelta
from decimal import Decimal

from app.core.config import ARCHIVO_ENV


def _crear_env() -> None:
    if ARCHIVO_ENV.exists():
        return
    # backend/.env -> dev.db; otro archivo (p. ej. .env.e2e) -> su propia base y carpeta de archivos.
    sufijo = (
        "" if ARCHIVO_ENV.name == ".env" else "_" + ARCHIVO_ENV.name.removeprefix(".env.").replace(".", "_")
    )
    base = ARCHIVO_ENV.parent / f"dev{sufijo}.db"
    archivos = ARCHIVO_ENV.parent / f"archivos{sufijo}"
    contenido = f"""# Generado por scripts/dev_sqlite.py — SOLO DESARROLLO LOCAL. No subir al repositorio.
APP_ENV=desarrollo
DATABASE_URL=sqlite+aiosqlite:///{base.as_posix()}
JWT_SECRET={secrets.token_urlsafe(48)}
DATA_ENCRYPTION_KEYS=1:{base64.b64encode(os.urandom(32)).decode()}
DATA_ENCRYPTION_KEY_ACTIVA=1
DATA_HASH_KEY={secrets.token_urlsafe(32)}
COOKIE_SECURE=false
ADMIN_EMAIL=admin.demo@empresa.com.co
ADMIN_PASSWORD=Demo{secrets.token_hex(6)}9
ALMACENAMIENTO_DIR={archivos.as_posix()}
"""
    ARCHIVO_ENV.write_text(contenido, encoding="utf-8")
    print(f"Creado {ARCHIVO_ENV} (credenciales del admin de prueba en ADMIN_EMAIL / ADMIN_PASSWORD)")


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


async def _demo(session) -> None:
    from sqlalchemy import select

    from app.core.crypto import hash_busqueda
    from app.modules.contratos.models import Contrato, EstadoContrato, Modalidad
    from app.modules.organizacion.models import Area, Cargo, Empresa, Sede
    from app.modules.personal.models import Colaborador, EstadoColaborador, TipoDocumento
    from app.reglas_legales.contratos import TipoContrato, TipoSalario
    from app.reglas_legales.identificacion import digito_verificacion_nit

    if await session.scalar(select(Empresa.id)):
        return
    nit = "901234567"  # NIT ficticio de demostración
    empresa = Empresa(
        nit=nit, dv=str(digito_verificacion_nit(nit)), razon_social="Demostración Andina S.A.S.", ciiu="7020"
    )
    session.add(empresa)
    await session.flush()
    sede = Sede(
        empresa_id=empresa.id, nombre="Sede principal", municipio_dane="11001", direccion="Calle 100 # 10-20"
    )
    ops = Area(empresa_id=empresa.id, nombre="Operaciones")
    th = Area(empresa_id=empresa.id, nombre="Talento Humano")
    session.add_all([sede, ops, th])
    await session.flush()
    tecnico = Cargo(
        empresa_id=empresa.id,
        nombre="Técnico de campo",
        area_id=ops.id,
        nivel_riesgo_arl=4,
        requiere_dotacion=True,
        es_critico=True,
    )
    analista = Cargo(
        empresa_id=empresa.id, nombre="Analista de Talento Humano", area_id=th.id, nivel_riesgo_arl=1
    )
    session.add_all([tecnico, analista])
    await session.flush()

    personas = [
        ("1010101010", "Laura", "Gómez Ruiz", "F", "1988-03-14"),
        ("2020202020", "Andrés", "Pérez Mora", "M", "1992-07-02"),
        ("3030303030", "Camila", "Rojas Díaz", "F", "1995-11-23"),
        ("4040404040", "Julián", "Castro Peña", "M", "1990-01-30"),
        ("5050505050", "Valentina", "Ospina León", "F", "1993-04-18"),
        ("6060606060", "Mateo", "Herrera Cruz", "M", "1997-09-05"),
    ]
    colaboradores = []
    for doc, nombres, apellidos, sexo, nacimiento in personas:
        c = Colaborador(
            empresa_id=empresa.id,
            tipo_documento=TipoDocumento.CC,
            numero_documento=doc,
            numero_documento_hash=hash_busqueda(doc),
            nombres=nombres,
            apellidos=apellidos,
            sexo=sexo,
            fecha_nacimiento=date.fromisoformat(nacimiento),
            estado=EstadoColaborador.ACTIVO,
            fecha_ingreso_empresa=date(2025, 2, 1),
            email_corporativo=_sin_tildes(f"{nombres}.{apellidos.split()[0]}@demo.com.co".lower()),
        )
        session.add(c)
        colaboradores.append(c)
    await session.flush()
    jefe = colaboradores[0]
    hoy = date.today()

    def contrato(c, numero, tipo, cargo, area, inicio, fin=None, jefe_id=None, salario="2800000"):
        return Contrato(
            empresa_id=empresa.id, colaborador_id=c.id, numero=numero, tipo=tipo, cargo_id=cargo.id, area_id=area.id,
            sede_id=sede.id, jefe_inmediato_id=jefe_id, fecha_inicio=inicio, fecha_fin_pactada=fin, fecha_fin_vigente=fin,
            salario=Decimal(salario), tipo_salario=TipoSalario.ORDINARIO, horas_semanales=Decimal(42),
            modalidad=Modalidad.PRESENCIAL, periodo_prueba_dias=0, estado=EstadoContrato.VIGENTE,
        )  # fmt: skip

    session.add_all(
        [
            contrato(
                jefe,
                "CT-2025-00001",
                TipoContrato.INDEFINIDO,
                analista,
                th,
                date(2025, 2, 1),
                salario="4500000",
            ),
            contrato(
                colaboradores[1],
                "CT-2025-00002",
                TipoContrato.FIJO,
                tecnico,
                ops,
                date(2025, 2, 1),
                hoy + timedelta(days=20),
                jefe.id,
            ),
            contrato(
                colaboradores[2],
                "CT-2025-00003",
                TipoContrato.FIJO,
                tecnico,
                ops,
                date(2025, 2, 1),
                hoy + timedelta(days=50),
                jefe.id,
            ),
            contrato(
                colaboradores[3],
                "CT-2025-00004",
                TipoContrato.INDEFINIDO,
                tecnico,
                ops,
                date(2025, 2, 1),
                jefe_id=jefe.id,
            ),
            *[
                contrato(
                    c,
                    f"CT-2025-0000{i}",
                    TipoContrato.INDEFINIDO,
                    tecnico,
                    ops,
                    date(2025, 2, 1),
                    jefe_id=jefe.id,
                )
                for i, c in enumerate(colaboradores[4:], start=5)
            ],
        ]
    )
    await session.commit()
    print(
        "Datos de demostración cargados (empresa, 6 colaboradores ficticios, 2 contratos fijos por vencer)."
    )


async def _usuario_colaborador(session) -> None:
    """Usuario de prueba con rol COLABORADOR vinculado a la primera colaboradora de la demo (autoservicio)."""
    from sqlalchemy import select

    from app.core.rbac import Alcance
    from app.core.security import hash_password
    from app.modules.personal.models import Colaborador
    from app.modules.seguridad.models import Rol, Usuario, UsuarioRol

    email = "laura.demo@empresa.com.co"
    if await session.scalar(select(Usuario.id).where(Usuario.email == email)):
        return
    lineas = ARCHIVO_ENV.read_text(encoding="utf-8").splitlines()
    if not any(linea.startswith("DEMO_COLABORADOR_PASSWORD=") for linea in lineas):
        with ARCHIVO_ENV.open("a", encoding="utf-8") as f:
            f.write(
                f"DEMO_COLABORADOR_EMAIL={email}\nDEMO_COLABORADOR_PASSWORD=Demo{secrets.token_hex(5)}3\n"
            )
    laura = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Laura"))
    rol = await session.scalar(select(Rol).where(Rol.codigo == "COLABORADOR"))
    session.add(
        Usuario(
            email=email,
            nombre="Laura Gómez Ruiz",
            password_hash=hash_password(_leer_env("DEMO_COLABORADOR_PASSWORD")),
            colaborador_id=laura.id,
            activo=True,
            debe_cambiar_password=False,  # solo demostración
            intentos_fallidos=0,
            token_version=1,
            asignaciones=[UsuarioRol(rol=rol, alcance=Alcance.PROPIO)],
        )
    )
    await session.commit()


async def _demo_formacion(session) -> None:
    """Curso con evaluación, requisito del cargo técnico y una sesión en curso para probar el QR."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.modules.formacion.models import (
        CategoriaCurso,
        Convocatoria,
        Curso,
        EstadoSesion,
        Modalidad,
        RequisitoFormacion,
        Sesion,
    )
    from app.modules.organizacion.models import Cargo, Empresa
    from app.modules.personal.models import Colaborador

    if await session.scalar(select(Curso.id)):
        return
    empresa = await session.scalar(select(Empresa))
    tecnico = await session.scalar(select(Cargo).where(Cargo.nombre == "Técnico de campo"))
    curso = Curso(
        empresa_id=empresa.id,
        codigo="TSA-01",
        nombre="Trabajo seguro en alturas (reentrenamiento)",
        categoria=CategoriaCurso.CERTIFICACION_CRITICA,
        modalidad=Modalidad.PRESENCIAL,
        horas=Decimal(8),
        vigencia_meses=12,
        puntaje_minimo=80,
        evaluacion=[
            {
                "texto": "¿Desde qué altura se considera trabajo en alturas?",
                "opciones": ["1,0 m", "2,0 m", "3,0 m"],
                "correcta": 1,
            },
            {
                "texto": "¿Se debe inspeccionar el arnés antes de cada uso?",
                "opciones": ["Sí", "No"],
                "correcta": 0,
            },
        ],
    )
    session.add(curso)
    await session.flush()
    session.add(
        RequisitoFormacion(curso_id=curso.id, curso=curso, cargo_id=tecnico.id, plazo_dias_ingreso=30)
    )
    ahora = datetime.now(UTC)
    sesion = Sesion(
        curso_id=curso.id,
        curso=curso,
        inicio=ahora - timedelta(minutes=15),
        fin=ahora + timedelta(hours=3),
        lugar="Sala de capacitación, piso 2",
        facilitador="Centro de entrenamiento demo",
        estado=EstadoSesion.PROGRAMADA,
    )
    session.add(sesion)
    await session.flush()
    for c in await session.scalars(select(Colaborador)):
        session.add(Convocatoria(sesion_id=sesion.id, colaborador_id=c.id))
    await session.commit()


async def _demo_encuesta(session) -> None:
    """Encuesta de clima lanzada: 5 respuestas anónimas de muestra ya publicadas; Laura queda pendiente."""
    import random
    from datetime import timedelta

    from sqlalchemy import select

    from app.modules.encuestas.analitica import rango_antiguedad
    from app.modules.encuestas.models import (
        Aplicacion,
        Encuesta,
        EstadoAplicacion,
        ItemRespuestaAnonima,
        Participacion,
        RespuestaAnonima,
        TipoEncuesta,
    )
    from app.modules.encuestas.plantillas import PLANTILLAS
    from app.modules.organizacion.models import Empresa
    from app.modules.personal.models import Colaborador

    if await session.scalar(select(Encuesta.id)):
        return
    empresa = await session.scalar(select(Empresa))
    p = PLANTILLAS["clima"]
    encuesta = Encuesta(
        empresa_id=empresa.id,
        nombre="Clima organizacional 2026",
        tipo=TipoEncuesta.CLIMA,
        anonima=True,
        descripcion=p["descripcion"],
        preguntas=p["preguntas"],
    )
    session.add(encuesta)
    await session.flush()
    hoy = date.today()
    aplicacion = Aplicacion(
        encuesta_id=encuesta.id, encuesta=encuesta, desde=hoy - timedelta(days=3), hasta=hoy + timedelta(days=10),
        estado=EstadoAplicacion.ABIERTA, anonima=True, preguntas=p["preguntas"], umbral_minimo_reporte=5, poblacion={},
    )  # fmt: skip
    session.add(aplicacion)
    await session.flush()
    azar = random.Random(7)  # noqa: S311 (datos de demostración)
    comentarios = [
        "Más espacios de capacitación",
        "Mejorar la comunicación entre áreas",
        "Buen ambiente en el equipo",
        "Revisar la carga de trabajo en cierres",
        "Más reconocimiento",
    ]
    for c in await session.scalars(select(Colaborador)):
        es_laura = c.nombres == "Laura"
        session.add(
            Participacion(
                aplicacion_id=aplicacion.id,
                colaborador_id=c.id,
                completada=not es_laura,
                completada_fecha=None if es_laura else hoy,
            )
        )
        if es_laura:
            continue
        r = RespuestaAnonima(
            aplicacion_id=aplicacion.id,
            fecha=hoy,
            segmento={
                "area": "Operaciones",
                "sede": "Sede principal",
                "antiguedad": rango_antiguedad(c.fecha_ingreso_empresa, hoy),
            },
        )
        session.add(r)
        await session.flush()
        for q in p["preguntas"]:
            item = ItemRespuestaAnonima(respuesta_id=r.id, pregunta_id=q["id"])
            if q["tipo"] == "likert5":
                item.valor_num = azar.choice([2, 3, 4, 4, 5, 5])
            elif q["tipo"] == "enps":
                item.valor_num = azar.choice([5, 7, 8, 9, 10])
            else:
                item.texto = comentarios.pop()
            session.add(item)
    await session.commit()


async def _demo_ciclo_vida(session) -> None:
    """Un ingreso reciente en curso, un retiro abierto (Mateo) y tres retiros del año para la analítica."""
    from sqlalchemy import select

    from app.core.crypto import hash_busqueda
    from app.core.rbac import Alcance, AlcanceOtorgado, Principal
    from app.modules.ciclo_vida import service as ciclo_vida
    from app.modules.ciclo_vida.models import (
        AccesoSistema,
        ActivoAsignado,
        AreaResponsable,
        EstadoPazSalvo,
        EstadoProceso,
        EstadoTarea,
        Proceso,
        TipoActivo,
        TipoProceso,
    )
    from app.modules.contratos import service as contratos
    from app.modules.contratos.models import Contrato, EstadoContrato, Modalidad
    from app.modules.contratos.schemas import TerminacionIn
    from app.modules.encuestas.models import Aplicacion, Participacion, RespuestaIdentificada
    from app.modules.organizacion.models import Area, Cargo, Empresa, Sede
    from app.modules.personal.models import Colaborador, EstadoColaborador, TipoDocumento
    from app.modules.seguridad.models import Usuario
    from app.reglas_legales.contratos import CausalTerminacion, TipoContrato, TipoSalario
    from app.shared.types import ahora_utc

    if await session.scalar(select(Proceso.id)):
        return
    empresa = await session.scalar(select(Empresa))
    if empresa is None:
        return
    sede = await session.scalar(select(Sede).where(Sede.empresa_id == empresa.id))
    ops = await session.scalar(
        select(Area).where(Area.empresa_id == empresa.id, Area.nombre == "Operaciones")
    )
    tecnico = await session.scalar(
        select(Cargo).where(Cargo.empresa_id == empresa.id, Cargo.nombre.like("Técnico%"))
    )
    jefe = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Laura"))
    admin = await session.scalar(select(Usuario).order_by(Usuario.created_at))
    principal = Principal(
        usuario_id=admin.id, email=admin.email, nombre=admin.nombre, colaborador_id=None,
        roles=frozenset({"ADMIN_TH"}), permisos={"contratos:leer": frozenset({AlcanceOtorgado(Alcance.EMPRESA)})},
    )  # fmt: skip
    hoy = date.today()

    def hecha(obj) -> None:
        obj.estado, obj.completada_por, obj.completada_at = EstadoTarea.COMPLETADA, admin.id, ahora_utc()

    def firmado(paz) -> None:
        paz.estado, paz.aprobador_id, paz.firmado_at = EstadoPazSalvo.APROBADO, admin.id, ahora_utc()

    async def persona(nombres, apellidos, documento, ingreso, estado=EstadoColaborador.ACTIVO):
        c = Colaborador(
            empresa_id=empresa.id, tipo_documento=TipoDocumento.CC, numero_documento=documento,
            numero_documento_hash=hash_busqueda(documento), nombres=nombres, apellidos=apellidos, sexo="M",
            fecha_nacimiento=date(1994, 3, 15), estado=estado, fecha_ingreso_empresa=ingreso,
        )  # fmt: skip
        session.add(c)
        await session.flush()
        return c

    async def vincular(c, numero, inicio, prueba=0):
        contrato = Contrato(
            empresa_id=empresa.id, colaborador_id=c.id, numero=numero, tipo=TipoContrato.INDEFINIDO,
            cargo_id=tecnico.id, area_id=ops.id, sede_id=sede.id, jefe_inmediato_id=jefe.id, fecha_inicio=inicio,
            salario=Decimal("2800000"), tipo_salario=TipoSalario.ORDINARIO, horas_semanales=Decimal(42),
            modalidad=Modalidad.PRESENCIAL, periodo_prueba_dias=prueba, estado=EstadoContrato.VIGENTE,
        )  # fmt: skip
        session.add(contrato)
        await session.flush()
        return contrato

    # 1) Ingreso reciente: el onboarding y las encuestas de 30 y 90 días, como al crear un contrato.
    # (La demo no usa contratos.crear porque el SMLMV del año lo registra el usuario.)
    nuevo = await persona("Andrés Felipe", "Rojas Duarte", "1000000101", hoy - timedelta(days=6))
    await ciclo_vida.iniciar_onboarding(
        session, await vincular(nuevo, "CT-2026-00001", hoy - timedelta(days=6), 60)
    )
    onboarding = await session.scalar(select(Proceso).where(Proceso.colaborador_id == nuevo.id))
    for t in onboarding.tareas[:5]:
        hecha(t)
    session.add(
        ActivoAsignado(
            colaborador_id=nuevo.id, tipo=TipoActivo.HERRAMIENTA, descripcion="Kit de herramientas de campo",
            serial="KIT-0412", entregado_el=hoy - timedelta(days=6),
        )
    )  # fmt: skip
    await session.commit()

    async def retirar(colaborador, fecha, causal, motivo=None):
        contrato = await session.scalar(
            select(Contrato).where(
                Contrato.colaborador_id == colaborador.id, Contrato.estado == EstadoContrato.VIGENTE
            )
        )
        await contratos.terminar(session, principal, contrato.id, TerminacionIn(fecha=fecha, causal=causal))
        proceso = await session.scalar(
            select(Proceso).where(Proceso.contrato_id == contrato.id, Proceso.tipo == TipoProceso.OFFBOARDING)
        )
        if motivo:
            participacion = await session.scalar(
                select(Participacion)
                .join(Aplicacion, Aplicacion.id == Participacion.aplicacion_id)
                .where(Participacion.colaborador_id == colaborador.id, Aplicacion.desde == fecha)
            )
            participacion.completada, participacion.completada_fecha = True, fecha + timedelta(days=2)
            session.add(
                RespuestaIdentificada(
                    aplicacion_id=participacion.aplicacion_id, colaborador_id=colaborador.id,
                    fecha=fecha + timedelta(days=2), respuestas={"motivo": motivo, "r1": 3, "r2": 3},
                )
            )  # fmt: skip
        return proceso

    # 2) Tres retiros ya cerrados en el año, para la analítica de rotación.
    pasados = [
        ("Camilo", "Suárez Peña", "1000000102", 200, CausalTerminacion.RENUNCIA, "Mejor oferta salarial"),
        ("Diana", "Mejía Toro", "1000000103", 120, CausalTerminacion.SIN_JUSTA_CAUSA, None),
        ("Julián", "Castaño Ruiz", "1000000104", 45, CausalTerminacion.RENUNCIA, "Desarrollo profesional"),
    ]
    for nombres, apellidos, doc, dias, causal, motivo in pasados:
        c = await persona(nombres, apellidos, doc, date(2025, 6, 1))
        await vincular(c, f"CT-2025-1{doc[-3:]}", date(2025, 6, 1))
        await session.commit()
        proceso = await retirar(c, hoy - timedelta(days=dias), causal, motivo)
        for t in proceso.tareas:
            hecha(t)
        for z in proceso.paz_salvos:
            firmado(z)
        proceso.estado, proceso.cerrado_el = EstadoProceso.CERRADO, hoy - timedelta(days=dias - 10)
        await session.commit()

    # 3) Retiro en curso: Mateo renunció hace tres días; tiene activos y accesos por cerrar.
    mateo = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Mateo"))
    entrega = date(2025, 2, 3)
    session.add_all(
        [
            ActivoAsignado(colaborador_id=mateo.id, tipo=TipoActivo.TI, descripcion="Portátil Lenovo ThinkPad", serial="LNV-88213", entregado_el=entrega),
            ActivoAsignado(colaborador_id=mateo.id, tipo=TipoActivo.TARJETA, descripcion="Carné de acceso", entregado_el=entrega),
            AccesoSistema(colaborador_id=mateo.id, sistema="Correo corporativo", usuario="mateo.herrera", otorgado_el=entrega),
            AccesoSistema(colaborador_id=mateo.id, sistema="ERP de operaciones", usuario="mherrera", otorgado_el=entrega),
        ]
    )  # fmt: skip
    await session.commit()
    proceso = await retirar(mateo, hoy - timedelta(days=3), CausalTerminacion.RENUNCIA)
    for t in proceso.tareas[:3]:
        hecha(t)
    for z in proceso.paz_salvos:
        if z.area == AreaResponsable.JEFE:
            firmado(z)
    await session.commit()
    print("Ciclo de vida: 1 ingreso en curso, 1 retiro abierto y 3 retiros del año para la analítica.")


async def _demo_sst(session) -> None:
    """Exámenes (con una restricción), dotación y EPP por cargo, entregas y una batería psicosocial."""
    from sqlalchemy import select

    from app.modules.contratos.models import Contrato
    from app.modules.organizacion.models import Area, Cargo, Empresa
    from app.modules.parametros.models import Smlmv
    from app.modules.personal.models import Colaborador, EstadoColaborador
    from app.modules.sst.models import (
        ActividadIntervencion,
        ConceptoAptitud,
        Elemento,
        ElementoCargo,
        EntregaElemento,
        EstadoActividad,
        EstadoOrden,
        MomentoExamen,
        MotivoEntrega,
        OrdenExamen,
        OrigenRestriccion,
        PsicosocialAplicacion,
        PsicosocialResultado,
        RestriccionMedica,
        ResultadoExamen,
        TipoElemento,
    )
    from app.reglas_legales.sst import NivelRiesgo

    if await session.scalar(select(Elemento.id)):
        return
    empresa = await session.scalar(select(Empresa))
    if empresa is None:
        return
    hoy = date.today()
    # La dotación se calcula con el SMLMV del año: en la demo se registra uno ficticio si falta.
    if await session.scalar(select(Smlmv.id).where(Smlmv.anio == hoy.year)) is None:
        session.add(
            Smlmv(
                anio=hoy.year,
                valor=Decimal("1500000"),
                auxilio_transporte=Decimal("200000"),
                decreto="Valor de demostración, no oficial",
            )
        )
    tecnico = await session.scalar(
        select(Cargo).where(Cargo.empresa_id == empresa.id, Cargo.nombre.like("Técnico%"))
    )
    ops = await session.scalar(
        select(Area).where(Area.empresa_id == empresa.id, Area.nombre == "Operaciones")
    )
    activos = list(
        await session.scalars(
            select(Colaborador)
            .join(Contrato, Contrato.colaborador_id == Colaborador.id)
            .where(
                Colaborador.empresa_id == empresa.id,
                Colaborador.estado == EstadoColaborador.ACTIVO,
                Contrato.cargo_id == tecnico.id,
                Colaborador.fecha_ingreso_empresa < hoy - timedelta(days=365),
            )
            .order_by(Colaborador.nombres)
        )
    )

    # Dotación y EPP del cargo técnico.
    elementos = {
        nombre: Elemento(
            empresa_id=empresa.id,
            tipo=tipo,
            nombre=nombre,
            requiere_talla=talla,
            vida_util_dias=vida,
            norma_tecnica=norma,
        )  # fmt: skip
        for nombre, tipo, talla, vida, norma in [
            ("Camisa de dotación", TipoElemento.DOTACION, True, None, None),
            ("Pantalón de dotación", TipoElemento.DOTACION, True, None, None),
            ("Botas de seguridad", TipoElemento.DOTACION, True, None, "NTC 2396"),
            ("Casco dieléctrico", TipoElemento.EPP, False, 1095, "ANSI Z89.1"),
            ("Guantes de nitrilo", TipoElemento.EPP, False, 30, None),
        ]
    }
    session.add_all(elementos.values())
    await session.flush()
    for nombre, cantidad in [
        ("Camisa de dotación", 2),
        ("Pantalón de dotación", 2),
        ("Botas de seguridad", 1),
        ("Casco dieléctrico", 1),
        ("Guantes de nitrilo", 2),
    ]:
        session.add(ElementoCargo(cargo_id=tecnico.id, elemento_id=elementos[nombre].id, cantidad=cantidad))
    entrega_agosto = date(hoy.year, 8, 31) if hoy >= date(hoy.year, 8, 31) else None
    for c in activos[:3]:
        if entrega_agosto:
            for nombre, cantidad, talla in [
                ("Camisa de dotación", 2, "M"),
                ("Pantalón de dotación", 2, "32"),
                ("Botas de seguridad", 1, "40"),
            ]:
                session.add(
                    EntregaElemento(
                        colaborador_id=c.id, elemento_id=elementos[nombre].id, cantidad=cantidad, talla=talla,
                        fecha=entrega_agosto - timedelta(days=5), motivo=MotivoEntrega.DOTACION_LEY,
                        dotacion_anio=hoy.year, dotacion_numero=2,
                    )
                )  # fmt: skip
        session.add(
            EntregaElemento(
                colaborador_id=c.id, elemento_id=elementos["Guantes de nitrilo"].id, cantidad=2,
                fecha=hoy - timedelta(days=40), motivo=MotivoEntrega.REPOSICION,
                proxima_reposicion=hoy - timedelta(days=10),
            )
        )  # fmt: skip

    # Exámenes periódicos: uno apto, uno con restricción y uno próximo a vencer; una orden pendiente.
    def orden(c, momento, dias_orden, estado=EstadoOrden.REALIZADA, examenes=None):
        o = OrdenExamen(
            empresa_id=empresa.id, colaborador_id=c.id, momento=momento,
            examenes=examenes or ["Examen médico ocupacional", "Audiometría", "Visiometría"],
            ips="IPS Salud Ocupacional Andina", fecha_orden=hoy - timedelta(days=dias_orden), estado=estado,
        )  # fmt: skip
        session.add(o)
        return o

    if len(activos) >= 4:
        a, b, c, d = activos[:4]
        o1, o2, o3 = (orden(a, MomentoExamen.PERIODICO, 60), orden(b, MomentoExamen.PERIODICO, 50),
                      orden(c, MomentoExamen.PERIODICO, 340))  # fmt: skip
        await session.flush()
        session.add(
            ResultadoExamen(
                orden_id=o1.id,
                fecha_realizacion=hoy - timedelta(days=58),
                concepto=ConceptoAptitud.APTO,
                proximo_examen=hoy + timedelta(days=307),
            )
        )
        r2 = ResultadoExamen(
            orden_id=o2.id, fecha_realizacion=hoy - timedelta(days=48), concepto=ConceptoAptitud.APTO_CON_RESTRICCIONES,
            recomendaciones="Pausas activas cada dos horas; uso permanente de protección auditiva.",
            proximo_examen=hoy + timedelta(days=135),
        )  # fmt: skip
        session.add(r2)
        session.add(
            ResultadoExamen(
                orden_id=o3.id,
                fecha_realizacion=hoy - timedelta(days=338),
                concepto=ConceptoAptitud.APTO,
                proximo_examen=hoy + timedelta(days=18),
            )
        )
        await session.flush()
        session.add(
            RestriccionMedica(
                colaborador_id=b.id, origen=OrigenRestriccion.EXAMEN, resultado_id=r2.id,
                descripcion="No levantar cargas de más de 15 kg ni trabajar en alturas.",
                desde=hoy - timedelta(days=48), hasta=hoy + timedelta(days=135),
            )
        )  # fmt: skip
        orden(d, MomentoExamen.PERIODICO, 3, EstadoOrden.ORDENADA).fecha_programada = hoy + timedelta(days=4)

    # Examen de egreso de Mateo, si su retiro ya existe y no tiene orden.
    mateo = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Mateo"))
    if mateo and mateo.fecha_retiro_empresa:
        tiene = await session.scalar(
            select(OrdenExamen.id).where(
                OrdenExamen.colaborador_id == mateo.id, OrdenExamen.momento == MomentoExamen.EGRESO
            )
        )
        if tiene is None:
            o = orden(mateo, MomentoExamen.EGRESO, (hoy - mateo.fecha_retiro_empresa).days, EstadoOrden.ORDENADA,
                      ["Examen médico ocupacional de egreso"])  # fmt: skip
            o.fecha_limite = mateo.fecha_retiro_empresa + timedelta(days=7)

    # Batería psicosocial del año, riesgo medio, con plan de intervención.
    aplicacion = PsicosocialAplicacion(
        empresa_id=empresa.id, anio=hoy.year, proveedor="Bienestar Psicológico Laboral S.A.S.",
        psicologo="Catalina Ríos Mesa", licencia_sst="LSST-2024-0815", fecha_aplicacion=date(hoy.year, 3, 15),
        poblacion_objetivo=9, evaluados=8, cobertura_pct=Decimal("88.89"), nivel_riesgo_general=NivelRiesgo.MEDIO,
        proxima_aplicacion=date(hoy.year + 2, 3, 15),
    )  # fmt: skip
    session.add(aplicacion)
    await session.flush()
    for dominio, area, nivel, n in [
        ("Demandas del trabajo", None, NivelRiesgo.ALTO, 8),
        ("Liderazgo y relaciones sociales en el trabajo", None, NivelRiesgo.BAJO, 8),
        ("Control sobre el trabajo", None, NivelRiesgo.MEDIO, 8),
        ("Demandas del trabajo", ops.id if ops else None, NivelRiesgo.ALTO, 6),
    ]:
        session.add(
            PsicosocialResultado(
                aplicacion_id=aplicacion.id, dominio=dominio, area_id=area, nivel_riesgo=nivel, n=n
            )
        )
    session.add_all(
        [
            ActividadIntervencion(
                aplicacion_id=aplicacion.id, descripcion="Taller de organización del trabajo y manejo del tiempo",
                dominio="Demandas del trabajo", responsable="HSEQ", fecha=date(hoy.year, 6, 12),
                estado=EstadoActividad.CUMPLIDA, evidencia="Acta 014 y lista de asistencia",
            ),
            ActividadIntervencion(
                aplicacion_id=aplicacion.id, descripcion="Revisión de cargas y turnos del área de Operaciones",
                dominio="Demandas del trabajo", responsable="Jefe de Operaciones", fecha=hoy + timedelta(days=20),
            ),
        ]
    )  # fmt: skip
    await session.commit()
    print("SST: exámenes con una restricción, dotación y EPP del cargo técnico y una batería psicosocial.")


async def _demo_desempeno(session) -> None:
    """Competencias por cargo y un ciclo 180° abierto: dos evaluaciones consolidadas (una con brecha)
    y el resto pendiente para que Laura, jefe del equipo técnico, las califique."""
    from sqlalchemy import select

    from app.core.rbac import Alcance, AlcanceOtorgado, Principal
    from app.modules.desempeno import schemas as ds
    from app.modules.desempeno import service as desempeno
    from app.modules.desempeno.models import Competencia, Evaluacion, Metodologia, Relacion, TipoCiclo
    from app.modules.organizacion.models import Cargo, Empresa
    from app.modules.personal.models import Colaborador
    from app.modules.seguridad.models import Usuario

    if await session.scalar(select(Competencia.id)):
        return
    empresa = await session.scalar(select(Empresa))
    if empresa is None:
        return
    hoy = date.today()
    cargos = {c.nombre: c for c in await session.scalars(select(Cargo).where(Cargo.empresa_id == empresa.id))}
    tecnico = next(c for n, c in cargos.items() if n.startswith("Técnico"))
    analista = next((c for n, c in cargos.items() if n.startswith("Analista")), None)
    competencias = {}
    for nombre, descripcion in [
        ("Orientación a resultados", "Cumple metas con calidad y en el tiempo acordado."),
        ("Trabajo en equipo", "Colabora, comparte información y apoya a sus compañeros."),
        ("Seguridad en la operación", "Aplica los procedimientos seguros y reporta condiciones inseguras."),
        ("Comunicación", "Se expresa con claridad y escucha activamente."),
    ]:
        competencias[nombre] = await desempeno.crear_competencia(
            session, ds.CompetenciaIn(empresa_id=empresa.id, nombre=nombre, descripcion=descripcion)
        )
    for nombre, nivel in [
        ("Orientación a resultados", 4),
        ("Trabajo en equipo", 4),
        ("Seguridad en la operación", 5),
    ]:
        await desempeno.asignar_competencia(
            session,
            ds.CompetenciaCargoIn(
                cargo_id=tecnico.id, competencia_id=competencias[nombre].id, nivel_esperado=nivel
            ),
        )
    if analista:
        for nombre in ("Orientación a resultados", "Comunicación"):
            await desempeno.asignar_competencia(
                session,
                ds.CompetenciaCargoIn(
                    cargo_id=analista.id, competencia_id=competencias[nombre].id, nivel_esperado=4
                ),
            )

    ciclo = await desempeno.crear_ciclo(
        session,
        ds.CicloIn(
            empresa_id=empresa.id, nombre=f"Evaluación de desempeño {hoy.year}", tipo=TipoCiclo.ANUAL,
            metodologia=Metodologia.G180, desde=date(hoy.year, 1, 1), hasta=date(hoy.year, 12, 31),
        ),
    )  # fmt: skip
    await desempeno.lanzar(session, ciclo.id, ds.LanzarIn())

    admin = await session.scalar(select(Usuario).order_by(Usuario.created_at))
    gestion = Principal(
        usuario_id=admin.id, email=admin.email, nombre=admin.nombre, colaborador_id=None, roles=frozenset({"ADMIN_TH"}),
        permisos={"desempeno:gestionar": frozenset({AlcanceOtorgado(Alcance.EMPRESA)})},
    )  # fmt: skip
    evaluaciones = list(await session.scalars(select(Evaluacion).where(Evaluacion.ciclo_id == ciclo.id)))
    nombres_col = {
        c.id: c.nombres
        for c in await session.scalars(select(Colaborador).where(Colaborador.empresa_id == empresa.id))
    }
    ejemplos = {
        "Valentina": ([5, 4, 5], [4, 4, 5], ("100", "90")),
        "Camila": ([3, 4, 3], [4, 4, 4], ("80", "60")),
    }
    for e in evaluaciones:
        datos = ejemplos.get(nombres_col.get(e.evaluado_id))
        if datos is None:
            continue
        nota_jefe, nota_auto, cumplimientos = datos
        comps = [c for c, _ in await desempeno._competencias_cargo(session, e.cargo_id)]
        for fila in e.evaluadores:
            notas = nota_jefe if fila.relacion == Relacion.JEFE else nota_auto
            evaluador = Principal(
                usuario_id=admin.id, email=admin.email, nombre=admin.nombre, colaborador_id=fila.evaluador_id,
                roles=frozenset({"COLABORADOR"}),
            )  # fmt: skip
            await desempeno.calificar(
                session,
                evaluador,
                fila.id,
                ds.CalificarIn(
                    calificaciones=[
                        ds.NotaIn(competencia_id=c.id, puntaje=n) for c, n in zip(comps, notas, strict=True)
                    ]
                ),
            )
        detalle = await desempeno.definir_objetivos(
            session,
            gestion,
            e.id,
            ds.ObjetivosIn(
                objetivos=[
                    ds.ObjetivoIn(descripcion="Cerrar órdenes de trabajo a tiempo", indicador="% órdenes a tiempo", meta="95 %", peso=Decimal(60)),
                    ds.ObjetivoIn(descripcion="Cero incidentes con días perdidos", indicador="Incidentes", meta="0", peso=Decimal(40)),
                ]
            ),
        )  # fmt: skip
        for o, pct in zip(detalle.objetivos, cumplimientos, strict=True):
            await desempeno.resultado_objetivo(
                session,
                gestion,
                o.id,
                ds.ResultadoObjetivoIn(
                    resultado="Medido en el sistema de órdenes", cumplimiento_pct=Decimal(pct)
                ),
            )
        await desempeno.consolidar(
            session,
            gestion,
            e.id,
            ds.ConsolidarIn(retroalimentacion="Conversación de cierre realizada con el jefe inmediato."),
        )
    print(
        "Desempeño: competencias por cargo y un ciclo 180° abierto (2 consolidadas, el resto pendiente para Laura)."
    )


async def _demo_bienestar_comites(session) -> None:
    """Plan de bienestar del año con actividades y beneficios; vigía de SST con una reunión y Comité de
    Convivencia con la elección de los trabajadores abierta (Laura puede votar)."""
    from sqlalchemy import select

    from app.core.rbac import Alcance, AlcanceOtorgado, Principal
    from app.modules.bienestar import schemas as bs
    from app.modules.bienestar import service as bienestar
    from app.modules.bienestar.models import EstadoActividad, PlanBienestar, TipoActividad, TipoBeneficio
    from app.modules.comites import schemas as cs
    from app.modules.comites import service as comites
    from app.modules.comites.models import Calidad, Representacion, TipoComite
    from app.modules.organizacion.models import Empresa
    from app.modules.personal.models import Colaborador, EstadoColaborador
    from app.modules.seguridad.models import Usuario

    if await session.scalar(select(PlanBienestar.id)):
        return
    empresa = await session.scalar(select(Empresa))
    if empresa is None:
        return
    hoy = date.today()
    activos = {
        c.nombres: c
        for c in await session.scalars(
            select(Colaborador).where(
                Colaborador.empresa_id == empresa.id, Colaborador.estado == EstadoColaborador.ACTIVO
            )
        )
    }
    ids = [c.id for c in activos.values()]

    # ---- bienestar ----
    plan = await bienestar.crear_plan(
        session,
        bs.PlanIn(
            empresa_id=empresa.id,
            anio=hoy.year,
            presupuesto_total=Decimal("25000000"),
            objetivo="Integración y salud",
        ),
    )
    actividades = [
        (
            "Jornada de salud visual",
            TipoActividad.SALUD,
            date(hoy.year, 5, 20),
            "1200000",
            False,
            "Caja de compensación",
        ),
        (
            "Día de la familia",
            TipoActividad.INTEGRACION_FAMILIAR,
            date(hoy.year, 9, 12),
            "6000000",
            True,
            "Caja de compensación",
        ),
        ("Torneo de bolos", TipoActividad.DEPORTIVA, hoy + timedelta(days=20), "2500000", False, None),
    ]
    for nombre, tipo, dia, presupuesto, familia, aliado in actividades:
        if dia.year != hoy.year:
            dia = date(hoy.year, 12, 15)
        a = await bienestar.crear_actividad(
            session,
            bs.ActividadIn(
                plan_id=plan.id, nombre=nombre, tipo=tipo, fecha_programada=dia, presupuesto=Decimal(presupuesto),
                incluye_familia=familia, aliado=aliado,
            ),
        )  # fmt: skip
        if dia < hoy:
            await bienestar.registrar_asistencia(
                session, a.id, bs.AsistenciaIn(colaborador_ids=ids, acompanantes=2 if familia else 0)
            )
            costo = Decimal(presupuesto) * Decimal("0.9")
            await bienestar.actualizar_actividad(
                session, a.id, bs.ActividadActualizar(estado=EstadoActividad.REALIZADA, costo_real=costo), hoy
            )
    beneficios = {}
    for nombre, tipo, salario, valor in [
        ("Día de cumpleaños", TipoBeneficio.DIA_LIBRE, False, None),
        ("Bono de reconocimiento", TipoBeneficio.RECONOCIMIENTO, False, Decimal("300000")),
        ("Auxilio de conectividad", TipoBeneficio.AUXILIO_CONECTIVIDAD, False, Decimal("100000")),
    ]:
        beneficios[nombre] = await bienestar.crear_beneficio(
            session,
            bs.BeneficioIn(
                empresa_id=empresa.id, nombre=nombre, tipo=tipo, constituye_salario=salario, valor=valor
            ),
        )
    for persona, beneficio, motivo in [
        ("Valentina", "Bono de reconocimiento", "Cero incidentes en el semestre"),
        ("Camila", "Día de cumpleaños", "Cumpleaños"),
    ]:
        if persona in activos:
            await bienestar.otorgar(
                session,
                bs.OtorgarIn(
                    beneficio_id=beneficios[beneficio].id, colaborador_id=activos[persona].id, fecha=hoy - timedelta(days=5),
                    motivo=motivo, genera_novedad_prenomina=beneficio == "Bono de reconocimiento",
                ),
            )  # fmt: skip

    # ---- comités ----
    desde = date(hoy.year, 2, 1)
    vigia = await comites.crear(
        session, cs.ComiteIn(empresa_id=empresa.id, tipo=TipoComite.VIGIA_SST, periodo_desde=desde), hoy
    )
    if "Andrés" in activos:
        vigia = await comites.agregar_miembro(
            session,
            vigia.id,
            cs.MiembroIn(
                colaborador_id=activos["Andrés"].id,
                representacion=Representacion.EMPLEADOR,
                calidad=Calidad.PRINCIPAL,
                desde=desde,
            ),
            hoy,
        )
        admin = await session.scalar(select(Usuario).order_by(Usuario.created_at))
        gestion = Principal(
            usuario_id=admin.id, email=admin.email, nombre=admin.nombre, colaborador_id=None, roles=frozenset({"ADMIN_TH"}),
            permisos={"comites:gestionar": frozenset({AlcanceOtorgado(Alcance.EMPRESA)})},
        )  # fmt: skip
        await comites.registrar_reunion(
            session,
            gestion,
            vigia.id,
            cs.ReunionIn(
                fecha=hoy - timedelta(days=40),
                asistentes=[vigia.miembros[0].id],
                acta="Inspección de áreas de trabajo y revisión de los incidentes del mes.",
                compromisos=[
                    cs.CompromisoIn(
                        descripcion="Señalizar la ruta de evacuación de la bodega",
                        responsable_id=activos["Andrés"].id,
                        fecha_compromiso=hoy - timedelta(days=10),
                    )
                ],
            ),
            hoy,
        )
    convivencia = await comites.crear(
        session, cs.ComiteIn(empresa_id=empresa.id, tipo=TipoComite.CONVIVENCIA, periodo_desde=desde), hoy
    )
    for nombre, calidad in (("Laura", Calidad.PRINCIPAL), ("Julián", Calidad.SUPLENTE)):
        if nombre in activos:
            await comites.agregar_miembro(
                session,
                convivencia.id,
                cs.MiembroIn(
                    colaborador_id=activos[nombre].id,
                    representacion=Representacion.EMPLEADOR,
                    calidad=calidad,
                    desde=desde,
                ),
                hoy,
            )
    eleccion = await comites.crear_eleccion(
        session,
        convivencia.id,
        cs.EleccionIn(
            fecha_convocatoria=hoy - timedelta(days=7),
            votacion_desde=hoy - timedelta(days=1),
            votacion_hasta=hoy + timedelta(days=5),
        ),
    )
    for nombre in ("Valentina", "Camila"):
        if nombre in activos:
            await comites.inscribir(session, eleccion.id, cs.CandidatoIn(colaborador_id=activos[nombre].id))
    await comites.abrir_votacion(session, eleccion.id)
    print(
        "Bienestar y comités: plan con actividades y beneficios, vigía de SST y elección del Comité de Convivencia abierta."
    )


async def _demo_expediente(session) -> None:
    """Contactos y familia de Laura (con una advertencia de beneficiario) y hoja de vida de un técnico."""
    from sqlalchemy import select

    from app.modules.personal.expediente_models import (
        Antecedente,
        ContactoEmergencia,
        ExperienciaLaboral,
        Familiar,
        FormacionAcademica,
        NivelAcademico,
        Parentesco,
        ResultadoAntecedente,
        TipoAntecedente,
    )
    from app.modules.personal.models import Colaborador

    if await session.scalar(select(ContactoEmergencia.id)):
        return
    laura = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Laura"))
    tecnico = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Valentina"))
    if laura is None or tecnico is None:
        return
    hoy = date.today()
    session.add_all(
        [
            ContactoEmergencia(colaborador_id=laura.id, nombre="Jorge Gómez", parentesco=Parentesco.CONYUGE, telefono="3104567890", principal=True),
            ContactoEmergencia(colaborador_id=laura.id, nombre="Marta Ruiz", parentesco=Parentesco.MADRE, telefono="6015551234"),
            Familiar(colaborador_id=laura.id, nombres="Jorge Gómez", parentesco=Parentesco.CONYUGE, fecha_nacimiento=date(1986, 4, 2), beneficiario_eps=True),
            Familiar(colaborador_id=laura.id, nombres="Sofía Gómez Ruiz", parentesco=Parentesco.HIJO, fecha_nacimiento=date(2014, 9, 10), beneficiario_eps=True, beneficiario_ccf=True),
            # Hija mayor de 18 aún marcada en la caja: el expediente lo advierte.
            Familiar(colaborador_id=laura.id, nombres="Daniela Gómez Ruiz", parentesco=Parentesco.HIJO, fecha_nacimiento=date(hoy.year - 19, 3, 1), beneficiario_eps=True, beneficiario_ccf=True),
            FormacionAcademica(colaborador_id=tecnico.id, nivel=NivelAcademico.TECNOLOGO, titulo="Tecnología en electricidad industrial", institucion="SENA", fecha_grado=date(2019, 12, 6)),
            FormacionAcademica(colaborador_id=tecnico.id, nivel=NivelAcademico.CURSO, titulo="Trabajo seguro en alturas — avanzado", institucion="Centro de entrenamiento", en_curso=True),
            ExperienciaLaboral(colaborador_id=tecnico.id, empresa="Montajes del Valle S.A.S.", cargo="Auxiliar eléctrico", desde=date(2020, 2, 1), hasta=date(2024, 12, 20), funciones="Mantenimiento de tableros y redes de baja tensión."),
            Antecedente(colaborador_id=tecnico.id, tipo=TipoAntecedente.PROCURADURIA, fecha_consulta=date(2025, 1, 20), resultado=ResultadoAntecedente.SIN_ANOTACIONES, observacion="Certificado en línea sin anotaciones."),
            Antecedente(colaborador_id=tecnico.id, tipo=TipoAntecedente.REFERENCIA_LABORAL, fecha_consulta=date(2025, 1, 22), resultado=ResultadoAntecedente.FAVORABLE, observacion="Jefe anterior confirma cargo, fechas y buen desempeño."),
        ]
    )  # fmt: skip
    await session.commit()
    print("Expediente: contactos y familia de Laura, hoja de vida y antecedentes de Valentina.")


async def _demo_ausencias(session) -> None:
    """Vacaciones aprobadas y un permiso por aprobar del equipo técnico, para el calendario y la bandeja."""
    from sqlalchemy import select

    from app.core.rbac import Alcance, AlcanceOtorgado, Principal
    from app.modules.personal.models import Colaborador
    from app.modules.seguridad.models import Usuario
    from app.modules.tiempos import schemas as ts
    from app.modules.tiempos import service as tiempos
    from app.modules.tiempos.models import SolicitudNovedad, TipoNovedad

    if await session.scalar(select(SolicitudNovedad.id)):
        return
    personas = {c.nombres: c for c in await session.scalars(select(Colaborador))}
    tipos = {t.codigo: t for t in await session.scalars(select(TipoNovedad))}
    if not {"Valentina", "Camila"} <= set(personas) or "VAC" not in tipos:
        return
    admin = await session.scalar(select(Usuario).order_by(Usuario.created_at))
    todo = frozenset({AlcanceOtorgado(Alcance.EMPRESA)})
    gestion = Principal(
        usuario_id=admin.id, email=admin.email, nombre=admin.nombre, colaborador_id=None, roles=frozenset({"ADMIN_TH"}),
        permisos={p: todo for p in ("novedades:solicitar", "novedades:aprobar", "novedades:leer", "colaboradores:leer")},
    )  # fmt: skip
    hoy = date.today()
    lunes = hoy - timedelta(days=hoy.weekday())
    vacaciones = await tiempos.solicitar(
        session,
        gestion,
        ts.SolicitudIn(colaborador_id=personas["Valentina"].id, tipo_novedad_id=tipos["VAC"].id, fecha_inicio=lunes,
                       fecha_fin=lunes + timedelta(days=11), motivo="Vacaciones de fin de año"),
    )  # fmt: skip
    await tiempos.decidir(
        session, gestion, vacaciones.id, ts.DecisionIn(aprobar=True, comentario="Aprobadas")
    )
    if "LCM" in tipos:
        dia = hoy + timedelta(days=3 if hoy.weekday() < 2 else 7 - hoy.weekday() + 1)
        await tiempos.solicitar(
            session,
            gestion,
            ts.SolicitudIn(colaborador_id=personas["Camila"].id, tipo_novedad_id=tipos["LCM"].id, fecha_inicio=dia,
                           fecha_fin=dia, horas=Decimal(3), motivo="Cita con especialista"),
        )  # fmt: skip
    print("Ausencias: vacaciones aprobadas de Valentina y un permiso de Camila por aprobar.")


async def _demo_cultura(session) -> None:
    """Valores, reconocimientos, comunicados, un 1:1 y retroalimentación para ver la etapa 2C."""
    from sqlalchemy import select

    from app.modules.cultura.models import Comunicado, Reconocimiento, ValorEmpresa
    from app.modules.desempeno.models import AcuerdoUnoAUno, Feedback, ReunionUnoAUno, SolicitudFeedback
    from app.modules.personal.models import Colaborador
    from app.modules.seguridad.models import Usuario

    if await session.scalar(select(ValorEmpresa.id)):
        return
    personas = {c.nombres: c for c in await session.scalars(select(Colaborador))}
    if not {"Laura", "Camila", "Andrés", "Julián"} <= set(personas):
        return
    laura, camila, andres, julian = (personas[n] for n in ("Laura", "Camila", "Andrés", "Julián"))
    empresa = laura.empresa_id
    hoy = date.today()
    valores = {
        nombre: ValorEmpresa(empresa_id=empresa, nombre=nombre, descripcion=descripcion, orden=i)
        for i, (nombre, descripcion) in enumerate(
            (
                ("Seguridad primero", "Nos cuidamos y cuidamos a los demás"),
                ("Servicio", "Resolvemos con amabilidad y a tiempo"),
                ("Trabajo en equipo", "Logramos más cuando nos apoyamos"),
                ("Integridad", "Hacemos lo correcto aunque nadie mire"),
            )
        )
    }
    session.add_all(valores.values())
    await session.flush()
    session.add_all(
        [
            Reconocimiento(empresa_id=empresa, de_id=camila.id, para_id=andres.id, valor_id=valores["Seguridad primero"].id,
                           mensaje="Detuvo la tarea en altura al ver el arnés dañado y nos explicó a todos cómo revisarlo.", fecha=hoy - timedelta(days=2)),
            Reconocimiento(empresa_id=empresa, de_id=laura.id, para_id=julian.id, valor_id=valores["Servicio"].id,
                           mensaje="Atendió la emergencia del cliente un sábado y dejó todo documentado.", fecha=hoy - timedelta(days=1)),
            Reconocimiento(empresa_id=empresa, de_id=andres.id, para_id=laura.id, valor_id=valores["Trabajo en equipo"].id,
                           mensaje="Organizó los turnos de diciembre escuchando a todo el equipo.", fecha=hoy),
        ]
    )  # fmt: skip
    admin = await session.scalar(select(Usuario).order_by(Usuario.created_at))
    session.add_all(
        [
            Comunicado(empresa_id=empresa, titulo="Actualización del reglamento interno de trabajo",
                       cuerpo="Se actualizó el reglamento interno de trabajo con los cambios de la Ley 2466 de 2025. "
                              "Léalo en la intranet y confirme su lectura antes del 15 de diciembre.",
                       categoria="politica", requiere_confirmacion=True, publicado_el=hoy, fijado=True, autor_usuario_id=admin.id),
            Comunicado(empresa_id=empresa, titulo="Novena navideña y fiesta de fin de año",
                       cuerpo="Los esperamos el 19 de diciembre a las 4:00 p. m. en la sede principal. ¡Pueden venir con su familia!",
                       categoria="bienestar", publicado_el=hoy - timedelta(days=3), autor_usuario_id=admin.id),
        ]
    )  # fmt: skip
    reunion = ReunionUnoAUno(jefe_id=laura.id, colaborador_id=camila.id, fecha=hoy - timedelta(days=7),
                             temas="Avance del curso de alturas y plan de vacaciones",
                             notas_compartidas="Camila terminará el curso este mes. Revisamos su plan de carrera.")  # fmt: skip
    reunion.acuerdos = [
        AcuerdoUnoAUno(descripcion="Inscribirse al curso avanzado de trabajo en alturas", responsable_id=camila.id, fecha_limite=hoy + timedelta(days=10)),
        AcuerdoUnoAUno(descripcion="Gestionar el presupuesto del curso con Talento Humano", responsable_id=laura.id, fecha_limite=hoy - timedelta(days=1)),
    ]  # fmt: skip
    session.add(reunion)
    solicitud = SolicitudFeedback(solicitante_id=julian.id, evaluador_id=laura.id, fecha=hoy,
                                  pregunta="¿Cómo te pareció mi informe del mantenimiento preventivo?")  # fmt: skip
    session.add_all(
        [
            solicitud,
            Feedback(de_id=andres.id, para_id=laura.id, tipo="reconocer", fecha=hoy - timedelta(days=4), compartir_con_jefe=True,
                     mensaje="Tus reuniones de inicio de semana nos ayudan a planear mejor; gracias por escucharnos."),
        ]
    )  # fmt: skip
    await session.commit()
    print("Cultura: valores, reconocimientos, 2 comunicados, un 1:1 de Laura con Camila y retroalimentación.")


async def _demo_asistencia(session) -> None:
    """Un punto de marcación y las marcas de la última semana del equipo técnico."""
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    from sqlalchemy import select

    from app.modules.personal.models import Colaborador
    from app.modules.tiempos.models import Marcacion, PuntoMarcacion

    if await session.scalar(select(PuntoMarcacion.id)):
        return
    personas = {c.nombres: c for c in await session.scalars(select(Colaborador))}
    if not {"Camila", "Andrés", "Julián"} <= set(personas):
        return
    punto = PuntoMarcacion(empresa_id=personas["Camila"].empresa_id, nombre="Portería sede principal",
                           latitud=Decimal("4.609700"), longitud=Decimal("-74.081700"), radio_m=150)  # fmt: skip
    session.add(punto)
    await session.flush()
    bogota, utc = ZoneInfo("America/Bogota"), ZoneInfo("UTC")

    def instante(dia: date, hora: time) -> datetime:
        return datetime.combine(dia, hora, tzinfo=bogota).astimezone(utc)

    hoy = date.today()
    dias = [hoy - timedelta(days=n) for n in range(1, 8) if (hoy - timedelta(days=n)).weekday() < 5]
    for i, dia in enumerate(sorted(dias)):
        salidas = {
            "Camila": time(17, 10) if i in (1, 3) else time(16, 24),
            "Andrés": time(16, 24),
            "Julián": time(18, 0) if i == 2 else time(16, 24),
        }
        for nombre, salida in salidas.items():
            c = personas[nombre].id
            marcas = [
                ("entrada", time(7, 0), "qr"),
                ("salida", time(12, 0), "gps"),
                ("entrada", time(13, 0), "gps"),
            ]
            if not (nombre == "Andrés" and dia == max(dias)):  # olvidó marcar la salida
                marcas.append(("salida", salida, "gps"))
            for tipo, hora, metodo in marcas:
                session.add(Marcacion(colaborador_id=c, tipo=tipo, instante=instante(dia, hora), metodo=metodo, punto_id=punto.id,
                                      distancia_m=35 if metodo == "gps" else None))  # fmt: skip
    await session.commit()
    print(
        "Asistencia: punto de marcación y marcas de la última semana (con horas de más y una salida olvidada)."
    )


async def _demo_seleccion(session) -> None:
    """Una vacante publicada con candidatos en distintas etapas del embudo."""
    import hashlib
    from datetime import datetime

    from sqlalchemy import select

    from app.core import almacenamiento
    from app.core.crypto import hash_busqueda
    from app.modules.organizacion.models import Area, Cargo, Sede
    from app.modules.personal.models import Colaborador, PoliticaDatosVersion
    from app.modules.seleccion.models import (
        Candidato,
        EstadoPostulacion,
        EstadoVacante,
        NotaPostulacion,
        Postulacion,
        Vacante,
    )

    if await session.scalar(select(Vacante.id)):
        return
    laura = await session.scalar(select(Colaborador).where(Colaborador.nombres == "Laura"))
    tecnico = await session.scalar(select(Cargo).where(Cargo.nombre == "Técnico de campo"))
    if laura is None or tecnico is None:
        return
    hoy = date.today()
    politica = await session.scalar(
        select(PoliticaDatosVersion).order_by(PoliticaDatosVersion.vigente_desde.desc())
    )
    if politica is None:
        texto = ("Política de tratamiento de datos personales de Demostración Andina S.A.S. (texto de demostración). "
                 "Los datos se usan para la relación laboral y los procesos de selección, con los derechos de la Ley 1581 de 2012.")  # fmt: skip
        politica = PoliticaDatosVersion(numero_version="1.0", texto=texto, hash=hashlib.sha256(texto.encode()).hexdigest(), vigente_desde=hoy - timedelta(days=30))  # fmt: skip
        session.add(politica)
    area = await session.scalar(select(Area).where(Area.nombre == "Operaciones"))
    sede = await session.scalar(select(Sede))
    vacante = Vacante(
        empresa_id=laura.empresa_id, codigo="TECMANT1", cargo_id=tecnico.id, area_id=area.id if area else None,
        sede_id=sede.id if sede else None, responsable_id=laura.id, titulo="Técnico de mantenimiento industrial",
        descripcion="Mantenimiento preventivo y correctivo de equipos de planta, registro de órdenes de trabajo y apoyo en paradas programadas.",
        requisitos="Técnico o tecnólogo en mantenimiento electromecánico.\nDos años de experiencia.\nCurso de trabajo en alturas vigente.",
        tipo_contrato="indefinido", modalidad="presencial", salario_min=Decimal("2300000"), salario_max=Decimal("2700000"),
        mostrar_salario=True, cupos=1, estado=EstadoVacante.PUBLICADA, publicada_el=hoy - timedelta(days=12), cierra_el=hoy + timedelta(days=18),
    )  # fmt: skip
    session.add(vacante)
    await session.flush()
    pdf = almacenamiento.guardar(b"%PDF-1.4\n% hoja de vida de demostracion\n%%EOF")
    personas = [
        ("1032400001", "Mateo", "Rincón Vargas", "Medellín", EstadoPostulacion.RECIBIDA, None, 1),
        ("1032400002", "Daniela", "Suárez Mejía", "Bogotá", EstadoPostulacion.RECIBIDA, None, 2),
        ("1032400003", "Sebastián", "Moreno Gil", "Bogotá", EstadoPostulacion.PRESELECCION, None, 6),
        ("1032400004", "Paula", "Herrera Ruiz", "Soacha", EstadoPostulacion.ENTREVISTA, 4, 9),
        ("1032400005", "Jorge", "Castaño León", "Bogotá", EstadoPostulacion.DESCARTADA, None, 10),
    ]
    for documento, nombres, apellidos, ciudad, estado, puntaje, hace in personas:
        c = Candidato(
            empresa_id=laura.empresa_id, tipo_documento="CC", numero_documento=documento, numero_documento_hash=hash_busqueda(documento),
            nombres=nombres, apellidos=apellidos, email=f"{nombres.lower()}.demo@correo.com", celular="3001234567", ciudad=ciudad,
            politica_id=politica.id, autorizado_at=datetime.now(UTC), acepta_futuras=hace % 2 == 0,
            conservar_hasta=hoy + timedelta(days=180),
        )  # fmt: skip
        session.add(c)
        await session.flush()
        postulacion = Postulacion(
            vacante_id=vacante.id, candidato_id=c.id, fecha=hoy - timedelta(days=hace), estado=estado, estado_desde=hoy - timedelta(days=max(hace - 2, 0)),
            hoja_vida_clave=pdf.clave, hoja_vida_sha256=pdf.sha256, hoja_vida_tamano=pdf.tamano, puntaje=puntaje,
            motivo_descarte="No tiene el curso de alturas vigente" if estado == EstadoPostulacion.DESCARTADA else None,
            presentacion="Me interesa crecer en mantenimiento predictivo." if nombres == "Paula" else None,
        )  # fmt: skip
        session.add(postulacion)
        if puntaje:
            await session.flush()
            session.add(NotaPostulacion(postulacion_id=postulacion.id, autor_usuario_id=laura.id, autor_nombre="Laura Gómez Ruiz", tipo="entrevista",
                                        texto="Buen manejo de PLC y experiencia en paradas de planta. Confirmar referencias.", calificacion=puntaje))  # fmt: skip
    await session.commit()
    print("Selección: vacante publicada (código TECMANT1) con 5 candidatos en el embudo.")


async def _demo_plantillas(session) -> None:
    """Plantillas de ejemplo de contrato y otrosí, con un representante legal ficticio."""
    from sqlalchemy import select

    from app.core import almacenamiento, plantilla_word
    from app.modules.documentos import plantilla_ejemplo
    from app.modules.documentos.models import ClasePlantilla, PlantillaDocumento
    from app.modules.organizacion.models import Empresa

    empresa = await session.scalar(select(Empresa))
    if empresa is None or await session.scalar(select(PlantillaDocumento.id)):
        return
    for clase, nombre in (
        (ClasePlantilla.CONTRATO, "Contrato de trabajo"),
        (ClasePlantilla.OTROSI, "Otrosí"),
    ):
        docx = plantilla_ejemplo.crear(clase)
        guardado = almacenamiento.guardar_validado(docx, plantilla_word.MIME_DOCX)
        session.add(PlantillaDocumento(
            empresa_id=empresa.id, nombre=nombre, clase=clase, numero_version=1, nombre_original=f"{clase.value}.docx",
            clave_almacenamiento=guardado.clave, sha256=guardado.sha256, campos=plantilla_word.campos(docx),
            valores_defecto={"otro_representante_legal": "Carlos Demo Andino", "otro_cedula_representante": "79000001"},
        ))  # fmt: skip
    await session.commit()
    print("Plantillas: contrato de trabajo y otrosí de ejemplo.")


async def main() -> None:
    _crear_env()
    from app.core.config import get_settings
    from app.core.db import Base, db
    from app.seed import (
        crear_admin_inicial,
        sembrar_documentos,
        sembrar_parametros,
        sembrar_seguridad,
        sembrar_tiempos,
    )

    settings = get_settings()
    if not settings.database_url.startswith("sqlite"):
        raise SystemExit("Este script es solo para SQLite local; con PostgreSQL use alembic + app.seed")
    db.configurar(settings.database_url)
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with db.sessionmaker() as session:
        await sembrar_seguridad(session)
        await sembrar_parametros(session)
        await sembrar_tiempos(session)
        await sembrar_documentos(session)
        await crear_admin_inicial(
            session,
            os.environ.get("ADMIN_EMAIL") or _leer_env("ADMIN_EMAIL"),
            _leer_env("ADMIN_PASSWORD"),
            "Administrador Demo",
        )
        await _demo(session)
        await _usuario_colaborador(session)
        await _demo_formacion(session)
        await _demo_encuesta(session)
        await _demo_ciclo_vida(session)
        await _demo_sst(session)
        await _demo_desempeno(session)
        await _demo_bienestar_comites(session)
        await _demo_expediente(session)
        await _demo_ausencias(session)
        await _demo_cultura(session)
        await _demo_asistencia(session)
        await _demo_seleccion(session)
        await _demo_plantillas(session)
    await db.cerrar()


def _leer_env(clave: str) -> str:
    for linea in ARCHIVO_ENV.read_text(encoding="utf-8").splitlines():
        if linea.startswith(f"{clave}="):
            return linea.split("=", 1)[1]
    raise SystemExit(f"Falta {clave} en {ARCHIVO_ENV}")


if __name__ == "__main__":
    asyncio.run(main())
