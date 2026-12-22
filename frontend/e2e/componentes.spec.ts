import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("los formularios muestran sus valores iniciales y conservan lo escrito", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/contratos");
  await page.getByRole("button", { name: "Nuevo contrato" }).click();
  const dialogo = page.getByRole("dialog", { name: "Nuevo contrato" });
  await expect(dialogo.getByLabel("Horas semanales")).toHaveValue("42");
  await dialogo.getByLabel("Salario mensual (COP)").fill("2500000");
  await dialogo.getByLabel("Tipo de contrato").selectOption({ label: "Término fijo" });
  await expect(dialogo.getByLabel("Salario mensual (COP)")).toHaveValue("2500000");
  await expect(dialogo.getByLabel("Horas semanales")).toHaveValue("42");
  await page.keyboard.press("Escape");
  await expect(dialogo).toHaveCount(0);
});

test("en el celular las tablas se muestran como tarjetas, sin desplazamiento lateral", async ({ page }) => {
  await ingresar(page, "admin");
  await page.setViewportSize({ width: 390, height: 780 });
  await page.goto("/colaboradores");
  const fila = page.getByRole("row").filter({ hasText: "Laura" }).first();
  await expect(fila).toBeVisible();
  const caja = await fila.boundingBox();
  expect(caja!.x + caja!.width).toBeLessThanOrEqual(390);
  await fila.focus();
  await page.keyboard.press("Enter");
  // La fila abre el resumen en un panel, sin salir de la lista; de ahí se pasa al expediente.
  const panel = page.getByRole("dialog", { name: /Resumen de Laura/ });
  await expect(panel.getByText("Jefe inmediato")).toBeVisible();
  await panel.getByRole("link", { name: "Abrir expediente" }).click();
  await expect(page).toHaveURL(/\/colaboradores\/[0-9a-f-]+/);
  await page.getByRole("combobox", { name: "Sección" }).selectOption({ label: "Datos personales" });
  await expect(page).toHaveURL(/seccion=datos/);
  await expect(page.getByRole("tabpanel", { name: "Datos personales" })).toBeVisible();
});

test("el directorio abre el resumen y se cierra sin perder la lista", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.goto("/directorio");
  await page.getByRole("button", { name: /Laura/ }).first().click();
  const panel = page.getByRole("dialog", { name: /Resumen de/ });
  await expect(panel).toBeVisible();
  await panel.getByRole("button", { name: "Cerrar" }).click();
  await expect(panel).toBeHidden();
  await expect(page.getByRole("heading", { name: "Directorio" })).toBeVisible();
});

test("un diálogo sobre otro recibe el foco y al cancelarlo se conserva el primero", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/seleccion");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  await page.getByRole("button", { name: /Mateo Rincón Vargas/ }).click();
  const ficha = page.getByRole("dialog", { name: "Mateo Rincón Vargas" });
  await ficha.getByRole("button", { name: "Descartar" }).click();
  const motivo = page.getByRole("dialog", { name: "Descartar candidato" });
  await expect(motivo.getByRole("textbox").first()).toBeFocused();
  await page.keyboard.type("No cumple");
  await expect(motivo.getByRole("textbox").first()).toHaveValue("No cumple");
  await page.keyboard.press("Escape");
  await expect(motivo).toHaveCount(0);
  await expect(ficha).toBeVisible();
});
