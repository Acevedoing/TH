import { expect, test, type Page } from "@playwright/test";
import { ingresar } from "./util";

const etapa = (page: Page, nombre: string) => page.getByRole("region", { name: nombre });
const tarjeta = (page: Page, en: string) => etapa(page, en).getByRole("button", { name: /^Mateo Rincón Vargas/ });

test("un candidato cambia de etapa arrastrándolo o con la flecha, y contratar pide los datos del contrato", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/seleccion");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  await expect(tarjeta(page, "Recibidas")).toBeVisible();

  await tarjeta(page, "Recibidas").dragTo(etapa(page, "Pruebas"));
  await expect(tarjeta(page, "Pruebas")).toBeVisible();
  await page.reload();
  await expect(tarjeta(page, "Pruebas")).toBeVisible();

  // Con teclado, el foco sigue a la tarjeta hasta la etapa nueva.
  await page.getByRole("button", { name: "Pasar a Oferta: Mateo Rincón Vargas" }).press("Enter");
  await expect(tarjeta(page, "Oferta")).toBeVisible();
  await expect(page.getByRole("button", { name: "Pasar a Contratados: Mateo Rincón Vargas" })).toBeFocused();

  // Soltarlo en Contratados no lo contrata: abre el formulario.
  await tarjeta(page, "Oferta").dragTo(etapa(page, "Contratados"));
  const ficha = page.getByRole("dialog", { name: "Mateo Rincón Vargas" });
  await expect(ficha.getByLabel("Salario mensual")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(ficha).toBeHidden();
  await expect(tarjeta(page, "Oferta")).toBeVisible();

  // Si el servidor no acepta el cambio, la tarjeta vuelve a su etapa.
  await page.route("**/estado", (r) => r.fulfill({ status: 422, json: { error: { codigo: "regla_negocio", mensaje: "No se puede mover" } } }));
  await tarjeta(page, "Oferta").dragTo(etapa(page, "Recibidas"));
  await expect(page.getByText("No se puede mover")).toBeVisible();
  await expect(tarjeta(page, "Oferta")).toBeVisible();
  await page.unroute("**/estado");

  await tarjeta(page, "Oferta").dragTo(etapa(page, "Recibidas"));
  await expect(tarjeta(page, "Recibidas")).toBeVisible();
});

test("la ficha muestra el avance del expediente y lleva a lo que falta", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.goto("/");
  await page.getByRole("navigation").first().getByRole("link", { name: "Mi ficha" }).click();
  await expect(page.getByRole("img", { name: /^Expediente: \d de \d partes completas$/ })).toBeVisible();
  const falta = page.getByRole("link", { name: "Formación académica" });
  await falta.click();
  await expect(page).toHaveURL(/seccion=hoja/);
  await expect(page.getByRole("tabpanel", { name: "Hoja de vida" })).toBeVisible();
});

test("el calendario muestra el mes con sus festivos aunque no haya ausencias", async ({ page }) => {
  await ingresar(page, "admin");
  await page.route("**/tiempos/ausencias*", (r) => r.fulfill({ json: [] }));
  await page.goto("/calendario");
  await expect(page.getByText("Sin ausencias")).toBeVisible();
  await expect(page.locator('time[aria-current="date"]')).toBeVisible();
  for (let i = new Date().getMonth(); i < 11; i++) await page.getByRole("button", { name: "Mes siguiente" }).click();
  await expect(page.getByText(/^Diciembre/)).toBeVisible();
  await expect(page.getByText("Navidad").first()).toBeVisible();
});
