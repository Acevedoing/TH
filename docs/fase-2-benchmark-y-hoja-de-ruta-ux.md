# Fase 2 — Benchmark de herramientas de Talento Humano, funcionalidades y guía UX/UI

> Objetivo: comparar la plataforma con las herramientas de gestión humana de referencia (Colombia, Latinoamérica y globales), identificar brechas y buenas prácticas, y definir cómo debe evolucionar la experiencia de uso. Lo que las fuentes dicen de cada producto viene en buena parte de material comercial y reseñas: se toma como inspiración, no como especificación.

## 1. Herramientas analizadas

| Herramienta | Origen / foco | Fortaleza que la distingue | Qué tomamos |
|---|---|---|---|
| **Buk** | Chile, fuerte en Colombia | Suite integral para pymes y medianas: nómina electrónica con DIAN y PILA, selección, onboarding, asistencia, desempeño, capacitaciones, reconocimientos; flujos configurables y agentes de IA (Buk Studio, Buk AI) | Autoservicio completo del colaborador, flujos configurables, asistente de IA, integración con PILA/nómina |
| **Humand** | Argentina, LatAm | App móvil de experiencia del colaborador: muro de noticias, chat, reconocimientos ligados a valores con catálogo de canjes, encuestas, formularios, vacaciones, biblioteca | Comunicación interna, reconocimientos, enfoque móvil y "comunidad" |
| **Factorial** | España, LatAm | Ausencias y fichaje muy simples, calendario de equipo, documentos, autoservicio | Calendario de ausencias del equipo, control horario sencillo |
| **BambooHR** | EE. UU. | Simplicidad para pymes: ficha del empleado clara, onboarding con listas de tareas, eNPS, reportes fáciles | Ficha de persona limpia, informes sin fricción, primer uso guiado |
| **HiBob (Bob)** | Global, mediana empresa | Interfaz muy valorada, página de inicio personalizable, organigrama, muro social, analítica de personas y tableros | Inicio por rol, organigrama, perfil social, analítica |
| **Culture Amp / Lattice** | Global, desempeño y clima | Feedback continuo, 1:1, objetivos (OKR), encuestas con **planes de acción** sobre los resultados | Planes de acción post-encuesta, 1:1 y feedback continuo |
| **Workday / Rippling** | Global, gran empresa | Bandeja única de tareas con acciones en línea, constructor de flujos, permisos finos, integraciones y SSO | Bandeja de pendientes, automatizaciones, SSO |

## 2. Dónde ya somos fuertes (y conviene conservar como diferencial)

1. **Cumplimiento colombiano parametrizado con vigencias**: jornada 44→42 h, recargos dominicales escalonados, preaviso, tope de fijo, dotación, incapacidades por tramos, examen de egreso en días hábiles. La mayoría de herramientas generales lo resuelven con configuración manual; aquí cada valor tiene norma y vigencia.
2. **Anonimato real verificable** en encuestas y voto secreto en comités (sin vínculo persona–respuesta, sin hora, supresión k=5). Es más estricto que lo habitual en el mercado.
3. **Confidencialidad por diseño**: datos de salud y casos de convivencia cifrados, lectura con finalidad registrada, convivencia invisible incluso para Talento Humano.
4. **SST y comités profundos** (COPASST/vigía, convivencia, batería psicosocial, dotación de ley), que las suites generales cubren poco o vía aliados.
5. **Ciclo de vida conectado**: contrato → onboarding → encuestas 30/90 → offboarding → paz y salvo → examen de egreso → entrevista de retiro → analítica de rotación.

## 3. Brechas de funcionalidad (priorizadas)

Impacto: valor para usuarios y adopción. Esfuerzo: estimado relativo para este código (S, M, L).

| # | Funcionalidad | Inspiración | Impacto | Esfuerzo | Propuesta |
|---|---|---|---|---|---|
| 1 | **Bandeja única "Mis pendientes"** con aprobar/rechazar en línea | Workday, Buk | Muy alto | S | Reunir lo que hoy está disperso: aprobaciones de novedades, firmas, evaluaciones, encuestas, votaciones, paz y salvo, tareas de ingreso/retiro |
| 2 | **Inicio por rol** (colaborador, líder, Talento Humano, gerencia) | HiBob, BambooHR | Muy alto | M | Ver §5.1 |
| 3 | **Certificado laboral en autoservicio** (PDF con código verificable) | Buk, Humand | Muy alto en Colombia | S | Reutiliza el generador de PDF y la verificación pública de certificados de formación |
| 4 | **Calendario de ausencias del equipo** ("quién no está") | Factorial, BambooHR | Alto | S | Vacaciones, licencias e incapacidades (sin diagnóstico) por equipo y mes |
| 5 | **Organigrama y directorio de personas** | HiBob, Factorial, Humand | Alto | M | Ya existe `jefe_inmediato_id`; navegación por áreas y cargos con datos de contacto corporativos |
| 6 | **Carga masiva desde Excel** (colaboradores, contratos, afiliaciones) con validación previa | BambooHR, Buk | Alto para la puesta en marcha | M | Plantilla descargable, vista previa de errores por fila, importación atómica |
| 7 | **Configuración guiada del primer uso** (checklist del administrador) | BambooHR, HiBob | Alto para adopción | S | Empresa → sedes/áreas/cargos → SMLMV del año → política de datos → usuarios → plantillas |
| 8 | **Planes de acción sobre resultados de encuestas** | Culture Amp | Alto | S | Por dimensión con resultado bajo: responsable, acciones, fecha y seguimiento (respeta k=5) |
| 9 | **Reconocimientos (kudos) ligados a valores** | Humand, Lattice, Buk | Alto en clima | M | Muro de reconocimientos, valores de la empresa; canjes opcionales enlazados a Beneficios |
| 10 | **Comunicados con confirmación de lectura** y cumpleaños/aniversarios | Humand, HiBob | Medio-alto | M | Anuncios segmentados por área/sede, lectura obligatoria para políticas (se apoya en firmas) |
| 11 | **Control de asistencia / marcación** (QR o geolocalización) | Factorial, Buk | Medio-alto | M | Reutiliza el QR rotativo de formación; alimenta horas extra y recargos automáticamente |
| 12 | **1:1 y feedback continuo** entre ciclos de desempeño | Lattice, Culture Amp | Medio | M | Notas privadas del 1:1, acuerdos, feedback solicitado; alimenta la evaluación anual |
| 13 | **Analítica de personas unificada** (planta, rotación, ausentismo, costo, formación, clima) | HiBob | Medio-alto | M | El diseño de Fase 1 ya prevé `mv_ausentismo` y `alerta_fuga`; falta tablero común con filtros |
| 14 | **App móvil (PWA) del colaborador** | Humand, Buk | Alto | M | La interfaz ya es adaptable; faltan instalación, notificaciones push y vistas móviles prioritarias |
| 15 | **Asistente de IA** con límites claros | Buk AI | Medio | M-L | Preguntas sobre políticas y reglamento citando la fuente; resúmenes de comentarios abiertos solo sobre agregados con k≥5; redacción de cartas que revisa una persona |
| 16 | **Selección (ATS)**: vacantes, portal de empleo, embudo de candidatos | Buk, Factorial | Alto si contratan seguido | L | Termina en "convertir en colaborador" → contrato → onboarding (ya existe) |
| 17 | **Notificaciones por otros canales** (WhatsApp, Teams, correo) | Humand, Buk | Medio | M | El worker ya agrupa alertas; agregar canales como destino |
| 18 | **Constructor de flujos de aprobación** (niveles, condiciones) | Buk Studio, Rippling | Medio | L | Hoy los flujos son fijos por módulo; generalizar `aprobacion` del diseño |
| 19 | **SSO (Google/Microsoft) y API pública** | Workday, HiBob | Medio para empresas grandes | M | OIDC para el ingreso; API con llaves y alcances |

**No recomiendo construir la nómina electrónica propia** (transmisión a la DIAN y liquidación de PILA): exige habilitación como proveedor tecnológico u operador, y el mercado ya lo resuelve. La prenómina actual debe **exportar** en el formato del proveedor de nómina y del operador PILA que use la empresa.

## 4. Buenas prácticas de proceso que vale la pena adoptar

- **Autoservicio primero**: el colaborador consulta y actualiza lo suyo (datos, familia, certificados, saldo de vacaciones) y Talento Humano solo aprueba. Reduce solicitudes repetitivas.
- **Aprobar desde la notificación**: cada alerta lleva a la acción, no solo a la pantalla.
- **Plantillas listas para empezar** (como ya hacemos con onboarding, encuestas y competencias): nadie arranca desde una pantalla vacía.
- **Cerrar el ciclo de las encuestas**: publicar a los colaboradores qué se hará con los resultados.
- **Rituales del líder**: 1:1 periódicos, reconocimientos y revisión de su equipo desde una sola vista.
- **Transparencia en el cumplimiento**: mostrar "por qué" con la norma (ya lo hacemos en varios mensajes; volverlo un patrón visual).
- **Datos para decidir**: cada módulo con 2–4 indicadores clave y su tendencia, no tablas largas.

## 5. Guía UX/UI

### 5.1 Inicio por rol (reemplaza los contadores genéricos actuales)

| Rol | Bloques |
|---|---|
| **Colaborador** | Mis pendientes · saldo de vacaciones y próximas ausencias · mis encuestas, firmas y cursos · cumpleaños y reconocimientos de la semana · accesos rápidos (certificado laboral, solicitar vacaciones) |
| **Líder** | Pendientes de aprobación · quién no está hoy/esta semana · periodos de prueba por vencer · evaluaciones de su equipo · tareas de ingreso/retiro de su equipo |
| **Talento Humano** | Alertas críticas por severidad · indicadores (planta, rotación, ausentismo, cobertura de formación, clima) · procesos en curso · configuración pendiente |
| **Gerencia** | Indicadores con tendencia y comparación por área; sin datos individuales sensibles |

### 5.2 Navegación

- Hoy hay unas 30 entradas en el menú. Agruparlas en **6 secciones plegables**: *Inicio · Personas · Tiempo · Desarrollo · Bienestar y cumplimiento (SST, comités) · Analítica*, más *Configuración* al final.
- Separar claramente **"Mi espacio"** (lo propio del colaborador) de **"Gestión"** (lo administrativo), como hacen HiBob y Buk.
- **Búsqueda global (Ctrl+K)**: personas, contratos, pantallas y acciones ("solicitar vacaciones", "nuevo contrato").
- Migas de pan en pantallas de detalle y recordar el último filtro usado por pantalla.

### 5.3 Ficha de la persona

- Encabezado tipo perfil: foto/iniciales, cargo, área, jefe (enlace), antigüedad, estado, contacto corporativo y acciones rápidas.
- Primera pestaña **"Resumen"** con la **línea de tiempo** del colaborador: ingreso, otrosí, vacaciones, incapacidades, cursos, evaluaciones, reconocimientos.
- Hoy hay 11 pestañas: agrupar en *Resumen · Datos y familia · Contrato y tiempo · Desarrollo · Documentos · Cumplimiento*.

### 5.4 Patrones de interfaz

- **Acciones en línea**: aprobar/rechazar, firmar o calificar sin cambiar de pantalla (panel lateral en lugar de diálogos encadenados).
- **Estados vacíos útiles**: explicar qué es la sección y ofrecer el primer paso (plantilla o importación).
- **Indicadores normativos**: ícono "¿por qué?" que muestra la norma y la vigencia aplicada (aprovecha la trazabilidad que ya devuelve el backend).
- **Semáforos coherentes** en toda la plataforma (vencido, por vencer, al día) con texto, no solo color.
- **Formularios por pasos** para procesos largos (contrato, terminación, lanzamiento de encuesta), con resumen antes de confirmar.
- **Marca por empresa**: logo y color principal configurables (útil para grupos empresariales y para la app del colaborador).
- **Móvil primero para el colaborador**: botones grandes, flujos de 1–2 pasos (marcar, solicitar, firmar, responder).
- **Accesibilidad WCAG 2.1 AA**: contraste, foco visible, navegación con teclado, textos alternativos; hoy hay acciones que solo se distinguen por ícono.
- Evitar `prompt()`/`confirm()` del navegador que aún se usan en varias pantallas: reemplazarlos por diálogos propios con validación.

## 6. Hoja de ruta propuesta

| Etapa | Contenido | Por qué primero |
|---|---|---|
| **2A — Victorias rápidas** ✅ implementada | Bandeja "Mis pendientes" · inicio por rol · certificado laboral en autoservicio · calendario de ausencias · configuración guiada · reemplazo de `prompt()`/`confirm()` | Mayor impacto percibido con poco esfuerzo; sacan provecho de lo ya construido |
| **2B — Adopción y experiencia** ✅ implementada | Navegación agrupada y búsqueda global · ficha con resumen y línea de tiempo · carga masiva desde Excel · organigrama y directorio · PWA móvil | Facilitan la puesta en marcha y el uso diario |
| **2C — Cultura y desempeño continuo** ✅ implementada | Reconocimientos · comunicados con lectura · planes de acción de encuestas · 1:1 y feedback continuo | Diferencian la experiencia del colaborador |
| **2D — Escala** (marcación, analítica unificada y selección ✅ implementadas) | Marcación de asistencia · analítica unificada · notificaciones por WhatsApp/Teams · SSO y API · asistente de IA · selección (ATS) · constructor de flujos | Mayor esfuerzo; dependen de las etapas anteriores |

## 7. Fuentes consultadas

- Buk: [Portafolio — crecimiento en Colombia e IA](https://www.portafolio.co/tecnologia/buk-acelera-su-crecimiento-en-colombia-gracias-a-la-ia-y-apuesta-por-empresas-mas-grandes-en-la-region-494454), [Portafolio — Buk Studio](https://www.portafolio.co/contenido-patrocinado/de-las-tareas-manuales-a-las-decisiones-estrategicas-asi-funciona-buk-studio-505630), [Forbes México](https://forbes.com.mx/?p=1104348), [Buk — software RR. HH. integral](https://www.buk.co/blog/software-rrhh-integral-gestion-personas)
- Humand: [Mercado — Humand en 1.000 empresas](https://mercado.com.ar/protagonistas/humand-la-plataforma-que-revoluciono-rrhh-en-1-000-empresas), [App Store](https://apps.apple.com/us/app/humand/id1510279082), [Capterra](https://www.capterra.es/software/1065630/humand)
- Factorial: [Capterra](https://www.capterra.com/p/168685/Factorial-HR-Software/), [People Managing People](https://peoplemanagingpeople.com/tools/factorial-review/), [Software Advice](https://www.softwareadvice.com/hr/factorial-profile)
- HiBob, BambooHR, Culture Amp, Lattice: [G2 — BambooHR vs HiBob](https://www.g2.com/compare/bamboohr-vs-hibob), [G2 — Culture Amp vs HiBob](https://www.g2.com/compare/culture-amp-vs-hibob-hris), [Rework — alternativas a HiBob 2026](https://resources.rework.com/tools/hr-people/best-hibob-alternatives)
- Workday y Rippling: conocimiento general del producto (bandeja de tareas, constructor de flujos); verificar en sus sitios antes de decidir.
