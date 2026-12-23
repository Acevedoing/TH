/** Tipos de la API (espejo de los schemas Pydantic del backend). */

export type Alcance = "propio" | "equipo" | "area" | "sede" | "empresa";

export interface Pagina<T> {
  items: T[];
  total: number;
  pagina: number;
  tamano: number;
}

export interface Me {
  id: string;
  email: string;
  nombre: string;
  colaborador_id: string | null;
  roles: string[];
  permisos: Record<string, Alcance[]>;
  debe_cambiar_password: boolean;
}

export interface TokenOut {
  access_token: string;
  expira_en: number;
  debe_cambiar_password: boolean;
}

export interface AsignacionRol {
  rol: string;
  alcance: Alcance | null;
  alcance_ref_id: string | null;
}

export interface Usuario {
  id: string;
  email: string;
  nombre: string;
  colaborador_id: string | null;
  activo: boolean;
  debe_cambiar_password: boolean;
  ultimo_acceso: string | null;
  bloqueado_hasta: string | null;
  roles: AsignacionRol[];
  version: number;
}

export interface Rol {
  codigo: string;
  nombre: string;
  alcance_por_defecto: Alcance;
  es_sistema: boolean;
  permisos: string[];
}

export interface Cambio {
  id: string;
  tabla: string;
  registro_id: string;
  operacion: string;
  antes: Record<string, unknown> | null;
  despues: Record<string, unknown> | null;
  usuario_id: string | null;
  ip: string | null;
  ocurrido_at: string;
}

export interface Parametro {
  id: string;
  codigo: string;
  valor: string | null;
  valor_texto: string | null;
  unidad: string;
  vigente_desde: string;
  vigente_hasta: string | null;
  norma_fuente: string;
  observacion: string | null;
}

export interface Festivo {
  fecha: string;
  nombre: string;
  tipo: string;
}

export interface Smlmv {
  anio: number;
  valor: string;
  auxilio_transporte: string;
  decreto: string;
}

interface Base {
  id: string;
  version: number;
}

export interface Empresa extends Base {
  nit: string;
  dv: string;
  razon_social: string;
  ciiu: string | null;
}

export interface Sede extends Base {
  empresa_id: string;
  nombre: string;
  municipio_dane: string;
  direccion: string | null;
}

export interface Area extends Base {
  empresa_id: string;
  nombre: string;
  padre_id: string | null;
  lider_colaborador_id: string | null;
}

export interface CentroCosto extends Base {
  empresa_id: string;
  codigo: string;
  nombre: string;
}

export interface Cargo extends Base {
  empresa_id: string;
  nombre: string;
  area_id: string | null;
  nivel: string | null;
  nivel_riesgo_arl: number;
  requiere_dotacion: boolean;
  es_critico: boolean;
}

export type EstadoColaborador = "aspirante" | "activo" | "retirado";

export interface Colaborador {
  id: string;
  empresa_id: string;
  tipo_documento: string;
  numero_documento: string;
  nombres: string;
  apellidos: string;
  fecha_nacimiento: string;
  sexo: "F" | "M" | "I";
  identidad_genero: string | null;
  estado_civil: string | null;
  email_corporativo: string | null;
  email_personal: string | null;
  celular: string | null;
  direccion: string | null;
  municipio_dane: string | null;
  estado: EstadoColaborador;
  fecha_ingreso_empresa: string | null;
  fecha_retiro_empresa: string | null;
  version: number;
}

export interface Sensibles {
  colaborador_id: string;
  grupo_sanguineo: string | null;
  tiene_discapacidad: boolean | null;
  tipo_discapacidad: string | null;
  etnia: string | null;
  victima_conflicto: boolean | null;
}

export interface Politica {
  id: string;
  numero_version: string;
  hash: string;
  vigente_desde: string;
}

export interface Autorizacion {
  id: string;
  colaborador_id: string;
  politica_id: string;
  finalidades: string[];
  incluye_sensibles: boolean;
  canal: "web" | "fisico";
  otorgada_at: string;
  revocada_at: string | null;
}

export type TipoEntidad = "EPS" | "AFP" | "ARL" | "CCF" | "CESANTIAS";

export interface EntidadSS {
  id: string;
  tipo: TipoEntidad;
  nit: string;
  nombre: string;
  codigo: string | null;
  activa: boolean;
}

export interface Afiliacion {
  id: string;
  tipo: TipoEntidad;
  entidad_id: string;
  fecha_afiliacion: string;
  fecha_retiro: string | null;
  nivel_riesgo_arl: number | null;
}

export type TipoContrato = "indefinido" | "fijo" | "obra_labor" | "aprendizaje" | "practica_laboral" | "ocasional";
export type EstadoContrato = "vigente" | "terminado" | "anulado";

export interface Contrato {
  id: string;
  empresa_id: string;
  numero: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  tipo: TipoContrato;
  cargo_id: string;
  area_id: string | null;
  sede_id: string | null;
  centro_costo_id: string | null;
  jefe_inmediato_id: string | null;
  fecha_inicio: string;
  fecha_fin_pactada: string | null;
  fecha_fin_vigente: string | null;
  descripcion_obra: string | null;
  salario: string;
  tipo_salario: "ordinario" | "integral";
  horas_semanales: string;
  modalidad: string;
  periodo_prueba_dias: number;
  sabado_laboral: boolean;
  preaviso_notificado_el: string | null;
  estado: EstadoContrato;
  prorrogas: { numero: number; fecha_inicio: string; fecha_fin: string; origen: string }[];
  terminacion: { fecha: string; causal: string; clasificacion: string; observaciones: string | null } | null;
  version: number;
  advertencias: string[];
}

export interface Otrosi {
  id: string;
  contrato_id: string;
  vigente_desde: string;
  valor_anterior: Record<string, unknown>;
  valor_nuevo: Record<string, unknown>;
  descripcion: string;
}

export interface AlertaVencimiento {
  contrato_id: string;
  numero: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  fecha_fin_vigente: string;
  dias_para_vencer: number;
  fecha_limite_preaviso: string;
  preaviso_notificado_el: string | null;
  preaviso_oportuno: boolean;
  prorrogas_realizadas: number;
  sin_preaviso_pasaria_a_indefinido: boolean;
  accion_sugerida: string;
}

export interface CuotaSena {
  empresa_id: string;
  fecha: string;
  trabajadores_base: number;
  aprendices_requeridos: number;
  aprendices_vinculados: number;
  faltantes: number;
  criterio: string;
}

// ---------- Sprint 2: tiempos ----------

export type Unidad = "dias_habiles" | "dias_calendario" | "horas";
export type EstadoSolicitud = "pendiente" | "aprobada" | "rechazada" | "anulada";

export interface TipoNovedad {
  id: string;
  codigo: string;
  nombre: string;
  categoria: string;
  remunerada: boolean;
  unidad: Unidad;
  parametro_dias_max: string | null;
  requiere_soporte: boolean;
  norma: string;
}

export interface Solicitud {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  tipo: { codigo: string; nombre: string; categoria: string; unidad: Unidad };
  fecha_inicio: string;
  fecha_fin: string;
  horas: string | null;
  cantidad: string;
  fecha_reintegro: string | null;
  motivo: string | null;
  estado: EstadoSolicitud;
  decidida_at: string | null;
  comentario_decision: string | null;
  advertencias: string[];
}

export interface SaldoVacaciones {
  colaborador_id: string;
  fecha_ingreso: string;
  corte: string;
  dias_servicio: number;
  dias_no_computables: number;
  causados: string;
  disfrutados: string;
  pendientes: string;
  saldo: string;
  saldo_disponible: string;
}

export interface Tramo {
  pagador: "empleador" | "eps" | "afp" | "arl";
  dia_desde: number;
  dia_hasta: number;
  dias: number;
  fecha_desde: string;
  fecha_hasta: string;
  porcentaje: string;
  valor_diario: string | null;
  valor_estimado: string | null;
}

export interface Incapacidad {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  origen: "comun" | "laboral";
  tipo: string;
  prorroga_de_id: string | null;
  fecha_inicio: string;
  fecha_fin: string;
  dias: number;
  dias_previos: number;
  diagnostico_cie10: string | null;
  entidad_id: string | null;
  numero_radicado: string | null;
  estado_cobro: "pendiente" | "radicada" | "pagada" | "rechazada" | "no_aplica";
  valor_reconocido: string | null;
  anulada: boolean;
  tramos: Tramo[];
}

export interface RegistroHoras {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  fecha: string;
  hora_inicio: string;
  hora_fin: string;
  es_extra: boolean;
  motivo: string | null;
  calculo: { total_horas: string; horas: Record<string, string>; porcentajes: Record<string, string> };
  anulado: boolean;
}

export interface Corte {
  id: string;
  empresa_id: string;
  periodo_desde: string;
  periodo_hasta: string;
  estado: "abierto" | "cerrado";
  cerrado_at: string | null;
}

export interface ItemPrenomina {
  colaborador_id: string;
  documento: string;
  nombre: string;
  centro_costo: string | null;
  concepto: string;
  cantidad: string;
  unidad: string;
  detalle: string;
}

// ---------- documentos y firma ----------

export interface TipoDocumento {
  id: string;
  codigo: string;
  nombre: string;
  categoria: string;
  es_sensible: boolean;
  controla_vencimiento: boolean;
  titular_puede_cargar: boolean;
}

export interface Archivo {
  id: string;
  empresa_id: string;
  colaborador_id: string | null;
  tipo: TipoDocumento;
  entidad: string | null;
  entidad_id: string | null;
  nombre_original: string;
  mime: string;
  tamano: number;
  sha256: string;
  es_sensible: boolean;
  vence_el: string | null;
  descripcion: string | null;
  created_at: string;
}

export type EstadoFirma = "pendiente" | "firmada" | "rechazada" | "anulada";

export interface SolicitudFirma {
  id: string;
  archivo_id: string;
  archivo_nombre: string | null;
  tipo_documento: string | null;
  colaborador_id: string;
  colaborador_nombre: string | null;
  mensaje: string | null;
  estado: EstadoFirma;
  vence_el: string | null;
  visto_at: string | null;
  firmado_at: string | null;
  motivo_rechazo: string | null;
  created_at: string;
}

export interface Constancia {
  solicitud_id: string;
  estado: EstadoFirma;
  documento: { id: string; nombre: string; tipo: string };
  firmante: { nombre: string; documento: string };
  solicitada_at: string;
  visto_at: string | null;
  firmado_at: string | null;
  nombre_declarado: string | null;
  ip: string | null;
  user_agent: string | null;
  hash_al_solicitar: string;
  hash_actual: string;
  integro: boolean;
  firma_imagen: string | null;
  marco_legal: string;
}

export interface PorVencer {
  archivo: Archivo;
  colaborador_nombre: string | null;
  dias_para_vencer: number;
}

// ---------- formación ----------

export type CategoriaCurso = "induccion" | "reinduccion" | "tecnica" | "blanda" | "sst" | "pesv" | "certificacion_critica";

export interface Pregunta {
  texto: string;
  opciones: string[];
  correcta: number;
}

export interface Curso {
  id: string;
  empresa_id: string;
  codigo: string;
  nombre: string;
  categoria: CategoriaCurso;
  modalidad: "presencial" | "virtual" | "mixta";
  horas: string;
  vigencia_meses: number | null;
  puntaje_minimo: number;
  descripcion: string | null;
  evaluacion: Pregunta[];
}

export interface Requisito {
  id: string;
  curso_id: string;
  cargo_id: string;
  plazo_dias_ingreso: number;
  curso_nombre: string | null;
}

export interface SesionFormacion {
  id: string;
  curso_id: string;
  curso_nombre: string | null;
  tiene_evaluacion: boolean;
  inicio: string;
  fin: string;
  lugar: string;
  facilitador: string;
  cupo: number | null;
  estado: "programada" | "realizada" | "cancelada";
  convocados: number;
  asistentes: number;
}

export interface Participante {
  colaborador_id: string;
  nombre: string;
  convocado: boolean;
  asistio: boolean;
  metodo: string | null;
  pre: string | null;
  post: string | null;
  aprobado: boolean | null;
  certificado: string | null;
}

export interface DetalleSesion {
  sesion: SesionFormacion;
  participantes: Participante[];
  eficacia: {
    convocados: number;
    asistentes: number;
    porcentaje_asistencia: string | null;
    promedio_pre: string | null;
    promedio_post: string | null;
    mejora: string | null;
    porcentaje_aprobacion: string | null;
  };
}

export interface MiSesion {
  sesion: SesionFormacion;
  asistio: boolean;
  pre: string | null;
  post: string | null;
  aprobado: boolean | null;
}

export interface EvaluacionPublica {
  momento: "pre" | "post";
  preguntas: { texto: string; opciones: string[] }[];
  puntaje_minimo: number;
  intentos_restantes: number;
}

export interface ResultadoEvaluacion {
  momento: string;
  correctas: number;
  total: number;
  puntaje: string;
  aprobado: boolean;
  certificado: string | null;
}

export interface Certificado {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string | null;
  curso_id: string;
  curso_nombre: string | null;
  origen: "interno" | "externo";
  codigo_verificacion: string;
  emitido_el: string;
  vence_el: string | null;
  puntaje: string | null;
  emisor_externo: string | null;
  revocado: boolean;
}

export interface CumplimientoItem {
  colaborador_id: string;
  colaborador_nombre: string;
  cargo: string;
  curso_id: string;
  curso_nombre: string;
  categoria: CategoriaCurso;
  estado: "vigente" | "por_vencer" | "vencido" | "pendiente" | "atrasado";
  vence_el: string | null;
  fecha_limite: string | null;
}

export interface Verificacion {
  valido: boolean;
  estado: string;
  titular: string | null;
  documento: string | null;
  curso: string | null;
  horas: string | null;
  emitido_el: string | null;
  vence_el: string | null;
  empresa: string | null;
}

// ---------- encuestas ----------

export type TipoEncuesta = "clima" | "pulso" | "enps" | "onboarding_30" | "onboarding_90" | "retiro" | "satisfaccion_evento" | "libre";

export interface PreguntaEncuesta {
  id: string;
  texto: string;
  tipo: "likert5" | "enps" | "seleccion_unica" | "seleccion_multiple" | "abierta";
  opciones?: string[];
  dimension?: string;
  obligatoria?: boolean;
}

export interface Plantilla {
  nombre: string;
  anonima: boolean;
  descripcion: string;
  preguntas: PreguntaEncuesta[];
}

export interface Encuesta {
  id: string;
  empresa_id: string;
  nombre: string;
  tipo: TipoEncuesta;
  anonima: boolean;
  descripcion: string | null;
  preguntas: PreguntaEncuesta[];
}

export interface AplicacionEncuesta {
  id: string;
  encuesta_id: string;
  encuesta_nombre: string | null;
  tipo: TipoEncuesta | null;
  desde: string;
  hasta: string;
  estado: "abierta" | "cerrada";
  anonima: boolean;
  umbral_minimo_reporte: number;
  invitados: number;
  respondieron: number;
}

export interface EncuestaPendiente {
  aplicacion_id: string;
  nombre: string;
  descripcion: string | null;
  anonima: boolean;
  hasta: string;
  preguntas: PreguntaEncuesta[];
}

export interface AgregadoPregunta {
  pregunta_id: string;
  texto: string;
  tipo: PreguntaEncuesta["tipo"];
  dimension: string | null;
  n: number;
  promedio: string | null;
  favorable: string | null;
  enps: string | null;
  distribucion: Record<string, number> | null;
  textos: string[] | null;
}

export interface ResultadosEncuesta {
  aplicacion: AplicacionEncuesta;
  tasa_respuesta: string | null;
  publicadas: number;
  en_espera: number;
  segmentado_por: string | null;
  grupos: { segmento: string; n: number; suprimido: boolean; preguntas: AgregadoPregunta[] }[];
  aviso: string | null;
}

export interface RespuestaIdentificada {
  colaborador_id: string;
  colaborador_nombre: string;
  fecha: string;
  respuestas: Record<string, unknown>;
}

// ---------- ciclo de vida ----------

export type TipoProceso = "onboarding" | "offboarding";
export type AreaResponsable = "TH" | "JEFE" | "TI" | "HSEQ" | "ALMACEN" | "CONTABILIDAD";
export type EstadoProceso = "abierto" | "cerrado" | "cancelado";
export type EstadoTarea = "pendiente" | "completada" | "no_aplica";
export type EstadoPazSalvo = "pendiente" | "aprobado" | "con_pendientes";
export type TipoActivo = "TI" | "herramienta" | "vehiculo" | "llave" | "tarjeta" | "dotacion" | "otro";

export interface PlantillaTarea {
  id?: string;
  orden?: number;
  nombre: string;
  area_responsable: AreaResponsable;
  dias_desde_evento: number;
  obligatoria: boolean;
}

export interface PlantillaChecklist {
  id: string;
  empresa_id: string;
  tipo: TipoProceso;
  cargo_id: string | null;
  cargo_nombre: string | null;
  nombre: string;
  tareas: PlantillaTarea[];
}

export interface TareaProceso {
  id: string;
  orden: number;
  nombre: string;
  area_responsable: AreaResponsable;
  obligatoria: boolean;
  vence_el: string;
  estado: EstadoTarea;
  completada_por_nombre: string | null;
  completada_at: string | null;
  observacion: string | null;
}

export interface PazSalvo {
  id: string;
  proceso_id: string;
  area: AreaResponsable;
  estado: EstadoPazSalvo;
  pendientes: string[];
  valor_descuento: string | null;
  aprobador_nombre: string | null;
  firmado_at: string | null;
  colaborador_nombre: string | null;
}

export interface ActivoAsignado {
  id: string;
  colaborador_id: string;
  tipo: TipoActivo;
  descripcion: string;
  serial: string | null;
  entregado_el: string;
  devuelto_el: string | null;
  estado_devolucion: string | null;
}

export interface AccesoSistema {
  id: string;
  colaborador_id: string;
  sistema: string;
  usuario: string | null;
  otorgado_el: string;
  bloqueado_el: string | null;
}

export interface ProcesoResumen {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  cargo_nombre: string | null;
  area_nombre: string | null;
  contrato_id: string;
  contrato_numero: string;
  tipo: TipoProceso;
  fecha_evento: string;
  estado: EstadoProceso;
  cerrado_el: string | null;
  tareas_total: number;
  tareas_hechas: number;
  tareas_vencidas: number;
  avance: number;
}

export interface ProcesoDetalle extends ProcesoResumen {
  causal_retiro: string | null;
  tareas: TareaProceso[];
  paz_salvos: PazSalvo[];
  activos: ActivoAsignado[];
  accesos: AccesoSistema[];
  encuestas: { aplicacion_id: string; nombre: string; desde: string; hasta: string; respondida: boolean }[];
  bloqueos: string[];
}

export interface PeriodoRotacion {
  etiqueta: string;
  planta_inicio: number;
  planta_fin: number;
  retiros: number;
  voluntarios: number;
  involuntarios: number;
  ir: string | null;
  ir_voluntaria: string | null;
}

export interface Rotacion {
  anio: number;
  meses: PeriodoRotacion[];
  anual: PeriodoRotacion;
  por_area: PeriodoRotacion[];
  por_causal: Record<string, number>;
  por_antiguedad: Record<string, number>;
  retiro_temprano_pct: string | null;
  motivos_entrevista: Record<string, number>;
  entrevistas_respondidas: number;
  entrevistas_enviadas: number;
}

// ---------- SST ----------

export type MomentoExamen = "ingreso" | "periodico" | "egreso" | "post_incapacidad" | "cambio_cargo";
export type EstadoOrden = "ordenada" | "realizada" | "anulada";
export type ConceptoAptitud = "apto" | "apto_con_restricciones" | "aplazado" | "no_apto";
export type NivelRiesgo = "sin_riesgo" | "bajo" | "medio" | "alto" | "muy_alto";

export interface OrdenExamen {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  cargo_nombre: string | null;
  momento: MomentoExamen;
  examenes: string[];
  ips: string | null;
  fecha_orden: string;
  fecha_programada: string | null;
  fecha_limite: string | null;
  estado: EstadoOrden;
  observacion: string | null;
  resultado: { id: string; fecha_realizacion: string; concepto: ConceptoAptitud; tiene_recomendaciones: boolean; proximo_examen: string | null } | null;
  vencida: boolean;
}

export interface RestriccionMedica {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  origen: "examen" | "incapacidad" | "calificacion_pcl" | "otro";
  desde: string;
  hasta: string | null;
  reubicacion_cargo_nombre: string | null;
  vigente: boolean;
}

export interface AlertasSst {
  ordenes_vencidas: OrdenExamen[];
  periodicos_proximos: { colaborador_id: string; colaborador_nombre: string; proximo_examen: string; dias: number }[];
  restricciones_vigentes: number;
  proxima_bateria: string | null;
}

export interface ElementoSst {
  id: string;
  empresa_id: string;
  tipo: "dotacion" | "epp";
  nombre: string;
  requiere_talla: boolean;
  vida_util_dias: number | null;
  norma_tecnica: string | null;
}

export interface FilaMatrizSst {
  id: string;
  cargo_id: string;
  cargo_nombre: string;
  elemento_id: string;
  elemento_nombre: string;
  tipo: "dotacion" | "epp";
  cantidad: number;
}

export interface EntregaElemento {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  elemento_id: string;
  elemento_nombre: string;
  cantidad: number;
  talla: string | null;
  fecha: string;
  motivo: "dotacion_ley" | "epp_inicial" | "reposicion";
  dotacion_anio: number | null;
  dotacion_numero: number | null;
  proxima_reposicion: string | null;
  recibido_conforme: boolean;
  observacion: string | null;
}

export interface PeriodoDotacion {
  anio: number;
  numero: number;
  fecha_limite: string;
  fechas: string[];
  tope_salarial: string;
  norma: string;
  filas: {
    colaborador_id: string;
    colaborador_nombre: string;
    cargo_nombre: string | null;
    ingreso: string | null;
    elegible: boolean;
    motivo: string;
    elementos: { elemento_id: string; nombre: string; cantidad: number; requiere_talla: boolean }[];
    entregado: boolean;
    fecha_entrega: string | null;
  }[];
  elegibles: number;
  entregados: number;
}

export interface Psicosocial {
  id: string;
  empresa_id: string;
  anio: number;
  proveedor: string;
  psicologo: string;
  licencia_sst: string;
  fecha_aplicacion: string;
  poblacion_objetivo: number;
  evaluados: number;
  cobertura_pct: string | null;
  nivel_riesgo_general: NivelRiesgo;
  proxima_aplicacion: string;
  observaciones: string | null;
  resultados: { id: string; dominio: string; area_id: string | null; area_nombre: string | null; nivel_riesgo: NivelRiesgo; n: number }[];
  actividades: { id: string; descripcion: string; dominio: string | null; responsable: string; fecha: string; estado: "pendiente" | "en_curso" | "cumplida"; evidencia: string | null }[];
}

// ---------- desempeño ----------

export type Metodologia = "90" | "180" | "360";
export type TipoCiclo = "periodo_prueba" | "anual" | "semestral";
export type EstadoEvaluacion = "en_curso" | "completada" | "calibrada";
export type RelacionEvaluador = "auto" | "jefe" | "par" | "colaborador";
export type Decision = "continuar" | "no_continuar";

export interface Competencia {
  id: string;
  empresa_id: string;
  nombre: string;
  descripcion: string | null;
}

export interface CompetenciaCargo {
  id: string;
  cargo_id: string;
  cargo_nombre: string;
  competencia_id: string;
  competencia_nombre: string;
  nivel_esperado: number;
}

export interface CicloDesempeno {
  id: string;
  empresa_id: string;
  nombre: string;
  tipo: TipoCiclo;
  metodologia: Metodologia;
  desde: string;
  hasta: string;
  escala_max: number;
  pesos: { objetivos: number; competencias: number; relaciones: Record<string, number> };
  estado: "borrador" | "abierto" | "cerrado";
  evaluaciones: number;
  completadas: number;
}

export interface EvaluacionResumen {
  id: string;
  ciclo_id: string;
  ciclo_nombre: string;
  tipo: TipoCiclo;
  evaluado_id: string;
  evaluado_nombre: string;
  cargo_nombre: string | null;
  jefe_nombre: string | null;
  estado: EstadoEvaluacion;
  evaluadores_total: number;
  evaluadores_completos: number;
  puntaje_final: string | null;
  decision: Decision | null;
}

export interface ObjetivoDesempeno {
  id: string;
  orden: number;
  descripcion: string;
  indicador: string;
  meta: string;
  peso: string;
  resultado: string | null;
  cumplimiento_pct: string | null;
}

export interface BrechaDesempeno {
  id: string;
  competencia_id: string;
  competencia_nombre: string;
  nivel_esperado: number;
  nivel_obtenido: string;
  curso_sugerido_id: string | null;
  curso_nombre: string | null;
  plan_accion: string | null;
  convocatoria_id: string | null;
}

export interface EvaluacionDetalle extends EvaluacionResumen {
  escala_max: number;
  metodologia: Metodologia;
  pesos: CicloDesempeno["pesos"];
  puntaje_competencias: string | null;
  puntaje_objetivos: string | null;
  puntaje_calculado: string | null;
  comentario_calibracion: string | null;
  retroalimentacion: string | null;
  evaluadores: { id: string; relacion: RelacionEvaluador; evaluador_nombre: string | null; completada: boolean }[];
  competencias: { competencia_id: string; nombre: string; nivel_esperado: number | null; nivel: string; por_relacion: Record<string, string>; brecha: boolean }[];
  objetivos: ObjetivoDesempeno[];
  brechas: BrechaDesempeno[];
  puede_gestionar: boolean;
}

export interface MiEvaluacion {
  fila_id: string;
  evaluacion_id: string;
  ciclo_nombre: string;
  hasta: string;
  evaluado_nombre: string;
  relacion: RelacionEvaluador;
  completada: boolean;
  escala_max: number;
  competencias: { id: string; nombre: string; descripcion: string | null; nivel_esperado: number }[];
}

export interface PeriodoPrueba {
  contrato_id: string;
  contrato_numero: string;
  colaborador_id: string;
  colaborador_nombre: string;
  cargo_nombre: string | null;
  jefe_nombre: string | null;
  inicio: string;
  fin: string;
  dias_restantes: number;
  evaluacion_id: string | null;
  estado: EstadoEvaluacion | null;
  decision: Decision | null;
}

// ---------- notificaciones ----------

export interface Notificacion {
  id: string;
  empresa_id: string | null;
  tipo: string;
  severidad: "info" | "aviso" | "urgente";
  titulo: string;
  mensaje: string;
  enlace: string | null;
  fecha_ref: string | null;
  created_at: string;
  leida_at: string | null;
}

export interface Bandeja {
  no_leidas: number;
  items: Notificacion[];
}

// ---------- bienestar ----------

export type TipoActividadBienestar = "recreativa" | "cultural" | "salud" | "integracion_familiar" | "deportiva" | "reconocimiento";
export type TipoBeneficio = "salario_emocional" | "reconocimiento" | "dia_libre" | "auxilio_extralegal" | "auxilio_conectividad";

export interface PlanBienestar {
  id: string;
  empresa_id: string;
  anio: number;
  presupuesto_total: string;
  objetivo: string | null;
  presupuesto_programado: string;
  costo_ejecutado: string;
  actividades: number;
  realizadas: number;
  participaciones: number;
  cobertura_pct: string | null;
}

export interface ActividadBienestar {
  id: string;
  plan_id: string;
  nombre: string;
  tipo: TipoActividadBienestar;
  aliado: string | null;
  fecha_programada: string;
  presupuesto: string;
  costo_real: string | null;
  incluye_familia: boolean;
  estado: "programada" | "realizada" | "cancelada";
  descripcion: string | null;
  aplicacion_encuesta_id: string | null;
  asistentes: number;
  acompanantes: number;
}

export interface BeneficioBienestar {
  id: string;
  empresa_id: string;
  nombre: string;
  tipo: TipoBeneficio;
  constituye_salario: boolean;
  valor: string | null;
  descripcion: string | null;
}

export interface BeneficioOtorgado {
  id: string;
  beneficio_id: string;
  beneficio_nombre: string;
  tipo: TipoBeneficio | null;
  constituye_salario: boolean;
  colaborador_id: string;
  colaborador_nombre: string;
  fecha: string;
  valor: string | null;
  motivo: string;
  genera_novedad_prenomina: boolean;
  anulado: boolean;
}

// ---------- comités ----------

export type TipoComite = "copasst" | "vigia_sst" | "convivencia" | "brigada" | "otro";

export interface MiembroComite {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  representacion: "empleador" | "trabajadores";
  calidad: "principal" | "suplente";
  cargo_comite: string | null;
  desde: string;
  hasta: string | null;
}

export interface Comite {
  id: string;
  empresa_id: string;
  tipo: TipoComite;
  nombre: string;
  periodo_desde: string;
  periodo_hasta: string;
  vigente: boolean;
  ultima_reunion: string | null;
  reunion_cada_dias: number | null;
  reunion_atrasada: boolean;
  conformacion: { trabajadores: number; por_parte: number | null; norma: string | null; actual: Record<string, Record<string, number>>; faltantes: string[]; completo: boolean } | null;
  miembros: MiembroComite[];
}

export interface CandidatoComite {
  id: string;
  colaborador_id: string;
  colaborador_nombre: string;
  votos: number | null;
}

export interface EleccionComite {
  id: string;
  comite_id: string;
  fecha_convocatoria: string;
  votacion_desde: string;
  votacion_hasta: string;
  estado: "inscripcion" | "votacion" | "escrutada";
  votantes: number;
  candidatos: CandidatoComite[];
  resultado: { votantes: number; en_blanco: number; empate: boolean; elegidos: { colaborador: string; votos: number; calidad: string }[] } | null;
}

export interface MiEleccion {
  eleccion_id: string;
  comite_nombre: string;
  votacion_hasta: string;
  ya_voto: boolean;
  candidatos: CandidatoComite[];
}

export interface CompromisoComite {
  id: string;
  reunion_id: string;
  descripcion: string;
  responsable_id: string | null;
  responsable_nombre: string | null;
  fecha_compromiso: string;
  cumplido_el: string | null;
  evidencia: string | null;
}

export interface ReunionComite {
  id: string;
  comite_id: string;
  fecha: string;
  extraordinaria: boolean;
  asistentes: string[];
  quorum: boolean;
  acta: string;
  compromisos: CompromisoComite[];
}

export type EstadoCaso = "recibido" | "en_tramite" | "conciliado" | "cerrado_sin_acuerdo" | "remitido";

export interface CasoConvivencia {
  id: string;
  comite_id: string;
  radicado: string;
  fecha_recepcion: string;
  estado: EstadoCaso;
  descripcion: string;
  partes: string;
  actuaciones: string | null;
  fecha_cierre: string | null;
}

// ---------- inicio, pendientes y autoservicio ----------

export interface Pendiente {
  tipo: "aprobar_novedad" | "paz_salvo" | "firma" | "encuesta" | "evaluacion" | "consolidar" | "votacion" | "proceso" | "periodo_prueba" | "comunicado" | "solicitud_feedback" | "acuerdo_1a1" | "accion_plan" | "jornada" | "seleccion";
  grupo: "Para mí" | "Aprobaciones" | "Gestión";
  id: string;
  titulo: string;
  detalle: string | null;
  fecha: string | null;
  urgente: boolean;
  enlace: string;
  acciones: ("aprobar" | "rechazar")[];
}

export interface FestivoCalendario {
  fecha: string;
  nombre: string;
}

export interface Ausencia {
  colaborador_id: string;
  colaborador_nombre: string;
  clase: "vacaciones" | "licencia" | "permiso" | "no_disponible";
  nombre: string;
  desde: string;
  hasta: string;
  pendiente: boolean;
}

export interface EstadoConfiguracion {
  pasos: { clave: string; titulo: string; descripcion: string; hecho: boolean; enlace: string }[];
  completos: number;
  total: number;
}

export interface CertificadoLaboral {
  id: string;
  codigo: string;
  emitido_el: string;
  dirigido_a: string;
  incluye_salario: boolean;
}

export interface VerificacionLaboral {
  valido: boolean;
  titular: string | null;
  documento: string | null;
  empresa: string | null;
  cargo: string | null;
  vinculado_desde: string | null;
  vinculado_hasta: string | null;
  salario: string | null;
  emitido_el: string | null;
}

// ---------- personas: directorio, búsqueda, ficha ----------

export interface Persona {
  id: string;
  nombre: string;
  cargo: string | null;
  area: string | null;
  area_id: string | null;
  sede: string | null;
  email_corporativo: string | null;
  jefe_id: string | null;
  ingreso: string | null;
}

export interface ResultadoBusqueda {
  tipo: "colaborador" | "persona";
  id: string;
  titulo: string;
  detalle: string | null;
  enlace: string;
}

export interface ResumenColaborador {
  id: string;
  nombre: string;
  estado: string;
  ingreso: string | null;
  retiro: string | null;
  antiguedad_meses: number | null;
  cargo: string | null;
  area: string | null;
  sede: string | null;
  jefe_id: string | null;
  jefe: string | null;
  tipo_contrato: string | null;
  modalidad: string | null;
  fin_contrato: string | null;
  salario: string | null;
  firmas_pendientes: number;
  certificados_formacion: number;
  /** Vacío para retirados y para quien no es el titular ni gestiona. */
  expediente: { codigo: "contacto" | "emergencia" | "formacion" | "contrato" | "documentos" | "eps" | "arl" | "autorizacion"; completo: boolean }[];
}

export interface EventoLinea {
  fecha: string;
  categoria: "contrato" | "tiempo" | "formacion" | "desempeno" | "documento";
  titulo: string;
  detalle: string | null;
  enlace: string | null;
}

export interface FilaImportacion {
  fila: number;
  nombre: string | null;
  con_contrato: boolean;
  afiliaciones: number;
  errores: string[];
  advertencias: string[];
}

export interface ResultadoImportacion {
  total: number;
  validas: number;
  con_errores: number;
  importadas: number;
  filas: FilaImportacion[];
}

// ---------- cultura y desempeño continuo (etapa 2C) ----------

export interface ValorEmpresa {
  id: string;
  nombre: string;
  descripcion: string | null;
  orden: number;
}

export interface Reconocimiento {
  id: string;
  de_id: string;
  de_nombre: string;
  para_id: string;
  para_nombre: string;
  valor: string | null;
  mensaje: string;
  fecha: string;
  aplausos: number;
  aplaudido: boolean;
  oculto: boolean;
}

export interface ResumenReconocimientos {
  total: number;
  personas_reconocidas: number;
  personas_que_reconocen: number;
  por_valor: Record<string, number>;
}

export interface Comunicado {
  id: string;
  titulo: string;
  cuerpo: string;
  categoria: "general" | "politica" | "sst" | "bienestar" | "urgente";
  area_id: string | null;
  sede_id: string | null;
  requiere_confirmacion: boolean;
  publicado_el: string;
  vence_el: string | null;
  fijado: boolean;
  leido_at: string | null;
  confirmado_at: string | null;
  audiencia: number | null;
  leidos: number | null;
  confirmados: number | null;
}

export interface PendienteLectura {
  colaborador_id: string;
  nombre: string;
  leido: boolean;
}

export interface Celebracion {
  colaborador_id: string;
  nombre: string;
  cargo: string | null;
  fecha: string;
  anios: number;
}

export interface AcuerdoUnoAUno {
  id: string;
  descripcion: string;
  responsable_id: string;
  fecha_limite: string | null;
  cumplido_el: string | null;
}

export interface ReunionUnoAUno {
  id: string;
  jefe_id: string;
  jefe_nombre: string;
  colaborador_id: string;
  colaborador_nombre: string;
  fecha: string;
  temas: string | null;
  notas_compartidas: string | null;
  notas_privadas: string | null;
  soy_jefe: boolean;
  acuerdos: AcuerdoUnoAUno[];
}

export interface Retroalimentacion {
  id: string;
  de_id: string;
  de_nombre: string;
  para_id: string;
  para_nombre: string;
  tipo: "reconocer" | "mejorar";
  mensaje: string;
  compartir_con_jefe: boolean;
  fecha: string;
  pregunta: string | null;
}

export interface SolicitudRetroalimentacion {
  id: string;
  solicitante_id: string;
  solicitante_nombre: string;
  evaluador_id: string;
  evaluador_nombre: string;
  pregunta: string;
  fecha: string;
  estado: "pendiente" | "respondida" | "declinada";
}

export interface DimensionEncuesta {
  segmento: string;
  dimension: string;
  favorable: string | null;
  n: number;
  bajo: boolean;
}

export interface AccionPlan {
  id: string;
  descripcion: string;
  responsable_id: string;
  responsable_nombre: string;
  fecha_limite: string;
  completada_el: string | null;
  evidencia: string | null;
}

export interface PlanAccion {
  id: string;
  aplicacion_id: string;
  encuesta: string;
  dimension: string;
  segmento: string | null;
  favorable_inicial: string | null;
  n_respuestas: number;
  objetivo: string;
  responsable_id: string;
  responsable_nombre: string;
  fecha_limite: string;
  estado: "abierto" | "cerrado";
  cierre: string | null;
  avance: number;
  acciones: AccionPlan[];
}

export interface Aplausos {
  aplausos: number;
  aplaudido: boolean;
}

// ---------- asistencia y analítica (etapa 2D) ----------

export interface PuntoMarcacion {
  id: string;
  empresa_id: string;
  sede_id: string | null;
  nombre: string;
  latitud: string | null;
  longitud: string | null;
  radio_m: number | null;
}

export interface Marcacion {
  id: string;
  colaborador_id: string;
  tipo: "entrada" | "salida";
  instante: string;
  hora_local: string;
  metodo: "qr" | "gps" | "manual";
  punto: string | null;
  distancia_m: number | null;
  motivo: string | null;
  anulada: boolean;
}

export interface EstadoMarcacion {
  dentro: boolean;
  siguiente: "entrada" | "salida";
  marcas: Marcacion[];
}

export interface JornadaMarcada {
  colaborador_id: string;
  colaborador_nombre: string;
  fecha: string;
  intervalos: [string, string][];
  horas: string;
  ordinarias: string | null;
  extra: string;
  incompleta: boolean;
  observaciones: string[];
  aprobada: boolean;
  extra_autorizada: boolean | null;
}

export interface TableroAnalitica {
  desde: string;
  hasta: string;
  area: string | null;
  planta: { activos: number; ingresos: number; retiros: number; antiguedad_promedio_anios: string | null; por_area: Record<string, number>; por_tipo_contrato: Record<string, number>; por_sexo: Record<string, number> };
  rotacion: { planta_inicio: number; planta_fin: number; retiros: number; voluntarios: number; ir: string | null; ir_voluntaria: string | null };
  ausentismo: { horas_programadas: string; horas_ausencia: string; ia: string | null; por_causa: Record<string, string>; eventos: number; dias_incapacidad: number };
  formacion: { requisitos: number; al_dia: number; por_vencer: number; vencidos: number; cumplimiento: string | null };
  clima: { encuesta: string | null; hasta: string | null; respuestas: number; favorable: string | null; enps: string | null; aviso: string | null };
  asistencia: { jornadas_aprobadas: number; horas_extra_aprobadas: string; marcas_manuales: number };
  tendencia: { etiqueta: string; planta: number; retiros: number; ir: string | null; ia: string | null }[];
}

// ---------- selección (ATS) ----------

export type EstadoVacante = "borrador" | "publicada" | "cerrada" | "cubierta";
export type EstadoPostulacion = "recibida" | "preseleccion" | "entrevista" | "pruebas" | "oferta" | "contratada" | "descartada" | "retirada";

export interface Vacante {
  id: string;
  empresa_id: string;
  codigo: string;
  cargo_id: string;
  cargo: string;
  area_id: string | null;
  sede_id: string | null;
  responsable_id: string | null;
  responsable: string | null;
  titulo: string;
  descripcion: string;
  requisitos: string | null;
  tipo_contrato: string;
  modalidad: string;
  salario_min: string | null;
  salario_max: string | null;
  mostrar_salario: boolean;
  cupos: number;
  estado: EstadoVacante;
  publicada_el: string | null;
  cierra_el: string | null;
  embudo: Partial<Record<EstadoPostulacion, number>>;
  dias_abierta: number | null;
}

export interface EmpleoPublico {
  codigo: string;
  empresa: string;
  titulo: string;
  cargo: string;
  area: string | null;
  ciudad: string | null;
  descripcion: string;
  requisitos: string | null;
  tipo_contrato: string;
  modalidad: string;
  salario: string | null;
  publicada_el: string | null;
  cierra_el: string | null;
}

export interface PostulacionCandidato {
  id: string;
  vacante_id: string;
  candidato_id: string;
  nombre: string;
  documento: string | null;
  email: string | null;
  celular: string | null;
  ciudad: string | null;
  fecha: string;
  estado: EstadoPostulacion;
  estado_desde: string;
  puntaje: number | null;
  motivo_descarte: string | null;
  tiene_hoja_vida: boolean;
  presentacion: string | null;
  acepta_futuras: boolean;
  otras_postulaciones: number;
  colaborador_id: string | null;
}

export interface DetallePostulacion extends PostulacionCandidato {
  notas: { id: string; autor_nombre: string; tipo: "nota" | "entrevista"; texto: string; calificacion: number | null; created_at: string }[];
}

// ---------- plantillas de Word y documentos generados ----------

export type ClasePlantilla = "contrato" | "otrosi";

export interface PlantillaDocumento {
  id: string;
  empresa_id: string;
  nombre: string;
  clase: ClasePlantilla;
  tipo_contrato: string | null;
  numero_version: number;
  nombre_original: string;
  campos: string[];
  valores_defecto: Record<string, string>;
}

export interface CatalogoCampos {
  campos: { campo: string; grupo: string; descripcion: string; solo_otrosi: boolean }[];
  prefijo_libre: string;
  convierte_a_pdf: boolean;
}

export interface ValorCampo {
  campo: string;
  descripcion: string;
  valor: string | null;
  editable: boolean;
}

export interface DocumentoGenerado {
  id: string;
  contrato_id: string;
  otrosi_id: string | null;
  nombre: string;
  plantilla: string;
  generado_el: string;
  archivo_id: string | null;
  estado_firma: EstadoFirma | null;
}

export interface ResultadoLote {
  contrato_id: string;
  colaborador: string;
  documento_id: string | null;
  error: string | null;
}
