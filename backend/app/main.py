from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.db import db
from app.core.errors import registrar_manejadores
from app.modules.analitica.router import router as tablero_router
from app.modules.bienestar.router import router as bienestar_router
from app.modules.ciclo_vida.router import analitica_router
from app.modules.ciclo_vida.router import router as ciclo_vida_router
from app.modules.comites.router import router as comites_router
from app.modules.contratos.router import router as contratos_router
from app.modules.cultura.router import router as cultura_router
from app.modules.desempeno.router import router as desempeno_router
from app.modules.documentos.generacion_router import generados_router, plantillas_router
from app.modules.documentos.router import firmas_router
from app.modules.documentos.router import router as documentos_router
from app.modules.encuestas.router import router as encuestas_router
from app.modules.formacion.router import publico_router
from app.modules.formacion.router import router as formacion_router
from app.modules.inicio.router import router as inicio_router
from app.modules.notificaciones.router import router as notificaciones_router
from app.modules.organizacion.router import router as organizacion_router
from app.modules.parametros.router import router as parametros_router
from app.modules.personal.expediente_router import publico_laboral_router
from app.modules.personal.expediente_router import router as expediente_router
from app.modules.personal.router import entidades_router, habeas_router, importacion_router
from app.modules.personal.router import router as personal_router
from app.modules.personas.router import router as personas_router
from app.modules.seguridad.router import auditoria_router, auth_router, roles_router, usuarios_router
from app.modules.seleccion.router import publico_empleos_router
from app.modules.seleccion.router import router as seleccion_router
from app.modules.sst.router import router as sst_router
from app.modules.tiempos.router import router as tiempos_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not db.configurada:
        db.configurar(get_settings().database_url)
    yield
    await db.cerrar()


def crear_app() -> FastAPI:
    settings = get_settings()
    docs = settings.app_env != "produccion"
    app = FastAPI(
        title="Plataforma de Gestión del Talento Humano",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    registrar_manejadores(app)

    api = APIRouter(prefix="/api/v1")
    for router in (
        auth_router,
        usuarios_router,
        roles_router,
        auditoria_router,
        parametros_router,
        organizacion_router,
        personal_router,
        habeas_router,
        entidades_router,
        importacion_router,
        contratos_router,
        tiempos_router,
        documentos_router,
        firmas_router,
        plantillas_router,
        generados_router,
        formacion_router,
        publico_router,
        encuestas_router,
        ciclo_vida_router,
        analitica_router,
        tablero_router,
        sst_router,
        desempeno_router,
        notificaciones_router,
        bienestar_router,
        comites_router,
        expediente_router,
        inicio_router,
        personas_router,
        cultura_router,
        publico_laboral_router,
        seleccion_router,
        publico_empleos_router,
    ):
        api.include_router(router)
    app.include_router(api)

    @app.get("/health", tags=["Sistema"])
    async def health() -> dict[str, str]:
        return {"estado": "ok"}

    return app


app = crear_app()
