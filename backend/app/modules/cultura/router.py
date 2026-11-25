import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.db import SessionDep
from app.core.rbac import Alcance, Principal
from app.modules.cultura import schemas as s
from app.modules.cultura import service
from app.modules.seguridad.dependencias import requiere

router = APIRouter(prefix="/cultura", tags=["Cultura"])

Participar = Annotated[Principal, Depends(requiere("cultura:participar"))]
GestionarCultura = Annotated[Principal, Depends(requiere("cultura:gestionar", Alcance.EMPRESA))]
GestionarComunicados = Annotated[Principal, Depends(requiere("comunicados:gestionar", Alcance.EMPRESA))]


def _vacio() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- valores ----------


@router.get("/valores", response_model=list[s.ValorOut])
async def valores(principal: Participar, session: SessionDep, empresa_id: uuid.UUID | None = None):
    return await service.listar_valores(
        session, await service.empresa_del_usuario(session, principal, empresa_id)
    )


@router.post("/valores", response_model=s.ValorOut, status_code=status.HTTP_201_CREATED)
async def crear_valor(datos: s.ValorIn, _: GestionarCultura, session: SessionDep):
    return await service.crear_valor(session, datos)


@router.delete("/valores/{valor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirar_valor(valor_id: uuid.UUID, _: GestionarCultura, session: SessionDep):
    await service.retirar_valor(session, valor_id)
    return _vacio()


# ---------- reconocimientos ----------


@router.get("/reconocimientos", response_model=list[s.ReconocimientoOut])
async def reconocimientos(
    principal: Participar,
    session: SessionDep,
    empresa_id: uuid.UUID | None = None,
    para_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
):
    return await service.listar_reconocimientos(session, principal, empresa_id, para_id, limite)


@router.post("/reconocimientos", response_model=s.ReconocimientoOut, status_code=status.HTTP_201_CREATED)
async def reconocer(datos: s.ReconocimientoIn, principal: Participar, session: SessionDep):
    return await service.reconocer(session, principal, datos, date.today())


@router.post("/reconocimientos/{reconocimiento_id}/aplauso", response_model=s.Aplausos)
async def aplaudir(reconocimiento_id: uuid.UUID, principal: Participar, session: SessionDep):
    return await service.aplaudir(session, principal, reconocimiento_id)


@router.post("/reconocimientos/{reconocimiento_id}/ocultar", status_code=status.HTTP_204_NO_CONTENT)
async def ocultar(reconocimiento_id: uuid.UUID, datos: s.OcultarIn, _: GestionarCultura, session: SessionDep):
    await service.ocultar(session, reconocimiento_id, datos)
    return _vacio()


@router.get("/reconocimientos/resumen", response_model=s.ResumenReconocimientos)
async def resumen(_: GestionarCultura, session: SessionDep, empresa_id: uuid.UUID, desde: date, hasta: date):
    return await service.resumen_reconocimientos(session, empresa_id, desde, hasta)


# ---------- comunicados ----------


@router.get("/comunicados/mios", response_model=list[s.ComunicadoOut])
async def mis_comunicados(principal: Participar, session: SessionDep):
    return await service.mis_comunicados(session, principal, date.today())


@router.post("/comunicados/{comunicado_id}/leer", response_model=s.ComunicadoOut)
async def leer(comunicado_id: uuid.UUID, principal: Participar, session: SessionDep):
    return await service.leer(session, principal, comunicado_id, date.today(), confirmar=False)


@router.post("/comunicados/{comunicado_id}/confirmar", response_model=s.ComunicadoOut)
async def confirmar(comunicado_id: uuid.UUID, principal: Participar, session: SessionDep):
    """«Leí y entendí»: queda la fecha y hora de la confirmación."""
    return await service.leer(session, principal, comunicado_id, date.today(), confirmar=True)


@router.get("/comunicados", response_model=list[s.ComunicadoOut])
async def comunicados(_: GestionarComunicados, session: SessionDep, empresa_id: uuid.UUID):
    return await service.listar_gestion(session, empresa_id)


@router.post("/comunicados", response_model=s.ComunicadoOut, status_code=status.HTTP_201_CREATED)
async def publicar(datos: s.ComunicadoIn, principal: GestionarComunicados, session: SessionDep):
    return await service.crear_comunicado(session, principal, datos, date.today())


@router.get("/comunicados/{comunicado_id}/pendientes", response_model=list[s.PendienteLectura])
async def pendientes(comunicado_id: uuid.UUID, _: GestionarComunicados, session: SessionDep):
    return await service.pendientes_lectura(session, comunicado_id)


@router.delete("/comunicados/{comunicado_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirar(comunicado_id: uuid.UUID, _: GestionarComunicados, session: SessionDep):
    await service.retirar_comunicado(session, comunicado_id)
    return _vacio()


# ---------- celebraciones ----------


@router.get("/celebraciones", response_model=list[s.Celebracion])
async def celebraciones(
    principal: Participar,
    session: SessionDep,
    empresa_id: uuid.UUID | None = None,
    dias: Annotated[int, Query(ge=1, le=90)] = 30,
):
    return await service.celebraciones(session, principal, empresa_id, date.today(), dias)
