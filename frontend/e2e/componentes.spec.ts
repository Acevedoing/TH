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
  await page.getByRole("main").getByRole("button", { name: /Laura/ }).first().click();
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
  await page.getByRole("button", { name: /^Mateo Rincón Vargas/ }).click();
  const ficha = page.getByRole("dialog", { name: "Mateo Rincón Vargas" });
  await ficha.getByRole("button", { name: "Descartar" }).click();
  const motivo = page.getByRole("dialog", { name: "Descartar candidato" });
  await expect(motivo.getByRole("textbox").first()).toBeFocused();
  await page.keyboard.type("No cumple");
  await expect(motivo.getByRole("textbox").first()).toHaveValue("No cumple");
  await page.keyboard.press("Escape");
  await expect(motivo).toHaveCount(0);
  await expect(ficha).toBeVisible();
  await expect(ficha.getByRole("button", { name: "Descartar" })).toBeFocused();
});

test("los filtros de estado muestran su cantidad y filtran la lista", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/contratos");
  const estado = page.getByRole("group", { name: "Estado" });
  const vigentes = estado.getByRole("button", { name: /^Vigentes \d+$/ });
  await expect(vigentes).toHaveAttribute("aria-pressed", "true");
  for (const boton of [vigentes, estado.getByRole("button", { name: /^Todos \d+$/ })]) {
    await boton.click();
    await expect(boton).toHaveAttribute("aria-pressed", "true");
    const cantidad = Number((await boton.innerText()).match(/\d+/)![0]);
    expect(cantidad).toBeGreaterThan(0);
    await expect(page.locator("tbody").getByRole("row")).toHaveCount(cantidad);
  }
});

test("los accesos de la fila abren el expediente sin abrir el resumen", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/colaboradores");
  await page.getByRole("link", { name: /^Expediente de Laura/ }).click();
  await expect(page).toHaveURL(/\/colaboradores\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("una búsqueda sin resultados ofrece limpiar los filtros", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/colaboradores");
  const buscar = page.getByLabel("Buscar colaboradores");
  await buscar.fill("zzzz");
  await expect(page.getByText("Sin resultados")).toBeVisible();
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await expect(buscar).toHaveValue("");
  await expect(page.getByRole("row").filter({ hasText: "Laura" }).first()).toBeVisible();
});

test("una lista vacía invita a crear el primer registro", async ({ page }) => {
  await ingresar(page, "admin");
  await page.route(/\/api\/v1\/contratos(\?|$)/, (r) => r.fulfill({ json: [] }));
  await page.goto("/contratos");
  await expect(page.getByText("Sin contratos")).toBeVisible();
  await page.getByRole("button", { name: "Crear contrato" }).click();
  await expect(page.getByRole("dialog", { name: "Nuevo contrato" })).toBeVisible();
});
