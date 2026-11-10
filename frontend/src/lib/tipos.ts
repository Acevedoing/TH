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
