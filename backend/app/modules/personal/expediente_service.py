"""Secciones del expediente con las mismas reglas de acceso:

- Leer: dentro del alcance de `colaboradores:leer` (el propio colaborador ve su expediente). Los antecedentes
  solo con `colaboradores:gestionar`.
- Escribir: quien gestiona colaboradores en su alcance o, en las secciones de autoservicio, el propio titular
  (sus contactos, su familia, sus estudios y su experiencia). Los antecedentes los registra solo la empresa.
- Retirar: borrado lógico; el historial queda en la auditoría.
"""

import uuid
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoEncontrado, ReglaNegocio
from app.core.rbac import Principal
from app.modules.documentos.models import Archivo
from app.modules.personal import expediente_schemas as s
from app.modules.personal.expediente_models import (
    Antecedente,
    ContactoEmergencia,
    ExperienciaLaboral,
    Familiar,
    FormacionAcademica,
)
from app.modules.personal.service import obtener_visible
from app.modules.tiempos.comun import numero
from app.reglas_legales import familia as reglas
from app.reglas_legales.codigos import CodigoParametro as C
from app.shared.types import ahora_utc


@dataclass(frozen=True)
class Seccion:
    modelo: type
    entrada: type[BaseModel]
    salida: type[BaseModel]
    autoservicio: bool
    solo_gestion: bool = False


SECCIONES: dict[str, Seccion] = {
    "contactos": Seccion(ContactoEmergencia, s.ContactoIn, s.ContactoOut, autoservicio=True),
    "familiares": Seccion(Familiar, s.FamiliarIn, s.FamiliarOut, autoservicio=True),
    "formacion-academica": Seccion(
        FormacionAcademica, s.FormacionAcademicaIn, s.FormacionAcademicaOut, autoservicio=True
    ),
    "experiencia": Seccion(ExperienciaLaboral, s.ExperienciaIn, s.ExperienciaOut, autoservicio=True),
    "antecedentes": Seccion(
        Antecedente, s.AntecedenteIn, s.AntecedenteOut, autoservicio=False, solo_gestion=True
    ),
}


async def _puede_leer(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, sec: Seccion
) -> None:
    await obtener_visible(
        session,
        principal,
        colaborador_id,
        "colaboradores:gestionar" if sec.solo_gestion else "colaboradores:leer",
    )


async def _puede_escribir(
    session: AsyncSession, principal: Principal, colaborador_id: uuid.UUID, sec: Seccion
) -> None:
    if sec.autoservicio and principal.colaborador_id == colaborador_id:
        return
    await obtener_visible(session, principal, colaborador_id, "colaboradores:gestionar")


async def _validar_archivo(session: AsyncSession, colaborador_id: uuid.UUID, datos: BaseModel) -> None:
    archivo_id = getattr(datos, "archivo_id", None)
    if archivo_id is None:
        return
    archivo = await session.get(Archivo, archivo_id)
    if archivo is None or archivo.deleted_at is not None or archivo.colaborador_id != colaborador_id:
        raise ReglaNegocio("El soporte no existe o no pertenece a este colaborador")


async def _salidas(session: AsyncSession, sec: Seccion, filas: list, hoy: date) -> list[BaseModel]:
    if sec.modelo is not Familiar:
        salida = [sec.salida.model_validate(f) for f in filas]
        if sec.modelo is ExperienciaLaboral:
            for o, f in zip(salida, filas, strict=True):
                fin = f.hasta or hoy
                o.meses = (fin.year - f.desde.year) * 12 + fin.month - f.desde.month
        return salida
    params = reglas.ParamsBeneficiarios(
        edad_max_hijo_eps=int(await numero(session, C.BENEFICIARIO_EPS_EDAD_MAX_HIJO, hoy)),
        edad_max_hijo_ccf=int(await numero(session, C.BENEFICIARIO_CCF_EDAD_MAX_HIJO, hoy)),
    )
    nucleo = [
        reglas.Familiar(
            f.parentesco.value, f.fecha_nacimiento, f.beneficiario_eps, f.beneficiario_ccf, f.discapacidad
        )
        for f in filas
    ]
    salida = []
    for f, puro in zip(filas, nucleo, strict=True):
        o = s.FamiliarOut.model_validate(f)
        o.edad = reglas.edad(f.fecha_nacimiento, hoy) if f.fecha_nacimiento else None
        o.advertencias = reglas.advertencias(puro, nucleo, hoy, params)
        salida.append(o)
    return salida


async def _filas(session: AsyncSession, sec: Seccion, colaborador_id: uuid.UUID) -> list:
    m = sec.modelo
    return list(
        await session.scalars(
            select(m).where(m.colaborador_id == colaborador_id, m.deleted_at.is_(None)).order_by(m.created_at)
        )
    )


async def listar(
    session: AsyncSession, principal: Principal, seccion: str, colaborador_id: uuid.UUID, hoy: date
) -> list[BaseModel]:
    sec = SECCIONES[seccion]
    await _puede_leer(session, principal, colaborador_id, sec)
    return await _salidas(session, sec, await _filas(session, sec, colaborador_id), hoy)


async def _principal_unico(session: AsyncSession, registro: ContactoEmergencia) -> None:
    """Un solo contacto principal por colaborador."""
    if registro.principal:
        await session.execute(
            update(ContactoEmergencia)
            .where(
                ContactoEmergencia.colaborador_id == registro.colaborador_id,
                ContactoEmergencia.id != registro.id,
                ContactoEmergencia.principal.is_(True),
            )
            .values(principal=False)
        )


async def crear(
    session: AsyncSession,
    principal: Principal,
    seccion: str,
    colaborador_id: uuid.UUID,
    datos: BaseModel,
    hoy: date,
) -> list[BaseModel]:
    sec = SECCIONES[seccion]
    await _puede_escribir(session, principal, colaborador_id, sec)
    await _validar_archivo(session, colaborador_id, datos)
    registro = sec.modelo(colaborador_id=colaborador_id, **datos.model_dump())
    session.add(registro)
    await session.flush()
    if isinstance(registro, ContactoEmergencia):
        await _principal_unico(session, registro)
    await session.commit()
    return await _salidas(session, sec, await _filas(session, sec, colaborador_id), hoy)


async def _registro(session: AsyncSession, sec: Seccion, colaborador_id: uuid.UUID, registro_id: uuid.UUID):
    registro = await session.get(sec.modelo, registro_id)
    if registro is None or registro.deleted_at is not None or registro.colaborador_id != colaborador_id:
        raise NoEncontrado("Registro no encontrado")
    return registro


async def actualizar(
    session: AsyncSession,
    principal: Principal,
    seccion: str,
    colaborador_id: uuid.UUID,
    registro_id: uuid.UUID,
    datos: BaseModel,
    hoy: date,
) -> list[BaseModel]:
    sec = SECCIONES[seccion]
    await _puede_escribir(session, principal, colaborador_id, sec)
    registro = await _registro(session, sec, colaborador_id, registro_id)
    await _validar_archivo(session, colaborador_id, datos)
    for campo, valor in datos.model_dump().items():
        setattr(registro, campo, valor)
    if isinstance(registro, ContactoEmergencia):
        await _principal_unico(session, registro)
    await session.commit()
    return await _salidas(session, sec, await _filas(session, sec, colaborador_id), hoy)


async def retirar(
    session: AsyncSession,
    principal: Principal,
    seccion: str,
    colaborador_id: uuid.UUID,
    registro_id: uuid.UUID,
) -> None:
    sec = SECCIONES[seccion]
    await _puede_escribir(session, principal, colaborador_id, sec)
    registro = await _registro(session, sec, colaborador_id, registro_id)
    registro.deleted_at = ahora_utc()
    await session.commit()
