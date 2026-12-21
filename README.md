# Plataforma de Gestión del Talento Humano

HRIS para Colombia: personal y contratos, tiempos y prenómina, formación, bienestar, comités, encuestas anónimas, rotación y SG-SST.

- Diseño y modelo de datos: [docs/fase-1-arquitectura-y-modelo-de-datos.md](docs/fase-1-arquitectura-y-modelo-de-datos.md)
- Reglas para desarrollar: [CLAUDE.md](CLAUDE.md)

## Arranque rápido con Docker

```bash
cp .env.example .env        # complete JWT_SECRET, DATA_ENCRYPTION_KEYS, DATA_HASH_KEY, ADMIN_*
docker compose up --build
```

API: http://localhost:8000/api/docs

## Demostración local sin PostgreSQL

```bash
cd backend
python -m scripts.dev_sqlite      # crea backend/.env, la base SQLite y datos ficticios
uvicorn app.main:app --port 8000
```

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173 (usa la API por proxy)
```

El usuario de prueba queda en `backend/.env` (`ADMIN_EMAIL` / `ADMIN_PASSWORD`); al primer ingreso pide cambiar la contraseña.
SQLite es solo para demostración: producción usa PostgreSQL con Alembic.

## Worker de alertas

Proceso aparte del API (servicio `worker` en Docker). Revisa todos los días, a `ALERTAS_HORA`, los contratos por
vencer y su preaviso, los periodos de prueba, los exámenes médicos, la dotación, la reposición de EPP, las tareas
de ingreso y retiro, los documentos por vencer y las encuestas y evaluaciones pendientes. Crea notificaciones
(la campana del encabezado) y, si hay `SMTP_HOST`, envía a cada usuario un resumen por correo.

```bash
cd backend
python -m app.worker              # queda corriendo y revisa a diario
python -m app.worker --una-vez    # una sola revisión (útil desde cron o el Programador de tareas)
```

Es idempotente: varias corridas el mismo día no repiten notificaciones. Un administrador también puede
lanzar la revisión con «Revisar ahora» en la campana.

## Pruebas de punta a punta

Desde `frontend/`: `npm run e2e` (la primera vez, `npx playwright install chromium`). Playwright levanta una API con una base SQLite nueva y los datos de demostración (`backend/scripts/e2e_servidor.py`, con su propio `backend/.env.e2e`, `dev_e2e.db` y `archivos_e2e/`, que no tocan la demo) y el frontend en el puerto 5174. Con otro intérprete de Python: `E2E_PYTHON=/ruta/python npm run e2e`. Escenarios en `frontend/e2e/`: acceso por rol, solicitud y aprobación de vacaciones, aprobación de jornadas con horas extra, postulación en el portal y avance en el embudo, y confirmación de comunicados. También corren en el CI.

## Portal público de empleo

`/empleos` no requiere sesión. La API limita las postulaciones a `PORTAL_MAX_POSTULACIONES_IP_HORA` por hora desde una misma IP (responde `429` con `Retry-After`); el conteo vive en la base de datos, así que vale con varios procesos, y solo se guarda una huella HMAC de la IP. Si la API está detrás de un proxy inverso, arranque uvicorn con `--proxy-headers` (ya lo hacen el `Dockerfile` y `docker-compose.yml`) y ponga en `FORWARDED_ALLOW_IPS` la IP del proxy: de lo contrario todas las postulaciones parecen venir del proxy y el límite bloquea a todos. Como segunda barrera, conviene un límite también en el proxy (p. ej. `limit_req` de Nginx).

Las plantillas de contratos en Word se pasan a PDF con LibreOffice: la imagen de Docker ya lo trae; en otra instalación, instálelo y, si no está en el `PATH`, ponga la ruta de `soffice` en `LIBREOFFICE_RUTA`. Sin él, se descarga el Word y se sube el PDF a mano.

## Integración continua

`.github/workflows/ci.yml` corre en cada push a `master` y en cada pull request: aplica todas las migraciones
sobre PostgreSQL 17, verifica que coincidan con los modelos (`alembic check`), ejecuta la semilla dos veces
(debe ser idempotente), prueba la reversión completa, corre las pruebas contra PostgreSQL y compila el frontend.
Las llaves que usa se generan en cada ejecución.

## Desarrollo local del backend

Requiere Python 3.12+ y PostgreSQL 15+.

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m pytest
```

> En Windows, si la ruta del proyecto es muy larga, cree el entorno virtual en una ruta corta
> (p. ej. `C:\venvs\th`): las DLL de SQLAlchemy no cargan en rutas que superan el límite de Windows.

## API disponible (Fase 2)

| Método | Ruta | Permiso |
|---|---|---|
| POST | `/api/v1/auth/login` · `/refresh` · `/logout` | — |
| GET | `/api/v1/auth/me` | autenticado |
| POST | `/api/v1/auth/cambiar-password` | autenticado |
| GET/POST | `/api/v1/usuarios` | `usuarios:leer` / `usuarios:gestionar` (empresa) |
| GET/PATCH | `/api/v1/usuarios/{id}` | ídem |
| PUT | `/api/v1/usuarios/{id}/roles` | `usuarios:gestionar` (empresa) |
| GET | `/api/v1/roles` | `roles:leer` |
| GET | `/api/v1/auditoria` | `auditoria:leer` |
| GET/POST | `/api/v1/parametros` | `parametros:leer` / `parametros:gestionar` |
| GET | `/api/v1/parametros/{codigo}/vigente?fecha=` | `parametros:leer` |
| GET/POST | `/api/v1/parametros/festivos` · `/festivos/generar` · `/smlmv` | ídem |
| GET/POST/PATCH | `/api/v1/organizacion/{empresas,sedes,areas,centros-costo,cargos}` | `colaboradores:leer` / `colaboradores:gestionar` (empresa) |
| GET/POST/PATCH | `/api/v1/colaboradores` · `/{id}` | `colaboradores:leer` (según alcance) / `colaboradores:gestionar` |
| GET/PUT | `/api/v1/colaboradores/{id}/sensibles?finalidad=` | `datos_sensibles:leer` / `datos_sensibles:gestionar` + autorización vigente |
| GET/POST | `/api/v1/colaboradores/{id}/autorizaciones` · `/{aut}/revocar` | titular o `colaboradores:gestionar` (empresa) |
| GET/POST | `/api/v1/colaboradores/{id}/afiliaciones` · `/api/v1/entidades-ss` | `colaboradores:leer` / `colaboradores:gestionar` |
| GET/POST | `/api/v1/habeas-data/politicas` · `/politicas/vigente` | autenticado / `colaboradores:gestionar` (empresa) |
| GET/POST | `/api/v1/contratos` · `/{id}` · `/alertas` · `/cuota-sena` | `contratos:leer` (según alcance) / `contratos:gestionar` (empresa) |
| POST | `/api/v1/contratos/{id}/{prorrogas,preaviso,procesar-vencimiento,otrosies,terminar}` | `contratos:gestionar` (empresa) |
| GET/POST | `/api/v1/tiempos/novedades` · `/{id}/decision` · `/{id}/anular` | `novedades:leer` / titular (`novedades:solicitar`) o `novedades:aprobar` |
| GET | `/api/v1/tiempos/vacaciones/{colaborador}/saldo` | `novedades:leer` |
| GET/POST/PATCH | `/api/v1/tiempos/incapacidades` · `/{id}/anular` | `novedades:leer` / `incapacidades:gestionar` |
| GET/POST | `/api/v1/tiempos/horas` · `/{id}/anular` | `novedades:leer` / `horas:registrar` |
| GET/POST/DELETE | `/api/v1/documentos` (multipart) · `/{id}/contenido?finalidad=` · `/por-vencer` · `/tipos` | titular, `colaboradores:leer/gestionar`; sensibles con `datos_sensibles:*` |
| GET/POST | `/api/v1/documentos/{id}/firmas` · `/api/v1/firmas/mias` · `/{id}/firmar` · `/{id}/rechazar` · `/{id}/anular` · `/{id}/constancia` | `colaboradores:gestionar` (empresa) para enviar; el firmante para firmar |
| GET/POST/PUT/DELETE | `/api/v1/plantillas-documento` · `/campos` · `/ejemplo` · `/{id}/valores` · `/{id}/archivo` | `contratos:gestionar` (empresa) |
| GET/POST/DELETE | `/api/v1/documentos-generados` · `/preparar` · `/lote` · `/zip` · `/{id}/word` · `/{id}/pdf` · `/{id}/archivar` | `contratos:gestionar` (empresa); archivar exige también `colaboradores:gestionar` |
| GET/POST/PATCH | `/api/v1/formacion/{cursos,requisitos,sesiones}` · `/sesiones/{id}/{convocar,detalle,qr,asistencia-manual,estado}` · `/cumplimiento` · `/certificados/externos` | `formacion:gestionar` (empresa) |
| GET/POST | `/api/v1/formacion/sesiones/{id}/{asistencia,evaluacion}` · `/mis-sesiones` · `/certificados` · `/certificados/{id}/pdf` | participante / `formacion:leer` |
| GET/POST | `/api/v1/encuestas` · `/plantillas` · `/{id}/aplicaciones` · `/aplicaciones` · `/aplicaciones/{id}/cerrar` | `encuestas:gestionar` (empresa) |
| GET | `/api/v1/encuestas/aplicaciones/{id}/{resultados,respuestas}` (`?segmentar_por=area\|sede\|antiguedad`) | `encuesta_resultado:ver` (empresa) |
| GET/POST | `/api/v1/encuestas/mias` · `/aplicaciones/{id}/responder` | `encuestas:responder` |
| GET/POST/DELETE | `/api/v1/ciclo-vida/{plantillas,procesos,activos,accesos}` · `/procesos/{id}/cerrar` · `/tareas/{id}` · `/activos/{id}/devolucion` · `/accesos/{id}/bloqueo` | `ciclo_vida:gestionar` (empresa) |
| GET/POST | `/api/v1/ciclo-vida/paz-salvo/pendientes` · `/paz-salvo/{id}/firmar` | `paz_salvo:aprobar` (equipo: solo jefe inmediato) |
| GET | `/api/v1/analitica/rotacion?empresa_id=&anio=` | `analitica:ver` (empresa) |
| GET/POST | `/api/v1/sst/{examenes,restricciones,alertas}` · `/examenes/{id}/{resultado,anular}` · `/restricciones/{id}/seguimiento` | `examenes_medicos:gestionar` (empresa) |
| POST | `/api/v1/sst/examenes/{id}/recomendaciones` · `/restricciones/{id}/leer` (con finalidad) | `datos_sensibles:leer` (empresa) |
| GET/POST/DELETE | `/api/v1/sst/{elementos,matriz,dotacion,entregas,psicosocial}` · `/psicosocial/{id}/{resultados,actividades}` · `/actividades/{id}` | `sst:leer` / `sst:gestionar` (empresa) |
| GET/POST/DELETE | `/api/v1/desempeno/{competencias,competencias-cargo,ciclos,periodo-prueba}` · `/ciclos/{id}/{lanzar,cerrar,evaluaciones}` · `/evaluaciones/{id}/calibrar` · `/brechas/{id}` · `/brechas/{id}/convocar` | `desempeno:gestionar` (empresa) |
| GET/POST/PUT/PATCH | `/api/v1/desempeno/{mis-evaluaciones,mis-resultados,a-cargo}` · `/calificar/{fila}` · `/evaluaciones/{id}` · `/evaluaciones/{id}/{objetivos,consolidar}` · `/objetivos/{id}` | `desempeno:evaluar` (jefe inmediato o el propio evaluado según el caso) |
| GET/POST | `/api/v1/notificaciones` · `/{id}/leer` · `/leer-todas` | usuario autenticado (solo las suyas) |
| POST/GET | `/api/v1/notificaciones/ejecutar` · `/ejecuciones` | `notificaciones:administrar` (empresa) |
| GET/POST/PATCH | `/api/v1/bienestar/{planes,actividades,beneficios,otorgados}` · `/planes/{id}/actividades` · `/actividades/{id}/{asistentes,satisfaccion}` · `/otorgados/{id}/anular` | `bienestar:gestionar` (empresa) |
| GET/POST | `/api/v1/comites` · `/{id}/{miembros,elecciones,reuniones}` · `/elecciones/{id}/{candidatos,abrir,escrutar}` · `/miembros/{id}/retiro` · `/compromisos/{id}/cumplir` | `comites:leer` / `comites:gestionar` (actas de convivencia: solo el comité) |
| GET/POST | `/api/v1/comites/votaciones/mias` · `/elecciones/{id}/votar` | `comites:votar` |
| GET/POST | `/api/v1/comites/convivencia/casos` · `/casos/{id}/actuaciones` | `convivencia_caso:gestionar` (solo el Comité de Convivencia) |
| GET/POST/PUT/DELETE | `/api/v1/colaboradores/{id}/{contactos,familiares,formacion-academica,experiencia,antecedentes}[/{registro}]` | `colaboradores:leer` / `colaboradores:gestionar` en su alcance; el titular edita lo suyo salvo antecedentes (solo gestión) |
| GET | `/api/v1/publico/certificados/{codigo}` | público (sin sesión) |
| GET | `/api/v1/inicio/pendientes` | cualquier usuario (cada fuente según sus permisos) |
| GET | `/api/v1/inicio/configuracion` | `colaboradores:gestionar` (empresa) |
| GET | `/api/v1/tiempos/ausencias?desde&hasta` | `novedades:leer` en su alcance (máx. 62 días) |
| GET/POST | `/api/v1/colaboradores/{id}/certificados-laborales` · `/certificados-laborales/{id}/pdf` | el titular o `colaboradores:gestionar` |
| GET | `/api/v1/publico/certificados-laborales/{codigo}` | público (sin sesión) |
| GET | `/api/v1/personas/directorio` · `/personas/buscar?q=` | usuario autenticado (directorio de su empresa; la búsqueda por documento solo dentro de `colaboradores:leer`) |
| GET | `/api/v1/personas/{id}/resumen` · `/personas/{id}/linea-tiempo` | el titular o `colaboradores:leer` en su alcance (cada fuente con su propio permiso) |
| GET/POST | `/api/v1/importacion/colaboradores/plantilla` · `/vista-previa` · `` (importar) | `colaboradores:gestionar` (empresa); con contratos, también `contratos:gestionar` |
| GET/POST/DELETE | `/api/v1/cultura/valores` · `/cultura/reconocimientos` · `/{id}/aplauso` · `/{id}/ocultar` · `/reconocimientos/resumen` · `/cultura/celebraciones` | `cultura:participar`; valores, moderación y resumen con `cultura:gestionar` (empresa) |
| GET/POST/DELETE | `/api/v1/cultura/comunicados/mios` · `/{id}/leer` · `/{id}/confirmar` · `/cultura/comunicados` · `/{id}/pendientes` | lectura con `cultura:participar`; publicar y seguimiento con `comunicados:gestionar` (empresa) |
| GET/POST | `/api/v1/encuestas/aplicaciones/{id}/dimensiones` · `/aplicaciones/{id}/planes` · `/encuestas/planes[/mios]` · `/planes/{id}/acciones` · `/acciones/{id}/completar` · `/planes/{id}/cerrar` | diagnóstico con `encuesta_resultado:ver`; crear con `encuestas:gestionar`; acciones y cierre también el responsable |
| GET/POST/DELETE | `/api/v1/tiempos/puntos-marcacion` · `/{id}/qr` | listar: autenticado; crear, retirar y QR: `asistencia:gestionar` (empresa) |
| GET/POST | `/api/v1/tiempos/marcaciones` · `/marcaciones/mias` · `/marcaciones/manual` · `/marcaciones/{id}/anular` | marcar: `asistencia:marcar`; manual y anular: `horas:registrar` en su alcance |
| GET/POST | `/api/v1/tiempos/jornadas` · `/jornadas/aprobar` | ver: `novedades:leer`; aprobar: `horas:registrar` (nunca la propia) |
| GET | `/api/v1/analitica/tablero?empresa_id&desde&hasta&area_id` | `analitica:ver` (empresa) |
| GET/POST/PATCH | `/api/v1/seleccion/vacantes` · `/{id}` · `/{id}/{publicar,cerrar,cubrir}` · `/{id}/postulaciones` | `seleccion:gestionar` (empresa); el responsable con `seleccion:evaluar` ve las suyas |
| GET/POST | `/api/v1/seleccion/postulaciones/{id}` · `/hoja-vida` · `/notas` · `/estado` · `/convertir` · `/suprimir` | ver y anotar: gestión o responsable; mover, convertir y suprimir: `seleccion:gestionar` (convertir exige también `colaboradores:gestionar` y `contratos:gestionar`) |
| GET/POST | `/api/v1/publico/empleos` · `/politica-datos` · `/{codigo}` · `/{codigo}/postular` (multipart) | público (sin sesión) |
| GET/POST/PATCH | `/api/v1/desempeno/uno-a-uno` · `/uno-a-uno/{id}/acuerdos` · `/acuerdos/{id}/cumplir` · `/desempeno/feedback` · `/feedback/{recibido,enviado}` · `/feedback/equipo/{id}` · `/feedback/solicitudes` | `desempeno:evaluar`; el 1:1 lo agenda el jefe del contrato vigente; `/feedback/equipo` solo el jefe inmediato |
| GET/POST | `/api/v1/tiempos/prenomina/cortes` · `/{id}/items` · `/{id}/cerrar` · `/{id}/exportar?formato=csv\|xlsx\|json` | `prenomina:gestionar` (empresa) |
