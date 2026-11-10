/** Cliente HTTP de la API. El access token vive solo en memoria; el refresh va en cookie httpOnly. */

export class ApiError extends Error {
  constructor(
    public status: number,
    public codigo: string,
    mensaje: string,
    public detalle?: unknown,
  ) {
    super(mensaje);
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

interface Opciones {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Query;
}

const BASE = "/api/v1";
let accessToken: string | null = null;
let refrescoEnCurso: Promise<boolean> | null = null;
let alExpirarSesion: (() => void) | null = null;

export function establecerToken(token: string | null) {
  accessToken = token;
}

export function alExpirar(fn: () => void) {
  alExpirarSesion = fn;
}

/**
 * Renueva el access token con la cookie de refresh. Es de una sola ejecución a la vez: el backend
 * detecta el reuso de un refresh ya rotado y cierra la sesión, así que dos renovaciones simultáneas
 * con la misma cookie no pueden ocurrir.
 */
export function refrescarSesion(): Promise<boolean> {
  refrescoEnCurso ??= fetch(`${BASE}/auth/refresh`, { method: "POST", credentials: "include" })
    .then(async (r) => {
      if (!r.ok) {
        accessToken = null;
        return false;
      }
      accessToken = (await r.json()).access_token;
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refrescoEnCurso = null;
    });
  return refrescoEnCurso;
}

function construirUrl(ruta: string, query?: Query) {
  const url = new URL(BASE + ruta, window.location.origin);
  for (const [clave, valor] of Object.entries(query ?? {})) {
    if (valor !== undefined && valor !== null && valor !== "") url.searchParams.set(clave, String(valor));
  }
  return url;
}

function mensajeValidacion(detalle: unknown): string {
  if (!Array.isArray(detalle)) return "Datos inválidos";
  return detalle
    .map((d: { loc?: unknown[]; msg?: string }) => {
      const campo = d.loc?.filter((p) => p !== "body").join(".");
      const msg = (d.msg ?? "").replace(/^Value error, /, "");
      return campo ? `${campo}: ${msg}` : msg;
    })
    .join(" · ");
}

export async function api<T>(ruta: string, opciones: Opciones = {}, reintentar = true): Promise<T> {
  const { method = "GET", body, query } = opciones;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  const r = await fetch(construirUrl(ruta, query), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "include",
  });

  if (r.status === 401 && reintentar && !ruta.startsWith("/auth/login")) {
    if (await refrescarSesion()) return api<T>(ruta, opciones, false);
    alExpirarSesion?.();
  }
  if (!r.ok) {
    const cuerpo = await r.json().catch(() => null);
    if (cuerpo?.error) throw new ApiError(r.status, cuerpo.error.codigo, cuerpo.error.mensaje, cuerpo.error.detalle);
    if (r.status === 422 && cuerpo?.detail) {
      throw new ApiError(422, "validacion", mensajeValidacion(cuerpo.detail), cuerpo.detail);
    }
    throw new ApiError(r.status, "error", `Error ${r.status} en el servidor`);
  }
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}

/** Descarga un archivo autenticado (exportaciones) y lo entrega al navegador. */
export async function descargar(ruta: string, query?: Query, reintentar = true): Promise<void> {
  const r = await fetch(construirUrl(ruta, query), {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    credentials: "include",
  });
  if (r.status === 401 && reintentar && (await refrescarSesion())) return descargar(ruta, query, false);
  if (!r.ok) {
    const cuerpo = await r.json().catch(() => null);
    throw new ApiError(r.status, cuerpo?.error?.codigo ?? "error", cuerpo?.error?.mensaje ?? `Error ${r.status}`);
  }
  const nombre = /filename="([^"]+)"/.exec(r.headers.get("content-disposition") ?? "")?.[1] ?? "archivo";
  const url = URL.createObjectURL(await r.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  enlace.click();
  URL.revokeObjectURL(url);
}

/** Envía un formulario multipart (carga de archivos) con la misma sesión que `api`. */
export async function subirArchivo<T>(ruta: string, formulario: FormData, reintentar = true): Promise<T> {
  const r = await fetch(BASE + ruta, {
    method: "POST",
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    body: formulario,
    credentials: "include",
  });
  if (r.status === 401 && reintentar && (await refrescarSesion())) return subirArchivo<T>(ruta, formulario, false);
  if (!r.ok) {
    const cuerpo = await r.json().catch(() => null);
    if (cuerpo?.error) throw new ApiError(r.status, cuerpo.error.codigo, cuerpo.error.mensaje, cuerpo.error.detalle);
    throw new ApiError(r.status, "validacion", r.status === 422 ? mensajeValidacion(cuerpo?.detail) : `Error ${r.status}`);
  }
  return (await r.json()) as T;
}

/** Abre un archivo autenticado en una pestaña nueva (sin guardarlo en disco). */
export async function abrirArchivo(ruta: string, query?: Query, reintentar = true): Promise<void> {
  const ventana = window.open("", "_blank");
  try {
    const r = await fetch(construirUrl(ruta, query), {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      credentials: "include",
    });
    if (r.status === 401 && reintentar && (await refrescarSesion())) {
      ventana?.close();
      return abrirArchivo(ruta, query, false);
    }
    if (!r.ok) {
      const cuerpo = await r.json().catch(() => null);
      throw new ApiError(r.status, cuerpo?.error?.codigo ?? "error", cuerpo?.error?.mensaje ?? `Error ${r.status}`);
    }
    const url = URL.createObjectURL(await r.blob());
    if (ventana) ventana.location.href = url;
    else window.open(url, "_blank");
  } catch (error) {
    ventana?.close();
    throw error;
  }
}

