import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...clases: ClassValue[]) {
  return twMerge(clsx(clases));
}

const pesos = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });

export function cop(valor: string | number | null | undefined) {
  if (valor === null || valor === undefined || valor === "") return "—";
  return pesos.format(Number(valor));
}

/** Fecha ISO (AAAA-MM-DD) a texto local sin desplazamiento de zona horaria. */
export function fecha(valor: string | null | undefined) {
  if (!valor) return "—";
  const [a, m, d] = valor.slice(0, 10).split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-CO", { day: "2-digit", month: "short", year: "numeric" });
}

export function fechaHora(valor: string | null | undefined) {
  if (!valor) return "—";
  return new Date(valor).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });
}

export function hoyISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Quita claves vacías ("" o undefined) antes de enviar un formulario a la API. */
export function limpiar<T extends Record<string, unknown>>(datos: T): Partial<T> {
  return Object.fromEntries(Object.entries(datos).filter(([, v]) => v !== "" && v !== undefined)) as Partial<T>;
}

export const ETIQUETAS: Record<string, string> = {
  indefinido: "Término indefinido",
  fijo: "Término fijo",
  obra_labor: "Obra o labor",
  aprendizaje: "Aprendizaje",
  practica_laboral: "Práctica laboral",
  ocasional: "Ocasional",
  vigente: "Vigente",
  terminado: "Terminado",
  anulado: "Anulado",
  aspirante: "Aspirante",
  activo: "Activo",
  retirado: "Retirado",
  presencial: "Presencial",
  remoto: "Remoto",
  teletrabajo: "Teletrabajo",
  trabajo_en_casa: "Trabajo en casa",
  hibrido: "Híbrido",
  ordinario: "Ordinario",
  integral: "Integral",
  renuncia: "Renuncia",
  mutuo_acuerdo: "Mutuo acuerdo",
  justa_causa_empleador: "Justa causa (empleador)",
  sin_justa_causa: "Sin justa causa",
  vencimiento_plazo: "Vencimiento del plazo",
  fin_obra: "Fin de la obra",
  periodo_prueba: "Periodo de prueba",
  pension: "Pensión",
  fallecimiento: "Fallecimiento",
  voluntaria: "Voluntaria",
  involuntaria: "Involuntaria",
  otra: "Otra",
  propio: "Propio",
  equipo: "Equipo",
  area: "Área",
  sede: "Sede",
  empresa: "Empresa",
};

/** Texto para un valor de la API; los que no están en la lista («en_curso») se muestran como «En curso». */
export const etiqueta = (valor: string | null | undefined) =>
  valor ? (ETIQUETAS[valor] ?? (/^[a-z_]+$/.test(valor) ? valor[0].toUpperCase() + valor.slice(1).replace(/_/g, " ") : valor)) : "—";

export function antiguedad(meses: number | null) {
  if (meses === null) return "—";
  const anios = Math.floor(meses / 12);
  const resto = meses % 12;
  const partes = [anios && `${anios} ${anios === 1 ? "año" : "años"}`, resto && `${resto} ${resto === 1 ? "mes" : "meses"}`].filter(Boolean);
  return partes.length ? partes.join(" y ") : "Menos de un mes";
}
