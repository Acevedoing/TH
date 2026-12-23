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

const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

/** Cantidad con coma decimal: «9,17». */
export const numero = (valor: string | number) => Number(valor).toLocaleString("es-CO");

/** «1 asistente», «3 asistentes». */
export const contar = (n: number, uno: string, varios = `${uno}s`) => `${n.toLocaleString("es-CO")} ${n === 1 ? uno : varios}`;

/** Cambia las fechas (ISO o dd/mm/aaaa) dentro de un texto de la API por el formato de la aplicación. */
export const conFechas = (texto: string) => texto.replace(/\d{4}-\d{2}-\d{2}/g, (f) => fecha(f)).replace(/(\d{2})\/(\d{2})\/(\d{4})/g, (_, d, m, a) => fecha(`${a}-${m}-${d}`));

/** Fecha ISO (AAAA-MM-DD) a texto local sin desplazamiento de zona horaria. */
export function fecha(valor: string | null | undefined) {
  if (!valor) return "—";
  const [a, m, d] = valor.slice(0, 10).split("-").map(Number);
  // Compacta («11 ene 2027») y con espacios duros: no se parte en las tablas.
  return `${d}\u00a0${MESES_CORTOS[m - 1]}\u00a0${a}`;
}

/** Día de hoy en Colombia: «Miércoles, 23 de diciembre». */
export function hoyLargo() {
  const texto = new Date().toLocaleDateString("es-CO", { timeZone: "America/Bogota", weekday: "long", day: "numeric", month: "long" });
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export function fechaHora(valor: string | null | undefined) {
  if (!valor) return "—";
  // Siempre en hora de Colombia, aunque el equipo tenga otra zona.
  const d = new Date(valor);
  const zona = { timeZone: "America/Bogota" };
  return `${fecha(d.toLocaleDateString("en-CA", zona))}, ${d.toLocaleTimeString("es-CO", { ...zona, timeStyle: "short" })}`;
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
