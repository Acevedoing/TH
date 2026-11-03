# Fase 1 — Arquitectura y Modelo de Datos
## Plataforma HRIS de Gestión del Talento Humano (Colombia)

> Versión 0.1 · 2026-11-03 · Estado: propuesta para revisión

---

## 0. Decisiones de arquitectura (resumen)

| # | Decisión | Justificación |
|---|----------|---------------|
| D1 | **Monolito modular** en un **monorepo** (`backend/` + `frontend/`) | 6 módulos muy acoplados por el expediente del colaborador. Microservicios añadirían costo operativo sin beneficio a esta escala. Los módulos se separan por carpeta, esquema de BD y contratos internos; se pueden extraer más adelante. |
| D2 | **Motor de reglas legales parametrizado por vigencia** (tabla `param.parametro_legal`) | La Ley 2466 de 2025 y la Ley 2101 de 2021 imponen cambios **escalonados** (jornada 44→42 h, recargo dominical 80→90→100 %). Ningún valor legal se escribe en el código: se consulta "el valor vigente a la fecha X". Así se recalculan periodos pasados correctamente y una nueva norma es un `INSERT`, no un despliegue. |
| D3 | **PostgreSQL** con un esquema por módulo | Esquemas separados (`personal`, `contratos`, `tiempos`, …) dan límites claros, permisos a nivel de esquema y facilitan el anonimato real de encuestas (esquema `encuesta_anon` sin ninguna FK hacia personas). JSONB para definiciones de encuestas; `pgcrypto`; Row-Level Security disponible. |
| D4 | **Borrado lógico + auditoría por triggers** | Columnas `deleted_at/deleted_by` en todas las tablas de negocio y una tabla `auditoria.cambio` alimentada por trigger genérico (valor anterior/nuevo en JSONB). Los registros de SST deben conservarse mínimo 20 años (Decreto 1072, art. 2.2.4.6.13), así que nada se borra físicamente. |
| D5 | **Cifrado de datos sensibles a nivel de aplicación** (AES-256-GCM, llave fuera de la BD) | Ley 1581 art. 5: salud, discapacidad, biometría (firmas), orientación sindical, etc. Se cifran columna a columna; un volcado de la BD no expone esos datos. Ver permiso solo con `datos_sensibles:leer`, y cada lectura queda auditada. |
| D6 | **Archivos fuera de la BD** (MinIO/S3 o volumen local), metadatos en `documento.archivo` | Hojas de vida, soportes, actas y certificados. Hash SHA-256 para integridad y verificación. |
| D7 | **Worker de tareas programadas** (alertas, semáforos, encuestas de 30/90 días) | Proceso separado del API (ARQ + Redis, o APScheduler si se quiere menos infraestructura). |
| D8 | **Sin transmisión a DIAN / PILA** | Se genera un consolidado de novedades (Excel/CSV/JSON) con layout configurable por software contable. |

### Diagrama de contexto

```
┌──────────────────────────┐      HTTPS/JSON       ┌───────────────────────────────────────┐
│  Frontend SPA            │ ───────────────────▶  │  API (monolito modular)               │
│  React + Vite + TS       │   JWT (access 15 min  │  ├─ auth / RBAC / auditoría           │
│  Tailwind + shadcn/ui    │   + refresh rotativo) │  ├─ módulos 1..6                      │
│  TanStack Query/Table    │                       │  └─ motor de reglas legales (puro)    │
└──────────────────────────┘                       └──────┬───────────────┬────────────────┘
        ▲  QR asistencia (vista móvil pública,            │               │
        │  token firmado por sesión)                       ▼               ▼
                                                   ┌──────────────┐  ┌──────────────┐
                                                   │ PostgreSQL   │  │ MinIO / S3   │
                                                   │ (esquemas)   │  │ (archivos)   │
                                                   └──────▲───────┘  └──────────────┘
                                                          │
                                                   ┌──────┴───────┐   ┌───────────┐
                                                   │ Worker       │──▶│ SMTP/Email│
                                                   │ (alertas,    │   └───────────┘
                                                   │  PDF, cron)  │
                                                   └──────────────┘
```

---

## 1. Estructura del repositorio (opción FastAPI + PostgreSQL)

```
talento-humano/
├── CLAUDE.md                     # Reglas de negocio y legales (Fase 2)
├── docker-compose.yml            # postgres, redis, minio, api, worker, frontend
├── .env.example
├── docs/
│   ├── fase-1-arquitectura-y-modelo-de-datos.md
│   ├── normativa/                # Fichas de cada norma aplicada y su vigencia
│   └── adr/                      # Architecture Decision Records
├── backend/
│   ├── pyproject.toml            # uv / poetry; ruff, mypy, pytest
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                 # config, db (SQLAlchemy 2.0 async), security (JWT,
│   │   │                         # hashing argon2), crypto (AES-GCM), rbac, audit, storage
│   │   ├── shared/               # Base models (mixins auditoría/soft delete), paginación,
│   │   │                         # errores, exportadores (xlsx/csv/json), pdf, qr
│   │   ├── reglas_legales/       # Motor PURO (sin BD): jornada, recargos, extras,
│   │   │                         # incapacidades, vacaciones, festivos, contratos fijos,
│   │   │                         # cuotas SENA/discapacidad, dotación. 100 % testeado.
│   │   ├── modules/
│   │   │   ├── seguridad/        # usuarios, roles, permisos, sesiones
│   │   │   ├── organizacion/     # empresa, sedes, áreas, centros de costo, cargos
│   │   │   ├── personal/         # expediente, afiliaciones, habeas data
│   │   │   ├── contratos/
│   │   │   ├── tiempos/          # jornada, novedades, vacaciones, incapacidades, prenómina
│   │   │   ├── formacion/
│   │   │   ├── bienestar/
│   │   │   ├── comites/
│   │   │   ├── encuestas/
│   │   │   ├── ciclo_vida/       # onboarding, offboarding, paz y salvo
│   │   │   ├── analitica/        # rotación, ausentismo, fuga de talento
│   │   │   ├── sst/              # exámenes, restricciones, dotación, EPP
│   │   │   └── desempeno/
│   │   │   # cada módulo: models.py · schemas.py · repository.py · service.py · router.py
│   │   └── worker/               # tareas programadas
│   └── tests/
│       ├── reglas_legales/       # casos con valores de la norma (fechas de corte)
│       └── modules/
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── app/                  # router, layout, providers, guardas por permiso
        ├── components/ui/        # shadcn/ui
        ├── components/shared/    # DataTable densa, Semáforo, FirmaCanvas, FileUpload
        ├── features/<modulo>/    # páginas, hooks, api, schemas zod por módulo
        ├── lib/                  # cliente API (generado desde OpenAPI), auth, formato COP/fechas
        └── public-pages/         # asistencia por QR, verificación de certificados
```

Arquitectura interna de cada módulo (limpia y pragmática):
`router` (HTTP, Pydantic) → `service` (reglas de negocio, transacción, permisos) → `repository` (SQLAlchemy) ; el `service` llama al `reglas_legales` para cualquier cálculo normativo.

---

## 2. Roles y permisos (RBAC)

Roles base (configurables; el permiso es la unidad real de control):

| Rol | Alcance típico |
|-----|----------------|
| `ADMIN_TH` | Todo el módulo de personas, contratos, novedades, parámetros legales. |
| `GERENCIA` | Lectura de tableros, aprobación de alto nivel, analítica de rotación. Sin datos sensibles por defecto. |
| `HSEQ_SST` | Exámenes médicos (concepto de aptitud), restricciones, EPP, COPASST, batería psicosocial, certificaciones críticas. |
| `LIDER_PROCESO` | Solo su equipo (`alcance = equipo`): aprueba vacaciones/permisos, evalúa desempeño, paz y salvo de su área. |
| `COLABORADOR` | Autoservicio: su expediente, solicitudes, capacitaciones, encuestas, firma de entregas. |
| `COMITE_CONVIVENCIA` | Acceso exclusivo a casos de convivencia (ni siquiera ADMIN_TH los ve por defecto). |

Permiso = `recurso:accion` (+ alcance `propio | equipo | area | sede | empresa`).
Ej.: `vacaciones:aprobar@equipo`, `datos_sensibles:leer@empresa`, `encuesta_resultado:ver@empresa`.

---

## 3. Convenciones del modelo de datos

- **PK**: `id UUID` (v7, ordenable en el tiempo) en todas las tablas.
- **Mixin de auditoría** (en todas las tablas de negocio):
  `created_at timestamptz, created_by uuid, updated_at, updated_by, deleted_at, deleted_by, version int` (bloqueo optimista).
- **Multiempresa**: `empresa_id` en tablas raíz (permite varias razones sociales / NIT).
- **Catálogos** en `catalogo.*` (EPS, AFP, ARL, CCF, fondos de cesantías, tipos de documento, municipios DANE, CIIU, causales de retiro…). Códigos oficiales cuando existan.
- **Campos cifrados**: sufijo `_enc bytea` (+ `_hash` cuando se necesita búsqueda exacta, p. ej. número de documento).
- **Dinero**: `numeric(14,2)` en COP. **Horas**: `numeric(6,2)`. **Fechas legales**: `date` (sin hora) para evitar errores de zona; zona horaria del sistema `America/Bogota`.
- **Enumeraciones** como tipos `ENUM` de PostgreSQL solo si son normativas y estables; si el negocio puede ampliarlas, tabla catálogo.

---

## 4. Esquema de base de datos por módulo

### 4.0 Transversales

**`param` – parámetros legales con vigencia (núcleo de D2)**

| Tabla | Columnas clave | Notas |
|---|---|---|
| `param.parametro_legal` | `codigo`, `valor numeric`, `valor_texto`, `unidad`, `vigente_desde date`, `vigente_hasta date null`, `norma_fuente`, `observacion` | `UNIQUE(codigo, vigente_desde)`. Restricción de exclusión para que las vigencias no se solapen. |
| `param.festivo` | `fecha`, `nombre`, `tipo (fijo/emiliani/pascua)` | Generado por año (Ley 51 de 1983) y editable. |
| `param.smlmv` | `anio`, `valor`, `auxilio_transporte`, `decreto` | Base para dotación (≤ 2 SMLMV), aprendices, auxilios. |

Valores semilla (a validar con asesoría jurídica antes de producción):

| Código | Valor | Desde | Fuente |
|---|---|---|---|
| `JORNADA_MAX_SEMANAL_H` | 44 | 2025-07-15 | Ley 2101/2021 |
| `JORNADA_MAX_SEMANAL_H` | 42 | 2026-07-15 | Ley 2101/2021 |
| `HORA_INICIO_NOCTURNO` | 19:00 | 2025-12-25 | Ley 2466/2025 |
| `HORA_FIN_NOCTURNO` | 06:00 | — | CST art. 160 |
| `RECARGO_NOCTURNO` | 0.35 | — | CST art. 168 |
| `RECARGO_DOMINICAL_FESTIVO` | 0.80 | 2025-07-01 | Ley 2466/2025 |
| `RECARGO_DOMINICAL_FESTIVO` | 0.90 | 2026-07-01 | Ley 2466/2025 |
| `RECARGO_DOMINICAL_FESTIVO` | 1.00 | 2027-07-01 | Ley 2466/2025 |
| `HE_DIURNA` / `HE_NOCTURNA` | 0.25 / 0.75 | — | CST art. 168 |
| `HE_MAX_DIARIAS` / `HE_MAX_SEMANALES` | 2 / 12 | — | CST art. 22 Ley 50/1990 mod. Ley 1846/2017 |
| `VACACIONES_DIAS_HABILES_ANIO` | 15 | — | CST art. 186 |
| `PREAVISO_FIJO_DIAS` | 30 | — | CST art. 46 |
| `CONTRATO_FIJO_MAX_ANIOS` | 4 | 2025-06-25 | Ley 2466/2025 |
| `INCAP_COMUN_DIAS_EMPLEADOR` | 2 | — | Decreto 1049/1999, Ley 1122 |
| `LICENCIA_MATERNIDAD_SEMANAS` | 18 | — | Ley 1822/2017 |
| `LICENCIA_LUTO_DIAS_HABILES` | 5 | — | Ley 1280/2009 |
| `CUOTA_SENA_TRABAJADORES_POR_APRENDIZ` | 20 | — | Ley 789/2002 art. 33 |

> ⚠️ El prompt menciona el **Decreto 223 de 2026** para aprendizaje/prácticas. No puedo verificar su texto desde aquí: lo dejo como `norma_fuente` configurable y las reglas de aprendices se parametrizan para ajustarlas cuando lo validemos. Lo mismo aplica a cualquier resolución reglamentaria posterior a mi información (p. ej. reglamentación vigente de comités de convivencia y de evaluaciones médicas ocupacionales): el diseño no depende de su número, sí de los parámetros.

**`seguridad`**

| Tabla | Columnas clave |
|---|---|
| `usuario` | `email`, `password_hash (argon2id)`, `colaborador_id null`, `activo`, `mfa_secret_enc`, `ultimo_acceso`, `bloqueado_hasta` |
| `rol` / `permiso` / `rol_permiso` / `usuario_rol` | `usuario_rol` incluye `alcance` y `alcance_ref_id` (sede/área) |
| `refresh_token` | `usuario_id`, `token_hash`, `familia`, `expira`, `revocado_at` (rotación con detección de reuso) |

**`auditoria`**

| Tabla | Columnas clave |
|---|---|
| `cambio` | `tabla`, `registro_id`, `operacion (I/U/D)`, `antes jsonb`, `despues jsonb`, `usuario_id`, `ip`, `ocurrido_at` — **campos cifrados se registran enmascarados** |
| `acceso_sensible` | Quién leyó qué dato sensible, cuándo y con qué finalidad (Ley 1581, principio de acceso restringido) |

**`documento`**

| Tabla | Columnas clave |
|---|---|
| `archivo` | `entidad`, `entidad_id`, `tipo_documento_id`, `nombre`, `mime`, `tamano`, `sha256`, `ruta_storage`, `es_sensible`, `vence_el date null` |
| `firma` | `firmante_colaborador_id`, `entidad`, `entidad_id`, `imagen_enc`, `hash_documento`, `ip`, `user_agent`, `geo null`, `firmado_at` — evidencia de firma electrónica simple (Ley 527/1999, Decreto 2364/2012) |

### 4.1 Organización

| Tabla | Columnas clave |
|---|---|
| `organizacion.empresa` | `nit`, `dv`, `razon_social`, `ciiu`, `clase_riesgo_arl_principal`, `arl_id` |
| `organizacion.sede` | `empresa_id`, `nombre`, `municipio_dane`, `direccion` |
| `organizacion.area` | `empresa_id`, `nombre`, `padre_id` (jerarquía), `lider_colaborador_id` |
| `organizacion.centro_costo` | `codigo`, `nombre` (el código que usa contabilidad) |
| `organizacion.cargo` | `nombre`, `nivel`, `area_id`, `nivel_riesgo_arl (I–V)`, `requiere_dotacion`, `es_critico`, `perfil jsonb` (competencias, formación, experiencia) |
| `organizacion.profesiograma` | `cargo_id`, `examen_tipo_id`, `momento (ingreso/periodico/egreso/post_incapacidad)`, `periodicidad_meses`, `enfasis` |

### 4.2 Módulo 1 — Personal, contratación y cumplimiento

**`personal`**

| Tabla | Columnas clave | Observaciones legales |
|---|---|---|
| `colaborador` | `empresa_id`, `tipo_documento`, `numero_documento_enc`, `numero_documento_hash`, `nombres`, `apellidos`, `fecha_nacimiento`, `sexo`, `identidad_genero null`, `estado_civil`, `email_corporativo`, `email_personal_enc`, `celular_enc`, `direccion_enc`, `municipio_dane`, `estado (aspirante/activo/retirado)`, `fecha_ingreso_empresa` | El documento se busca por hash, nunca en texto plano. |
| `colaborador_sensible` | `colaborador_id (1:1)`, `grupo_sanguineo_enc`, `discapacidad_enc`, `tipo_discapacidad_enc`, `certificado_discapacidad_archivo_id`, `etnia_enc`, `victima_conflicto_enc` | Tabla separada: permisos y cifrado independientes. Alimenta la cuota de inclusión. |
| `contacto_emergencia` | `nombre`, `parentesco`, `telefono_enc` | |
| `beneficiario` / `familiar` | `parentesco`, `fecha_nacimiento`, `es_beneficiario_ccf`, `es_beneficiario_eps` | Bienestar familiar / CCF. |
| `formacion_academica` | `nivel`, `titulo`, `institucion`, `fecha_grado`, `tarjeta_profesional`, `archivo_id` | |
| `experiencia_laboral` | `empresa`, `cargo`, `desde`, `hasta`, `archivo_id` | |
| `antecedente` | `tipo (procuraduria/contraloria/policia/rnmc/referencias)`, `fecha_consulta`, `resultado`, `archivo_id` | |
| `afiliacion` | `colaborador_id`, `tipo (EPS/AFP/ARL/CCF/CESANTIAS)`, `entidad_id`, `fecha_afiliacion`, `fecha_retiro`, `nivel_riesgo_arl null`, `archivo_id` | `nivel_riesgo_arl` en I–V solo para ARL. Histórico completo; una vigente por tipo (índice parcial). |
| `autorizacion_datos` | `colaborador_id`, `version_politica_id`, `finalidades jsonb`, `incluye_sensibles bool`, `canal (web/fisico)`, `firma_id`, `otorgada_at`, `revocada_at`, `ip` | **Ley 1581 + Decreto 1377/2013**: prueba de la autorización previa, expresa e informada. Ningún dato sensible se guarda sin una autorización vigente que lo incluya. |
| `politica_datos_version` | `version`, `texto`, `vigente_desde`, `hash` | Cada cambio de política exige nueva autorización. |

**`contratos`**

| Tabla | Columnas clave |
|---|---|
| `contrato` | `colaborador_id`, `numero`, `tipo` (enum abajo), `cargo_id`, `area_id`, `sede_id`, `centro_costo_id`, `jefe_inmediato_id`, `fecha_inicio`, `fecha_fin_pactada null`, `descripcion_obra null`, `salario numeric`, `tipo_salario (ordinario/integral)`, `jornada (completa/parcial/flexible)`, `horas_semanales`, `modalidad (presencial/remoto/teletrabajo/trabajo_en_casa/hibrido)`, `periodo_prueba_dias`, `estado (borrador/vigente/terminado)`, `contrato_padre_id null`, `archivo_firmado_id` |
| `contrato_prorroga` | `contrato_id`, `numero_prorroga`, `fecha_inicio`, `fecha_fin`, `preaviso_enviado_at`, `decision (prorroga/no_prorroga)` |
| `otrosi` | `contrato_id`, `tipo_cambio (salario/cargo/jornada/modalidad/sede)`, `valor_anterior jsonb`, `valor_nuevo jsonb`, `vigente_desde`, `archivo_id` |
| `terminacion` | `contrato_id`, `fecha`, `causal_id`, `clasificacion (voluntaria/involuntaria)`, `justa_causa bool null`, `preaviso_dias`, `observaciones`, `carta_archivo_id` |
| `aprendizaje_detalle` | `contrato_id`, `tipo (SENA/practicante_universitario/otro)`, `institucion`, `programa`, `fase (lectiva/practica)`, `fecha_inicio_fase`, `apoyo_sostenimiento`, `monetizada bool` |
| `cuota_regulada_snapshot` | `empresa_id`, `periodo (yyyy-mm)`, `total_trabajadores`, `aprendices_requeridos`, `aprendices_actuales`, `discapacidad_requerida`, `discapacidad_actual` |

Tipo de contrato (`contrato.tipo`): `INDEFINIDO` (regla general Ley 2466), `FIJO`, `OBRA_LABOR`, `APRENDIZAJE`, `PRACTICA_LABORAL`, `OCASIONAL`.

Reglas en el motor (`reglas_legales/contratos.py`):
- **Fijo**: alerta de preaviso a `fecha_fin − 30 días` (y recordatorios a −45/−35); validación de que la suma de duración inicial + prórrogas **no supere 4 años**; si se excede o no hay preaviso → se marca "prorrogado automáticamente" y, al superar el tope, se propone conversión a indefinido.
- **Obra o labor**: `descripcion_obra` obligatoria y detallada.
- **Aprendizaje**: no se permite prórroga; se valida la fase y el apoyo de sostenimiento contra SMLMV vigente.
- **Cuota SENA**: 1 aprendiz por cada 20 trabajadores + 1 por fracción ≥ 10 (empresas de 15–20 trabajadores: 1); snapshot mensual.
- **Cuota discapacidad**: parametrizada (`CUOTA_DISCAPACIDAD_POR_100`, `CUOTA_DISCAPACIDAD_UMBRAL`) para validarla con la norma aplicable.

**`tiempos`**

| Tabla | Columnas clave |
|---|---|
| `turno` | `nombre`, `hora_inicio`, `hora_fin`, `dias_semana int[]`, `descanso_min`, `horas_semanales_calc` (validado contra jornada máxima vigente) |
| `asignacion_turno` | `colaborador_id`, `turno_id`, `desde`, `hasta` |
| `marcacion` (opcional) | `colaborador_id`, `entrada`, `salida`, `origen (reloj/manual/app)` |
| `registro_horas` | `colaborador_id`, `fecha`, `hora_inicio`, `hora_fin`, `tipo (ordinaria/extra)`, `autorizado_por`, `estado` |
| `registro_horas_calculo` | `registro_id`, `h_ord_diurna`, `h_ord_nocturna`, `h_dom_diurna`, `h_dom_nocturna`, `he_diurna`, `he_nocturna`, `he_dom_diurna`, `he_dom_nocturna`, `parametros_aplicados jsonb` (trazabilidad: qué porcentajes y qué vigencia se usaron) |
| `tipo_novedad` | `codigo`, `nombre`, `categoria (licencia_remunerada/licencia_no_remunerada/permiso/incapacidad/vacaciones/suspension/ausencia_injustificada)`, `remunerada`, `dias_habiles_o_calendario`, `dias_max`, `requiere_soporte`, `norma`, `codigo_exportacion` |
| `solicitud_novedad` | `colaborador_id`, `tipo_novedad_id`, `fecha_inicio`, `fecha_fin`, `horas null`, `dias_calc`, `motivo`, `estado (borrador/pendiente/aprobada/rechazada/anulada)`, `archivo_soporte_id` |
| `aprobacion` | `entidad`, `entidad_id`, `nivel`, `aprobador_id`, `decision`, `comentario`, `decidido_at` (genérica, reutilizada por vacaciones, paz y salvo, etc.) |
| `vacaciones_periodo` | `colaborador_id`, `periodo_desde`, `periodo_hasta`, `dias_causados`, `dias_disfrutados`, `dias_compensados`, `dias_pendientes` |
| `vacaciones_disfrute` | `solicitud_id`, `periodo_id`, `dias_habiles`, `fecha_reintegro` (calculada con festivos) |
| `incapacidad` | `colaborador_id`, `origen (comun/laboral)`, `tipo (enfermedad_general/accidente_trabajo/enfermedad_laboral/maternidad/paternidad)`, `es_prorroga`, `incapacidad_inicial_id`, `fecha_inicio`, `fecha_fin`, `dias`, `diagnostico_cie10_enc`, `entidad_responsable_id`, `numero_radicado`, `estado_cobro (pendiente/radicada/pagada/rechazada)`, `valor_reconocido` |
| `incapacidad_distribucion` | `incapacidad_id`, `pagador (empleador/EPS/ARL/AFP)`, `dia_desde`, `dia_hasta`, `porcentaje`, `valor_estimado` |
| `prenomina_corte` | `empresa_id`, `periodo_desde`, `periodo_hasta`, `estado (abierto/cerrado/exportado)`, `cerrado_por`, `cerrado_at` |
| `prenomina_item` | `corte_id`, `colaborador_id`, `concepto`, `cantidad`, `unidad`, `valor_base null`, `origen_entidad`, `origen_id` |
| `exportacion` | `corte_id`, `formato (xlsx/csv/json)`, `layout_id`, `archivo_id`, `generado_at` |
| `layout_exportacion` | `nombre (ej. Siigo, World Office, Helisa)`, `mapeo jsonb` |

Distribución de incapacidad (motor `reglas_legales/incapacidades.py`, parametrizado):
- **Origen común**: días 1–2 empleador; día 3–180 EPS (66,67 %, nunca por debajo del SMLMV diario); 181–540 AFP; prórrogas acumulan el conteo.
- **Origen laboral**: ARL 100 % desde el día siguiente al evento (el día del evento lo paga el empleador).
- Maternidad/paternidad: EPS 100 %.

### 4.3 Módulo 2 — Formación y matriz de cumplimiento

**`formacion`**

| Tabla | Columnas clave |
|---|---|
| `curso` | `codigo`, `nombre`, `categoria (induccion/reinduccion/tecnica/blanda/sst/pesv/certificacion_critica)`, `modalidad`, `horas`, `vigencia_meses null`, `es_certificacion_critica`, `requiere_proveedor_autorizado`, `evaluacion_id null` |
| `matriz_requisito` | `curso_id`, `cargo_id null`, `rol_sst null` (brigadista, COPASST, conductor…), `obligatorio`, `plazo_dias_desde_ingreso`, `recurrencia_meses` |
| `sesion` | `curso_id`, `fecha_inicio`, `fecha_fin`, `lugar_o_url`, `facilitador`, `cupo`, `qr_token_hash`, `qr_expira_at`, `estado` |
| `convocatoria` | `sesion_id`, `colaborador_id`, `estado (convocado/confirmado/asistio/no_asistio)` |
| `asistencia` | `sesion_id`, `colaborador_id`, `registrada_at`, `metodo (qr/manual)`, `firma_id`, `ip`, `geo null` |
| `evaluacion` / `pregunta_eval` / `opcion_eval` | Pre-test / post-test, puntaje mínimo |
| `intento_evaluacion` | `evaluacion_id`, `colaborador_id`, `sesion_id`, `momento (pre/post)`, `puntaje`, `aprobado`, `respuestas jsonb` |
| `certificado` | `colaborador_id`, `curso_id`, `sesion_id null`, `codigo_verificacion` (corto, único, no secuencial), `emitido_at`, `vence_el null`, `archivo_id`, `origen (interno/externo)`, `emisor_externo` |
| `cumplimiento_vw` (vista materializada) | Por colaborador × requisito: `estado (cumple/por_vencer/vencido/pendiente)`, `vence_el`, `dias_restantes` → semáforo |

QR de asistencia: el QR contiene una URL con un **token firmado (HMAC) de vida corta**, rotable cada N minutos en la pantalla del facilitador para evitar que se comparta por WhatsApp. El colaborador se autentica (o ingresa documento + validación) y firma en pantalla.

Semáforo (parametrizable): verde > 60 días, amarillo 1–60 días, rojo vencido / sin certificado. Las licencias de conducción y certificaciones externas (alturas, espacios confinados, primeros auxilios) se registran como `certificado.origen = externo` con su soporte.

### 4.4 Módulo 3 — Bienestar, beneficios y comités

**`bienestar`**

| Tabla | Columnas clave |
|---|---|
| `plan_anual` | `empresa_id`, `anio`, `presupuesto_total`, `estado` |
| `actividad` | `plan_id`, `nombre`, `tipo (recreativa/cultural/salud/integracion_familiar/deportiva)`, `aliado (CCF/otro)`, `fecha_programada`, `presupuesto`, `costo_real`, `estado`, `incluye_familia` |
| `actividad_asistencia` | `actividad_id`, `colaborador_id`, `acompanantes int` |
| `actividad_satisfaccion` | Se resuelve con el **motor de encuestas** (encuesta corta vinculada a la actividad) |
| `beneficio` | `nombre`, `tipo (salario_emocional/reconocimiento/dia_libre/auxilio_extralegal/auxilio_conectividad)`, `constituye_salario bool`, `valor`, `reglas jsonb` |
| `beneficio_otorgado` | `beneficio_id`, `colaborador_id`, `fecha`, `valor`, `motivo`, `genera_novedad_prenomina bool` |

> El auxilio de conectividad aplica a trabajo en casa/teletrabajo (Ley 2088/2021, Ley 2121/2021) y se marca como concepto exportable en prenómina. `constituye_salario` es explícito porque cambia la base de liquidación (CST art. 128).

**`comites`**

| Tabla | Columnas clave |
|---|---|
| `comite` | `tipo (COPASST/VIGIA_SST/CONVIVENCIA/BRIGADA/OTRO)`, `empresa_id`, `periodo_desde`, `periodo_hasta` (vigencia de 2 años) |
| `eleccion` | `comite_id`, `fecha_convocatoria`, `fecha_votacion`, `acta_archivo_id`, `estado` |
| `candidato` / `voto_eleccion` | Voto secreto: misma técnica de separación participación/contenido del módulo 4 |
| `miembro` | `comite_id`, `colaborador_id`, `representacion (empleador/trabajadores)`, `calidad (principal/suplente)`, `cargo_comite (presidente/secretario)` |
| `reunion` | `comite_id`, `fecha`, `tipo (ordinaria/extraordinaria)`, `quorum_ok`, `acta_archivo_id` |
| `compromiso` | `reunion_id`, `descripcion`, `responsable_id`, `fecha_compromiso`, `estado`, `evidencia_archivo_id` |
| `caso_convivencia` | `comite_id`, `radicado`, `fecha_recepcion`, `estado`, `descripcion_enc`, `partes_enc`, `confidencial = true` | 

Los casos de convivencia (Ley 1010 de 2006) quedan **cifrados** y visibles solo con el permiso `convivencia_caso:*`, que no tiene ni `ADMIN_TH` por defecto. La conformación mínima y periodicidad de reuniones se parametrizan según el número de trabajadores.

### 4.5 Módulo 4 — Motor de encuestas y anonimato garantizado

Separación física en **dos esquemas**:

```
 esquema encuesta  (identificado)          esquema encuesta_anon  (anónimo)
┌──────────────────────────────┐          ┌──────────────────────────────────┐
│ encuesta                     │◀─ id ────│ respuesta_anon                   │
│ seccion / pregunta / opcion  │          │  id (UUID aleatorio, v4)         │
│ aplicacion (lanzamiento)     │◀─ id ────│  aplicacion_id                   │
│ participacion                │          │  segmento jsonb (área, sede,     │
│  aplicacion_id, colaborador_id│  ✗ NO   │   rango antigüedad — agregado)   │
│  estado, completada_fecha    │  HAY FK  │  fecha (solo día, sin hora)      │
└──────────────────────────────┘          │ respuesta_item_anon              │
                                          │  respuesta_id, pregunta_id,      │
                                          │  valor_num, opcion_id, texto     │
                                          └──────────────────────────────────┘
```

| Tabla | Columnas clave |
|---|---|
| `encuesta.encuesta` | `nombre`, `tipo (clima/pulso/onboarding_30/onboarding_90/retiro/satisfaccion_evento/psicosocial_seguimiento/libre)`, `anonima bool`, `es_plantilla`, `definicion_version` |
| `encuesta.pregunta` | `seccion_id`, `tipo (likert5/likert7/seleccion_unica/seleccion_multiple/enps/abierta/escala)`, `texto`, `obligatoria`, `dimension` (p. ej. liderazgo, comunicación), `orden` |
| `encuesta.aplicacion` | `encuesta_id`, `desde`, `hasta`, `poblacion jsonb` (filtros), `umbral_minimo_reporte int default 5`, `estado` |
| `encuesta.participacion` | `aplicacion_id`, `colaborador_id`, `estado (pendiente/completada)`, `completada_fecha date` | 
| `encuesta.respuesta_identificada` | Solo para encuestas **no** anónimas (onboarding, retiro): `participacion_id`, `respuestas jsonb` |
| `encuesta_anon.respuesta_anon` / `respuesta_item_anon` | Ver diagrama |

Garantías técnicas de anonimato (no solo "de palabra"):
1. **Sin relación** entre `participacion` y `respuesta_anon`: ni FK, ni ID compartido, ni orden de inserción correlacionable (UUID v4 aleatorio, no v7).
2. **Sin marca de hora**: solo la fecha; además las respuestas se escriben en lotes desde una cola con orden aleatorio (el worker las inserta cada N respuestas o cada X horas), lo que impide cruzar "quién terminó a las 10:42" con "qué respuesta llegó a las 10:42".
3. **Segmentos agregados**: el segmento se guarda como rangos (antigüedad "1–3 años"), nunca como cargo único.
4. **Umbral k-anonimato**: la API no devuelve resultados de un segmento con menos de `umbral_minimo_reporte` respuestas (por defecto 5); las preguntas abiertas se muestran solo en el agregado total.
5. **Rol de BD separado**: el usuario de BD del módulo anónimo escribe en `encuesta_anon` sin poder leer `personal`; la auditoría de cambios **no** registra el contenido de `encuesta_anon`.
6. Los logs de la API no registran el cuerpo de las peticiones de respuesta.

Plantillas semilla: Clima organizacional, Pulso rápido, eNPS, Onboarding 30 y 90 días, Entrevista de retiro (identificada; sus causales alimentan la rotación voluntaria), Satisfacción de evento.

**Batería de riesgo psicosocial (Resolución 2764 de 2022)**: la plataforma **no aplica** los instrumentos (los aplica un psicólogo especialista con licencia en SST y los resultados individuales son reserva). Se registra el **seguimiento**:

| Tabla | Columnas clave |
|---|---|
| `sst.psicosocial_aplicacion` | `anio`, `proveedor`, `psicologo_licencia`, `fecha_aplicacion`, `poblacion_objetivo`, `evaluados`, `cobertura_pct`, `nivel_riesgo_general`, `informe_archivo_id (sensible)`, `proxima_aplicacion` (anual si riesgo alto, cada 2 años si medio/bajo) |
| `sst.psicosocial_resultado_agregado` | `aplicacion_id`, `dominio/dimension`, `area_id null`, `nivel_riesgo`, `n` (con umbral de reporte) |
| `sst.plan_intervencion` / `actividad_intervencion` | `responsable`, `fecha`, `estado`, `evidencia` |

### 4.6 Módulo 5 — Onboarding, offboarding y analítica de rotación

**`ciclo_vida`**

| Tabla | Columnas clave |
|---|---|
| `plantilla_checklist` | `tipo (onboarding/offboarding)`, `cargo_id null`, `nombre` |
| `plantilla_tarea` | `plantilla_id`, `nombre`, `area_responsable (TI/HSEQ/ALMACEN/CONTABILIDAD/JEFE/TH)`, `dias_desde_evento`, `obligatoria`, `requiere_evidencia`, `bloqueante` |
| `proceso` | `colaborador_id`, `contrato_id`, `tipo`, `fecha_evento`, `estado`, `porcentaje_avance` |
| `proceso_tarea` | `proceso_id`, `plantilla_tarea_id`, `responsable_id`, `vence_el`, `estado`, `completada_por`, `completada_at`, `evidencia_archivo_id`, `observacion` |
| `paz_salvo` | `proceso_id`, `area`, `aprobador_id`, `estado (pendiente/aprobado/con_pendientes)`, `pendientes jsonb`, `valor_descuento null`, `firmado_at` |
| `activo_asignado` | `colaborador_id`, `tipo (TI/herramienta/vehiculo/llave/tarjeta)`, `serial`, `entregado_at`, `devuelto_at`, `estado_devolucion` |
| `acceso_sistema` | `colaborador_id`, `sistema`, `usuario`, `otorgado_at`, `bloqueado_at` (el offboarding exige `bloqueado_at` antes de cerrar) |

Al crear un contrato se instancia automáticamente el onboarding (contrato, examen de ingreso, afiliaciones, dotación/EPP, activos TI, inducción) y se programan las encuestas de 30 y 90 días. Al registrar una terminación se instancia el offboarding, la orden de examen de egreso (el trabajador tiene 5 días hábiles para practicarlo) y la entrevista de retiro.

**`analitica`** (vistas materializadas recalculadas por el worker)

| Objeto | Definición |
|---|---|
| `mv_headcount_mensual` | Planta al inicio y fin de mes por área, centro de costo, cargo, sede, líder |
| `mv_rotacion_mensual` | **IR = retiros del periodo ÷ planta promedio ((inicio + fin)/2) × 100**, separado en voluntaria / involuntaria; anual = suma de retiros del año ÷ planta promedio anual |
| `mv_ausentismo` | **IA = horas de ausencia (incapacidades + permisos no remunerados + ausencias injustificadas) ÷ horas programadas × 100**; también frecuencia y severidad (insumo para indicadores SG-SST del Decreto 1072 / Res. 0312 de 2019) |
| `costo_rotacion_param` + `mv_costo_rotacion` | Costo estimado = (reclutamiento + formación inicial + curva de productividad + liquidación) por cargo, parametrizable |
| `alerta_fuga` | `colaborador_id`, `puntaje_riesgo`, `factores jsonb`, `generada_at`, `atendida_por`, `accion` |

Alerta de fuga de talento — puntaje ponderado y explicable (no "caja negra"):
- ausentismo de los últimos 90 días > percentil 75 del área;
- meses sin promoción/aumento > umbral;
- horas de formación de los últimos 12 meses < mínimo;
- evaluación de desempeño alta + sin plan de carrera;
- **resultados de encuestas solo a nivel de segmento** (área/sede con ≥ k respuestas). Por diseño, la plataforma **no puede** usar la respuesta anónima de una persona — y no debe hacerlo. Las encuestas identificadas (onboarding) sí pueden alimentar el puntaje individual, informándolo al colaborador en la autorización de datos.

### 4.7 Módulo 6 — SG-SST y desempeño

**`sst`**

| Tabla | Columnas clave |
|---|---|
| `examen_tipo` | `nombre (ocupacional, audiometría, visiometría, espirometría, alturas, psicosensométrico…)` |
| `orden_examen` | `colaborador_id`, `momento (ingreso/periodico/egreso/post_incapacidad/cambio_cargo)`, `ips`, `fecha_orden`, `fecha_programada`, `estado` |
| `resultado_examen` | `orden_id`, `fecha_realizacion`, `concepto_aptitud (apto/apto_con_restricciones/aplazado/no_apto)`, `recomendaciones_enc`, `certificado_archivo_id (sensible)`, `proximo_examen` |
| `restriccion_medica` | `colaborador_id`, `origen (examen/incapacidad/calificacion_pcl)`, `descripcion_enc`, `desde`, `hasta`, `seguimiento`, `reubicacion_cargo_id null` |

> El empleador recibe el **certificado de aptitud y las recomendaciones**, no la historia clínica, que es custodia de la IPS. El sistema no tiene campos para diagnósticos de la historia clínica (salvo el CIE-10 de la incapacidad, cifrado, necesario para el cobro).

| Tabla | Columnas clave |
|---|---|
| `dotacion_periodo` | `anio`, `entrega (1/2/3)`, `fecha_limite` (30-abr, 31-ago, 20-dic) |
| `dotacion_elegibilidad_vw` | Colaboradores con salario ≤ 2 SMLMV vigente y > 3 meses de antigüedad (CST art. 230) |
| `elemento` | `tipo (dotacion/EPP)`, `nombre`, `talla_requerida`, `vida_util_dias`, `norma_tecnica` |
| `elemento_por_cargo` | `cargo_id`, `elemento_id`, `cantidad` (matriz de EPP) |
| `entrega_elemento` | `colaborador_id`, `elemento_id`, `cantidad`, `talla`, `fecha`, `periodo_dotacion_id null`, `motivo (dotacion_ley/EPP_inicial/reposicion)`, `firma_id`, `proxima_reposicion` |

**`desempeno`**

| Tabla | Columnas clave |
|---|---|
| `ciclo` | `nombre`, `tipo (periodo_prueba/anual/semestral)`, `metodologia (90/180/360)`, `desde`, `hasta`, `pesos jsonb` (objetivos vs competencias) |
| `competencia` / `competencia_cargo` | Catálogo y nivel esperado por cargo |
| `objetivo` | `ciclo_id`, `colaborador_id`, `kpi`, `meta`, `peso`, `resultado`, `cumplimiento_pct` |
| `evaluacion` | `ciclo_id`, `evaluado_id`, `estado`, `puntaje_final`, `calibrado` |
| `evaluacion_evaluador` | `evaluacion_id`, `evaluador_id`, `relacion (auto/jefe/par/colaborador/cliente)`, `estado`, `completada_at` |
| `evaluacion_calificacion` | `evaluacion_evaluador_id`, `competencia_id`/`objetivo_id`, `puntaje`, `comentario` |
| `brecha` | `evaluacion_id`, `competencia_id`, `nivel_esperado`, `nivel_obtenido`, `curso_sugerido_id`, `plan_accion` → **genera convocatoria en Formación** |

El periodo de prueba se evalúa antes del vencimiento (máx. 2 meses o 1/5 del contrato a término fijo < 1 año); el worker alerta al líder a los −15 días.

---

## 5. Relaciones clave (núcleo)

```mermaid
erDiagram
  EMPRESA ||--o{ SEDE : tiene
  EMPRESA ||--o{ AREA : tiene
  AREA ||--o{ CARGO : agrupa
  CARGO ||--o{ PROFESIOGRAMA : define
  CARGO ||--o{ MATRIZ_REQUISITO : exige
  COLABORADOR ||--|| COLABORADOR_SENSIBLE : "1:1 cifrado"
  COLABORADOR ||--o{ AFILIACION : tiene
  COLABORADOR ||--o{ AUTORIZACION_DATOS : otorga
  COLABORADOR ||--o{ CONTRATO : suscribe
  CONTRATO }o--|| CARGO : para
  CONTRATO ||--o{ CONTRATO_PRORROGA : prorroga
  CONTRATO ||--o{ OTROSI : modifica
  CONTRATO ||--o| TERMINACION : termina
  COLABORADOR ||--o{ SOLICITUD_NOVEDAD : solicita
  COLABORADOR ||--o{ INCAPACIDAD : presenta
  COLABORADOR ||--o{ ASISTENCIA : registra
  COLABORADOR ||--o{ CERTIFICADO : obtiene
  COLABORADOR ||--o{ ORDEN_EXAMEN : recibe
  COLABORADOR ||--o{ ENTREGA_ELEMENTO : firma
  COLABORADOR ||--o{ PROCESO_CICLO_VIDA : "on/offboarding"
  COLABORADOR ||--o{ PARTICIPACION_ENCUESTA : "participa (sin enlace a respuesta)"
  COLABORADOR ||--o{ EVALUACION_DESEMPENO : es_evaluado
  EVALUACION_DESEMPENO ||--o{ BRECHA : detecta
  BRECHA }o--o| CURSO : sugiere
```

---

## 6. Diccionario de datos legal (campos críticos)

| Campo | Tabla | Tipo | Regla / validación | Norma |
|---|---|---|---|---|
| `tipo` | `contrato` | enum | Si no se especifica → `INDEFINIDO`. `FIJO` exige `fecha_fin_pactada`. | Ley 2466/2025; CST arts. 45–47 |
| `fecha_fin_pactada` + prórrogas | `contrato`, `contrato_prorroga` | date | Duración acumulada ≤ `CONTRATO_FIJO_MAX_ANIOS`; preaviso ≥ 30 días. | Ley 2466/2025; CST art. 46 |
| `descripcion_obra` | `contrato` | text | Obligatoria si `OBRA_LABOR`. | CST art. 45 |
| `periodo_prueba_dias` | `contrato` | int | ≤ 60; en fijo < 1 año ≤ 1/5 de la duración. | CST arts. 77–78 |
| `nivel_riesgo_arl` | `afiliacion`, `cargo` | smallint 1–5 | Obligatorio para ARL; el cargo sugiere el nivel. | Decreto 1072, Decreto 768/2022 |
| `horas_semanales` | `contrato`, `turno` | numeric | ≤ `JORNADA_MAX_SEMANAL_H` vigente a la fecha. | Ley 2101/2021 |
| `he_*` | `registro_horas_calculo` | numeric | Σ diaria ≤ 2; Σ semanal ≤ 12; bloquea el registro si excede. | Ley 1846/2017 |
| `h_*_nocturna` | `registro_horas_calculo` | numeric | Desde `HORA_INICIO_NOCTURNO` vigente hasta 06:00. | Ley 2466/2025 |
| `h_dom_*` | `registro_horas_calculo` | numeric | % según `RECARGO_DOMINICAL_FESTIVO` vigente a la fecha trabajada. | Ley 2466/2025 |
| `dias_habiles` | `vacaciones_disfrute` | int | Excluye domingos y festivos (sábado según jornada pactada). | CST art. 186 |
| `origen` | `incapacidad` | enum | Define pagador y % (motor de distribución). | Decreto 1072, Ley 1562/2012, Decreto 1427/2022 |
| `incluye_sensibles` | `autorizacion_datos` | bool | Requerido = true antes de guardar `colaborador_sensible` o firmas. | Ley 1581/2012, Decreto 1377/2013 |
| `salario` vs SMLMV | `contrato` | numeric | ≥ SMLMV vigente (proporcional en tiempo parcial); integral ≥ 13 SMLMV. | CST arts. 132, 145 |
| `elegible_dotacion` | vista | bool | Salario ≤ 2 SMLMV y antigüedad > 3 meses. | CST art. 230 |
| `concepto_aptitud` | `resultado_examen` | enum | Nunca se almacena la historia clínica. | Normativa de evaluaciones médicas ocupacionales |
| `codigo_verificacion` | `certificado` | varchar(12) | Único, aleatorio, validable en página pública sin exponer datos personales. | — |

---

## 7. Lo que aún debemos definir juntos

1. **Stack definitivo** (ver pregunta al final).
2. **¿Multiempresa real?** (varios NIT en la misma instancia) o una sola empresa con sedes. El modelo ya lo soporta; cambia la UI y los permisos.
3. **Reloj de marcación**: ¿existe un biométrico/reloj del que importar marcaciones, o las horas extras se reportan manualmente?
4. **Software contable/nómina destino** del consolidado (Siigo, World Office, Helisa, SAP…) para definir el primer layout de exportación.
5. **Autenticación**: usuarios locales con JWT, o SSO con Microsoft Entra ID / Google Workspace (recomendado si ya existe).
6. **Validación jurídica** de la tabla de parámetros semilla (sección 4.0), en especial el Decreto 223 de 2026 y la cuota de discapacidad.

## 8. Recomendación de stack

**Recomiendo FastAPI + PostgreSQL + React/Vite/TS/Tailwind/shadcn**, porque:
- Los esquemas separados, JSONB, restricciones de exclusión de vigencias, vistas materializadas y RLS de PostgreSQL encajan directamente con este diseño (anonimato, parámetros con vigencia, analítica).
- Python simplifica la generación de PDF (WeasyPrint), QR (segno), Excel (openpyxl) y la analítica (pandas para los tableros).
- El motor de reglas legales queda como funciones puras con Pydantic, fácil de probar caso por caso con fechas de corte.

**ASP.NET Core + SQL Server** es la mejor opción si la empresa ya tiene licencias Microsoft, un equipo .NET que vaya a mantenerlo o infraestructura Azure/Windows Server. El diseño se traslada casi igual (esquemas → schemas de SQL Server, JSONB → `nvarchar(max)` + `JSON`, exclusión de vigencias → triggers, cifrado → Always Encrypted).
