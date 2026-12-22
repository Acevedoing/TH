# CLAUDE.md — Plataforma de Gestión del Talento Humano (Colombia)

HRIS web para una empresa colombiana. Monolito modular: `backend/` (FastAPI + SQLAlchemy 2 async + PostgreSQL) y `frontend/` (React 18 + Vite + TS + Tailwind v4 + componentes estilo shadcn en `src/components/ui.tsx`, TanStack Query, React Router, react-hook-form).
Diseño completo: `docs/fase-1-arquitectura-y-modelo-de-datos.md`. Léelo antes de crear tablas nuevas.
Evolución propuesta (benchmark, brechas, guía UX/UI y hoja de ruta): `docs/fase-2-benchmark-y-hoja-de-ruta-ux.md`.

## Comandos (desde `backend/`)

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev]"   # Windows; en Linux/macOS: .venv/bin/
.venv/Scripts/python -m pytest                     # pruebas (SQLite temporal por defecto)
TEST_DATABASE_URL=postgresql+asyncpg://... .venv/Scripts/python -m pytest   # pruebas contra PostgreSQL
.venv/Scripts/python -m ruff check . && .venv/Scripts/python -m ruff format --check .
.venv/Scripts/alembic upgrade head                 # migraciones (requiere PostgreSQL)
.venv/Scripts/python -m app.seed                   # roles, permisos, parámetros legales, festivos, admin
.venv/Scripts/uvicorn app.main:app --reload        # API en http://localhost:8000/api/docs
.venv/Scripts/python -m app.worker                 # worker de alertas: diario a ALERTAS_HORA (--una-vez: una corrida)
```

En esta máquina el venv vive en `C:\Users\a.acevedo\.venvs\th` (la ruta del proyecto es demasiado larga para las DLL de SQLAlchemy): usar `/c/Users/a.acevedo/.venvs/th/Scripts/python`.
Las pruebas corren sobre SQLite (esquemas aplanados con `schema_translate_map`); la restricción `EXCLUDE` de vigencias y el índice parcial solo existen en PostgreSQL vía Alembic. Al agregar modelos: generar las operaciones con `python -m scripts.generar_ops <esquema|esquema.tabla> ...`, pegarlas en una migración nueva y correr las pruebas: `tests/test_migraciones.py` falla si modelos y migraciones no coinciden.
- **No nombrar `version` a ninguna columna de negocio**: es la columna de control de `AuditMixin` (por eso la política usa `numero_version`).

## Frontend (desde `frontend/`)

```bash
npm install && npm run dev        # http://localhost:5173, proxy /api -> :8000
npm run typecheck && npm run build
E2E_PYTHON=/c/Users/a.acevedo/.venvs/th/Scripts/python npm run e2e   # Playwright: API con base nueva + frontend en :5174
```

- `node_modules` es una unión (junction) a `C:\Users\a.acevedo\.venvs\th-front-nm` por el límite de ruta de Windows.
- Demo local sin PostgreSQL: `python -m scripts.dev_sqlite` (backend) crea `backend/.env`, `dev.db` y datos ficticios. `.claude/launch.json` define los servidores `api` y `web`.
- Tipos de la API en `src/lib/tipos.ts` (espejo manual de los schemas Pydantic: actualizarlos al cambiar un schema). Cliente en `src/lib/api.ts`: access token en memoria y refresh en cookie con una sola renovación a la vez (el backend revoca la familia si se reusa un refresh).
- El menú y las rutas se filtran con `puede(permiso, alcance)` (`src/lib/sesion.tsx`), con el mismo criterio que el backend; el backend sigue siendo la autoridad.
- **Migración a Fluent UI v9 en curso** (fases: 1 tema ✔, 2 marco de la aplicación ✔, 3 componentes compartidos, 4 pantallas por módulo, 5 validación y limpieza de Radix/Lucide). Tema en `src/theme/eccosisTheme.ts`; los tonos `marca-*` de `index.css` son los mismos: cambiarlos juntos. Tailwind solo en `<div>` de estructura; los componentes de Fluent se ajustan con `makeStyles` o sus props, nunca con clases de Tailwind. No usar `@fluentui/react` (v8).
- Marco en `components/Plantilla.tsx` (≥1024 px: encabezado de 48 px y menú de 240/56 px; menos: barra inferior y panel «Más»); opciones y permisos del menú en `components/menu.ts`. Logos en `components/Marca.tsx` (el blanco, solo sobre `#0D2854`).
- Las pantallas se cargan por partes con `perezosa()` en `Aplicacion.tsx`: una pantalla nueva se registra igual.
- La empresa activa (selector del encabezado) vive en `src/lib/empresa.tsx`.
- Pruebas de punta a punta en `frontend/e2e/` (Playwright). `backend/scripts/e2e_servidor.py` recrea `backend/.env.e2e`, `dev_e2e.db` y `archivos_e2e/` en cada corrida (`TH_ARCHIVO_ENV` cambia el archivo de entorno de la app) y quita el cambio obligatorio de contraseña del admin de demo. Al cambiar textos o etiquetas de pantallas que usan las pruebas, actualizarlas.

## Reglas de arquitectura (obligatorias)

1. **Ningún valor legal va en el código.** Jornada, recargos, topes de horas extra, días de vacaciones, preaviso, SMLMV, festivos, cuotas… se leen de `param.parametro_legal` / `param.smlmv` / `param.festivo` **con la fecha del hecho** (`parametros.service.valor_vigente(session, codigo, fecha)`). Los códigos válidos están en `app/reglas_legales/codigos.py`. Si una norma nueva cambia un valor, se inserta una vigencia nueva; nunca se edita la anterior.
2. **Cálculos normativos = funciones puras** en `app/reglas_legales/` (sin BD, sin FastAPI). Reciben los parámetros ya resueltos y devuelven resultados con trazabilidad (qué parámetro y qué vigencia se aplicó). Cada regla tiene pruebas con fechas de corte (antes/después de cada cambio de vigencia).
3. **Capas por módulo** (`app/modules/<modulo>/`): `router` (HTTP + permisos) → `service` (reglas de negocio, `commit`) → `repository`/consultas → `models`. El router nunca hace `commit`; el service sí (una transacción por caso de uso).
4. **Un esquema de PostgreSQL por módulo** (`seguridad`, `auditoria`, `param`, `personal`, `contratos`, `tiempos`, `formacion`, `bienestar`, `comites`, `encuesta`, `encuesta_anon`, `ciclo_vida`, `sst`, `desempeno`, `notificacion`, `cultura`, `seleccion`). Los nombres de tabla deben ser únicos entre esquemas (en SQLite de pruebas los esquemas se aplanan).
5. **Toda tabla de negocio** hereda `AuditMixin` (id UUIDv7, created/updated, version) y, si es eliminable, `SoftDeleteMixin`. **Prohibido el borrado físico** de entidades con `SoftDeleteMixin` (el listener de auditoría lo bloquea). Los registros de SST se conservan mínimo 20 años (Decreto 1072, art. 2.2.4.6.13).
6. **Auditoría automática**: el listener `before_flush` (`app/core/audit.py`) escribe `auditoria.cambio` con antes/después. Columnas sensibles se enmascaran (`__audit_mask__` o tipo `TextoCifrado`). No escribas auditoría a mano.
7. **Datos sensibles (Ley 1581/2012, art. 5)** —salud, discapacidad, diagnósticos, firmas/biometría, etnia, datos de víctimas, casos de convivencia— van en columnas `TextoCifrado` (AES-256-GCM, llaves fuera de la BD) y solo se leen con el permiso `datos_sensibles:leer`. Si se requiere búsqueda exacta, añade una columna `<campo>_hash` con `hash_busqueda()`.
8. **Fechas**: `date` para hechos laborales; `FechaHoraUTC` para instantes (siempre con zona). La zona de negocio es `America/Bogota`.
9. **Dinero** `Numeric(14,2)` COP, **horas** `Numeric(6,2)`. Nunca `float`.
10. **Relaciones ORM**: `lazy="selectin"` o carga explícita; el `AsyncSession` no admite lazy loading implícito.
11. **Errores de dominio** con `app/core/errors.py` (`NoEncontrado`, `Conflicto`, `ReglaNegocio`, `Prohibido`); respuesta `{"error": {"codigo", "mensaje", "detalle"}}`.
12. Código, nombres de tablas, columnas, endpoints y mensajes **en español**; sin tildes ni ñ en identificadores (`anio`, `dias_habiles`).

## Seguridad y RBAC

- Access token JWT de 15 min (Bearer). Refresh token opaco en cookie `httpOnly` `th_refresh` (path `/api/v1/auth`), rotativo, con **detección de reuso** (si se reusa un refresh revocado se revoca toda la familia).
- `token_version` del usuario invalida todos sus access tokens (cambio de contraseña, desactivación).
- Bloqueo tras `LOGIN_MAX_INTENTOS` fallos. Mensaje de error genérico (no revela si el usuario existe).
- Permisos `recurso:accion`, catálogo en `app/modules/seguridad/permisos.py`. El **alcance** (`propio < equipo < area < sede < empresa`) se otorga en la asignación usuario-rol, no en el rol.
- En los routers: `Depends(requiere("contratos:gestionar", Alcance.EMPRESA))`. Los services filtran por alcance cuando el permiso es menor que `empresa`.
- Roles base: `ADMIN_TH`, `GERENCIA`, `HSEQ_SST`, `LIDER_PROCESO`, `COLABORADOR`, `COMITE_CONVIVENCIA`. **Los casos de convivencia (Ley 1010/2006) solo los ve `COMITE_CONVIVENCIA`**, ni siquiera `ADMIN_TH`.

## Reglas de negocio legales (Colombia) — referencia para implementar

> Valores parametrizados; estas son las reglas de *comportamiento*. Validar con asesoría jurídica antes de producción.

**Contratos (CST, Ley 2466 de 2025)**
- Regla general: término **indefinido**. Si el tipo no se especifica, es indefinido.
- **Fijo**: debe constar por escrito; preaviso ≥ 30 días antes del vencimiento (si no, se prorroga por un periodo igual). Duración acumulada con prórrogas ≤ 4 años (`CONTRATO_FIJO_MAX_ANIOS`); al superarlo se convierte en indefinido. Inferior a 1 año: hasta 3 prórrogas por periodos iguales o inferiores; luego, mínimo 1 año.
- **Obra o labor**: descripción precisa y detallada de la obra obligatoria.
- **Aprendizaje SENA / prácticas**: no se prorroga; apoyo de sostenimiento según fase y SMLMV vigente. Norma reglamentaria referida por el negocio: Decreto 223 de 2026 (**pendiente de verificar** su texto).
- **Periodo de prueba**: ≤ 2 meses; en fijo < 1 año, ≤ 1/5 de la duración. Debe constar por escrito.
- **Cuota SENA**: 1 aprendiz por cada 20 trabajadores + 1 por fracción ≥ 10; empresas con 15–20 trabajadores: 1.
- **Cuota de discapacidad**: parametrizada (`CUOTA_DISCAPACIDAD_*`), norma por confirmar.

**Jornada y recargos**
- Jornada máxima semanal: 44 h desde 15-jul-2025, **42 h desde 15-jul-2026** (Ley 2101/2021).
- Trabajo nocturno: desde **19:00** (desde 25-dic-2025, Ley 2466) hasta 06:00. Recargo nocturno 35 %.
- Dominical/festivo: 80 % desde 1-jul-2025, **90 % desde 1-jul-2026**, 100 % desde 1-jul-2027 (Ley 2466). El % aplicable es el vigente en la **fecha trabajada**.
- Horas extra: diurna +25 %, nocturna +75 %; **máximo 2 diarias y 12 semanales**. Los recargos se acumulan (extra dominical nocturna = dominical + extra nocturna).
- Festivos: Ley 51 de 1983 (Ley Emiliani) — calculados en `reglas_legales/festivos.py`.

**Vacaciones y licencias**
- 15 días hábiles por año de servicio (proporcional). Sábado hábil o no según la jornada pactada. Festivos nunca son hábiles.
- Licencias: maternidad 18 semanas (Ley 1822/2017), paternidad (Ley 2114/2021, parametrizar), luto 5 días hábiles (Ley 1280/2009), y las licencias de la Ley 2466 (citas médicas especializadas, obligaciones escolares, etc.) como `tipo_novedad` parametrizable.

**Incapacidades**
- Origen común: días 1–2 empleador; días 3–180 EPS (66,67 %, nunca inferior al SMLMV diario); 181–540 AFP. Las prórrogas acumulan el conteo desde la inicial.
- Origen laboral: ARL 100 % desde el día siguiente al evento.

**SST (Decreto 1072/2015)**
- Exámenes médicos de ingreso, periódicos y egreso (el egreso se ordena al terminar y el trabajador tiene 5 días hábiles). El empleador guarda **solo el concepto de aptitud y las recomendaciones**; nunca la historia clínica.
- Dotación (CST art. 230): 3 entregas al año (30-abr, 31-ago, 20-dic) a quienes devengan ≤ 2 SMLMV y tengan > 3 meses de antigüedad. No se compensa en dinero.
- Batería psicosocial (Res. 2764/2022): la plataforma registra seguimiento y cobertura, no aplica los instrumentos. Periodicidad: anual si riesgo alto, cada 2 años si medio/bajo.

**Encuestas anónimas**
- Participación (`encuesta.participacion`) y contenido (`encuesta_anon.*`) **sin FK, sin ID compartido, sin hora** (solo fecha), insertadas en lote con orden aleatorio. UUID v4 (no v7) en el esquema anónimo.
- No se reporta un segmento con menos de `umbral_minimo_reporte` (5) respuestas. La auditoría no registra el contenido anónimo.

**Habeas data**
- Antes de guardar datos sensibles debe existir `personal.autorizacion_datos` vigente con `incluye_sensibles = true` para la versión actual de la política.

## Estado

- [x] Fase 1 — arquitectura y modelo de datos
- [x] Fase 2 — base del backend: configuración, BD, auditoría, cifrado, auth JWT + RBAC, parámetros legales, festivos
- [x] Sprint 1 — organización, personal (expediente cifrado, afiliaciones, habeas data, datos sensibles), contratos (validación normativa, prórrogas, preaviso, otrosí, terminación, alertas, cuota SENA)
- [x] Frontend de lo construido: login, cambio de contraseña, inicio, colaboradores y expediente (datos, contratos, seguridad social, habeas data, sensibles), contratos (detalle, preaviso, prórroga, vencimiento, otrosí, terminación), vencimientos, organización, parámetros, habeas data y entidades, usuarios y roles, auditoría
- [x] Expediente completo: soportes en `documento.archivo` (pestaña Documentos) y, en `personal`, contactos de emergencia (teléfono cifrado, un principal), núcleo familiar y beneficiarios EPS/caja con advertencias por edad y núcleo (`BENEFICIARIO_*_EDAD_MAX_HIJO`, `reglas_legales/familia.py`), formación académica, experiencia laboral y antecedentes (observación cifrada, solo gestión); autoservicio del titular salvo antecedentes; rutas genéricas en `personal/expediente_router.py` (`SECCIONES`)
- [x] Sprint 2 — tiempos: novedades con aprobación (vacaciones en días hábiles con reintegro, licencias con topes parametrizados, permisos por horas), saldo de vacaciones (año de 360 días, descuenta licencias no remuneradas y suspensiones), incapacidades (reparto empleador/EPS/AFP/ARL, prórrogas, diagnóstico cifrado), horas extra y recargos (clasificación por minuto, límites 2/12), pre-nómina (consolidado, cierre congelado, exportación CSV/Excel/JSON) + pantallas
- [x] Documentos y firma electrónica: archivos cifrados en disco (`app/core/almacenamiento.py`, solo PDF/PNG/JPEG por firma de bytes, 10 MB), tipos con sensibilidad y vencimiento, firma electrónica simple con lectura previa obligatoria, nombre declarado, trazo cifrado, IP, huella SHA-256 verificada al firmar y constancia; firma masiva de políticas
- [x] Formación: cursos con evaluación (pre/post), matriz por cargo con plazo desde el ingreso, sesiones con convocatoria por cargo, asistencia por QR rotativo (HMAC, ventana de 2 min) con firma o manual, eficacia (mejora pre→post, aprobación), certificados PDF automáticos con código verificable públicamente (`/verificar/:codigo`, documento enmascarado), certificados externos, semáforo de cumplimiento
- [x] Encuestas con anonimato real: plantillas (clima, pulso, eNPS, onboarding 30/90, retiro, satisfacción), lanzamiento por área/sede con población mínima, respuestas anónimas en cola cifrada publicadas en lotes de 5 con orden aleatorio (o al cerrar), sin hora ni vínculo a la persona, sin auditoría del contenido, segmentación por área/sede/antigüedad con supresión k=5, comentarios solo en el total, eNPS; encuestas identificadas (retiro) con respuestas por persona
- [x] Rotación y retención (`ciclo_vida`): onboarding automático al crear un contrato y offboarding al terminarlo (misma transacción), plantillas por cargo o generales (o la lista por defecto), vencimientos en días hábiles, paz y salvo por área (el líder solo firma el de jefe inmediato de su equipo; el descuento es informativo, CST art. 149), activos y accesos que bloquean el cierre, encuestas identificadas programadas (onboarding 30/90 y entrevista de retiro), analítica de rotación (IR mensual/anual, voluntaria, por área, causal, antigüedad, retiro temprano y motivos de la entrevista)
- [x] SST (`sst`): exámenes médicos (órdenes, concepto de aptitud, próximo periódico; el egreso se ordena al terminar el contrato con límite en días hábiles), restricciones médicas; recomendaciones y restricciones cifradas y leídas solo con `datos_sensibles:leer` y finalidad registrada; dotación de ley por entrega (fechas, tope en SMLMV y antigüedad parametrizados, CST art. 230), matriz de dotación/EPP por cargo, entregas con talla y reposición por vida útil; batería psicosocial (cobertura, próxima aplicación según riesgo, resultados por dominio con mínimo 5 por área, plan de intervención con evidencia); alertas
- [x] Desempeño (`desempeno`): competencias por cargo con nivel esperado, ciclos 90/180/360 con pesos objetivos/competencias y por relación (renormalizados entre quienes calificaron), lanzamiento por área (jefe del contrato, pares del mismo jefe y colaboradores directos, máx. 3), calificación por competencia, pares y colaboradores anónimos (se fusionan en «otros» si son menos de 3), objetivos con pesos = 100 y cumplimiento topado en 100 %, consolidación (el jefe no puede forzar evaluadores pendientes), calibración con justificación, brechas → curso sugerido → convocatoria en una sesión de Formación; periodo de prueba con alerta a 15 días y decisión de continuar
- [x] Worker de alertas (`app/worker.py`, proceso separado, sin Redis): recolectores por módulo en `notificaciones/recolectores.py` que reutilizan las consultas de alertas de cada pantalla (contratos y preaviso, periodo de prueba, evaluaciones pendientes, exámenes vencidos y periódicos, dotación por entrega, reposición de EPP, tareas de ingreso/retiro vencidas, paz y salvo del jefe, documentos por vencer, encuestas por cerrar; y, desde las etapas 2C/2D, acuerdos de 1:1 y acciones de planes vencidos, jornadas con horas de más por aprobar —al jefe inmediato o, si no tiene, a `horas:registrar`—, postulaciones sin revisar y comunicados obligatorios sin confirmar tras 3 días); destinatarios por permiso con alcance o por colaborador; idempotente (clave única por usuario); campana en el encabezado; resumen por correo si hay SMTP; bitácora de corridas y corrida manual (`notificaciones:administrar`). Para agregar una alerta: escribir un recolector y registrarlo en `RECOLECTORES`
- [x] Bienestar (`bienestar`): plan anual con presupuesto, ejecución y cobertura; actividades con asistencia y acompañantes (solo si incluyen familia); encuesta de satisfacción anónima a los asistentes vía el motor de encuestas (mínimo 5); beneficios con `constituye_salario` explícito (CST art. 128), auxilio de conectividad solo para trabajo en casa/teletrabajo/remoto y nunca salarial; los otorgados marcados pasan a la prenómina (`BENEF_SALARIAL`, `BENEF_NO_SALARIAL`, `AUX_CONECTIVIDAD`)
- [x] Comités (`comites`): COPASST o vigía según la planta, convivencia, brigada y otros; conformación y periodicidad parametrizadas (`COPASST_*`, `CONVIVENCIA_*`, `COMITE_VIGENCIA_ANIOS`); vigencia calculada; miembros con cupos por parte; elección de los trabajadores con voto secreto (contador sin auditar + `votante` sin voto ni hora; sin parciales; el escrutinio posesiona a los elegidos y retira a los anteriores, salvo empate); reuniones con quórum, acta cifrada y compromisos; casos de convivencia cifrados solo con `convivencia_caso:gestionar` (ni ADMIN_TH ve casos ni actas de ese comité); alertas de vigencia, reuniones, conformación y compromisos en el worker
- [x] Etapa 2A (`docs/fase-2-benchmark-y-hoja-de-ruta-ux.md`): bandeja «Mis pendientes» (`app/modules/inicio`, sin tablas: reúne las fuentes de cada módulo según permisos; aprobar/rechazar novedades en línea), inicio por rol («Mi espacio», quién no está, configuración guiada de 7 pasos para gestión), certificado laboral en autoservicio (`personal.certificado_laboral`, contenido congelado, PDF y verificación pública `/verificar-laboral/:codigo` con documento enmascarado), calendario de ausencias del equipo (`/tiempos/ausencias`, máx. 62 días; suspensiones, ausencias e incapacidades se muestran como «No disponible» sin el motivo) y diálogos propios (`components/Dialogos.tsx`: `confirmar`/`pedir`; no usar `prompt()`/`confirm()` del navegador)
- [x] Etapa 2B: menú por secciones plegables («Mi espacio», «Nuestra gente») y búsqueda global Ctrl/⌘+K (`components/Busqueda.tsx`: pantallas del menú + personas); módulo `personas` sin tablas (directorio y organigrama solo con datos corporativos de contratos vigentes, búsqueda que abre la ficha si está en el alcance o la tarjeta del directorio si no, resumen de la ficha con salario solo para el titular o `contratos:leer`, línea de tiempo sin diagnósticos ni puntajes); carga masiva desde Excel (`personal/importacion.py`: plantilla con listas, vista previa con errores por fila, importación todo o nada que reutiliza `contratos.crear_sin_confirmar` y su onboarding); PWA (`public/manifest.webmanifest`, `public/sw.js` que nunca guarda respuestas de `/api`, registrado solo en producción) y barra inferior en el teléfono
- [x] Etapa 2C (cultura y desempeño continuo, migración 0014): esquema `cultura` con valores de la empresa, reconocimientos públicos entre compañeros ligados a un valor (aplausos, moderación con motivo por `cultura:gestionar`) y comunicados segmentados por área/sede con lectura y confirmación «Leí y entendí» (`comunicados:gestionar` ve audiencia, leídos y quién falta); aniversarios laborales (los cumpleaños no se publican sin autorización del titular); planes de acción de encuestas en `encuesta.plan_accion` / `accion_plan`, creados solo sobre dimensiones de grupos publicables (k) con el % favorable de partida congelado (`encuestas/planes.py`; 60 % es referencia de práctica, no legal); 1:1 jefe–colaborador (solo el jefe del contrato vigente agenda; notas privadas cifradas solo del jefe; acuerdos) y retroalimentación continua con solicitudes (`desempeno/continuo.py`): la ven quien la da y quien la recibe, y el jefe inmediato solo si se autoriza (aparece en el detalle de la evaluación). Permisos nuevos `cultura:participar` (colaborador y líder), `cultura:gestionar`, `comunicados:gestionar`. Todo llega a «Mis pendientes» (comunicados por confirmar, solicitudes de retroalimentación, acuerdos y acciones vencidas)
- [x] Etapa 2D, parte 1 — asistencia y analítica (migración 0015): puntos de marcación con QR rotativo (HMAC, 2 min, secreto propio) y geocerca opcional; marcas de entrada/salida por QR, GPS (solo se guarda el punto y la distancia, nunca las coordenadas) o manual con motivo por quien tiene `horas:registrar`; el tipo se deduce de la última marca; jornadas armadas con `reglas_legales/asistencia.py` (turno nocturno = día de la entrada; jornada ordinaria diaria = horas semanales del contrato ÷ 5 o 6 días); la aprobación del jefe (nunca la propia) genera `registro_horas` con `tiempos.registrar_horas_sin_confirmar` en una transacción: tramos ordinarios solo si tienen recargo y horas extra solo si se autorizan, con los topes legales; «Mis pendientes» avisa desde 15 min de más (margen de práctica). Tablero `/analitica/tablero` (módulo `analitica`, sin tablas; fórmulas en `reglas_legales/indicadores.py`): planta y composición, IR, IA (incapacidades, licencias no remuneradas, ausencias y suspensiones ÷ horas programadas), cumplimiento de formación, clima con k, asistencia y tendencia de 12 meses. Permisos nuevos `asistencia:marcar` (colaborador y líder) y `asistencia:gestionar`
- [x] Etapa 2D, parte 2 — selección (ATS, migración 0016, esquema `seleccion`; la tabla de candidatos es `candidato_empleo` porque `comites.candidato` ya existe): vacantes con código público, responsable que entrevista y embudo fijo (recibida → preselección → entrevista → pruebas → oferta → contratada; descartada con motivo; retirada); portal público `/empleos` sin sesión con autorización de datos obligatoria contra la política vigente, hoja de vida solo PDF (5 MB) cifrada con `almacenamiento` y campo trampa anti-robots; documento, correo, celular y notas cifrados; «convertir en colaborador» crea ficha + contrato (`contratos.crear_sin_confirmar`, validación y onboarding) + la hoja de vida como documento HV del expediente, en una transacción, y marca la vacante cubierta al llenar los cupos; supresión a solicitud del candidato y depuración diaria en el worker al vencer `seleccion_retencion_meses` (política de la empresa, 6 por defecto; 24 si autorizó futuras vacantes). Permisos `seleccion:gestionar` y `seleccion:evaluar` (líder: solo las vacantes donde es responsable; califica, no mueve el embudo). Bandeja: postulaciones nuevas (gestión) y candidatos para entrevistar (responsable); límite de `PORTAL_MAX_POSTULACIONES_IP_HORA` postulaciones por hora y por IP contado en la BD (`postulacion.ip_hash`, HMAC, migración 0017; 429 + `Retry-After`); requiere `--proxy-headers` y `FORWARDED_ALLOW_IPS` detrás de un proxy
- [x] Plantillas de Word (migración 0018, `documentos/generacion.py`): contratos y otrosíes llenados desde un .docx con campos `{{campo}}` (`core/plantilla_word.py`: reemplazo literal, sin expresiones; rechaza macros y contenido vinculado). Catálogo de campos en `CAMPOS`; los libres empiezan por `otro_` y admiten valor fijo por plantilla. Volver a subir el mismo nombre crea otra versión. Los datos registrados no se cambian al generar, solo se completan los que faltan. El contrato usa las condiciones originales (se deshacen los otrosíes) y cada otrosí las que dejó. Borrador → «Pasar al expediente» (PDF tipo CTR/OSI) → firma. Lote de hasta 30. El PDF requiere LibreOffice (`LIBREOFFICE_RUTA`; incluido en el Dockerfile); sin él se sube el PDF a mano. Permiso `contratos:gestionar` (empresa)
- [x] Todo el diseño de la Fase 1 está implementado. Antes de producción: validar con asesoría jurídica los parámetros marcados «verificar» y cargar el SMLMV oficial de cada año
