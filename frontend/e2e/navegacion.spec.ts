import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("el menú se pliega y la búsqueda global lleva a una pantalla", async ({ page }) => {
  await ingresar(page, "admin");
  const menu = page.getByRole("navigation", { name: "Menú principal" });
  await page.getByRole("button", { name: "Plegar menú" }).click();
  await menu.getByRole("button", { name: "Contratación" }).click();
  await page.getByRole("menuitem", { name: "Contratos", exact: true }).click();
  await expect(page).toHaveURL(/\/contratos$/);
  await page.reload();
  await page.getByRole("button", { name: "Expandir menú" }).click();
  // Al desplegarse muestra la categoría de la pantalla abierta.
  await expect(menu.getByRole("link", { name: "Contratos", exact: true })).toHaveAttribute("aria-current", "page");

  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: /Nombre, documento/ }).or(page.getByPlaceholder("Nombre, documento o pantalla…")).first().fill("auditor");
  await expect(page.getByRole("option", { name: /Auditoría/ })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/auditoria$/);
});

test("en el celular, «Más» reúne las opciones permitidas y la cuenta permite salir", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.setViewportSize({ width: 390, height: 780 });
  const barra = page.getByRole("navigation", { name: "Accesos rápidos" });
  await expect(barra.getByRole("link")).toHaveCount(4);
  await barra.getByRole("button", { name: "Más" }).click();
  const panel = page.getByRole("dialog", { name: "Más opciones" });
  await expect(panel.getByRole("link", { name: "Usuarios y roles" })).toHaveCount(0);
  await expect(panel.getByRole("button", { name: "Configuración" })).toHaveCount(0);
  await panel.getByRole("link", { name: "Mi ficha" }).click();
  await expect(panel).toHaveCount(0);
  await expect(page).toHaveURL(/\/colaboradores\//);
  await page.getByRole("button", { name: "Mi cuenta" }).click();
  await page.getByRole("menuitem", { name: "Cerrar sesión" }).click();
  await expect(page.getByRole("button", { name: "Ingresar" })).toBeVisible();
});

test("un acceso de la portada abre el diálogo una sola vez", async ({ page }) => {
  await ingresar(page, "admin");
  await page.getByRole("main").getByRole("link", { name: "Contrato", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Nuevo contrato" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Contratos" })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
