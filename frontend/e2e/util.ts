import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, type Page } from "@playwright/test";

// Credenciales generadas por el servidor de pruebas en backend/.env.e2e (nunca en el código).
function leerEnv(): Record<string, string> {
  const texto = readFileSync(path.resolve(import.meta.dirname, "../../backend/.env.e2e"), "utf-8");
  return Object.fromEntries(texto.split(/\r?\n/).filter((l) => l.includes("=") && !l.startsWith("#")).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)]));
}

function credenciales(quien: "admin" | "colaboradora") {
  const env = leerEnv();
  return quien === "admin"
    ? { email: env.ADMIN_EMAIL, password: env.ADMIN_PASSWORD }
    : { email: env.DEMO_COLABORADOR_EMAIL, password: env.DEMO_COLABORADOR_PASSWORD };
}

export async function ingresar(page: Page, quien: "admin" | "colaboradora") {
  const { email, password } = credenciales(quien);
  await page.goto("/login");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page.getByRole("navigation", { name: "Menú principal" })).toBeVisible();
}

/** Cierra la sesión desde el botón de la cuenta (computador). */
export async function salir(page: Page) {
  await page.getByRole("banner").getByRole("button", { name: /Administrador Demo|Laura/ }).click();
  await page.getByRole("menuitem", { name: "Cerrar sesión" }).click();
}

/** Fecha ISO (aaaa-mm-dd) de un lunes a varias semanas de hoy: siempre día hábil y futura. */
export function lunesEnSemanas(semanas: number) {
  const d = new Date();
  d.setDate(d.getDate() + 7 * semanas + ((8 - d.getDay()) % 7 || 7));
  return d.toISOString().slice(0, 10);
}

export function sumarDias(iso: string, dias: number) {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + dias);
  return d.toISOString().slice(0, 10);
}
