import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("cada rol ve solo su menú y sus pantallas", async ({ page }) => {
  await ingresar(page, "admin");
  const menu = page.getByRole("navigation", { name: "Menú principal" });
  await expect(menu.getByRole("link", { name: "Usuarios y roles" })).toBeVisible();
  await expect(menu.getByRole("link", { name: "Colaboradores" })).toBeVisible();
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page).toHaveURL(/\/login/);

  await ingresar(page, "colaboradora");
  await expect(page.getByRole("heading", { name: "Hola, Laura" })).toBeVisible();
  await expect(menu.getByRole("link", { name: "Mi ficha" })).toBeVisible();
  await expect(menu.getByRole("link", { name: "Usuarios y roles" })).toHaveCount(0);
  await page.goto("/usuarios");
  await expect(page.getByText("No tiene permiso para ver esta sección.")).toBeVisible();
});

test("sin sesión la aplicación pide ingresar, pero el portal de empleo es público", async ({ page }) => {
  await page.goto("/colaboradores");
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/empleos");
  await expect(page.getByRole("heading", { name: "Vacantes abiertas" })).toBeVisible();
  await expect(page.getByRole("link", { name: /Técnico de mantenimiento industrial/ })).toBeVisible();
});
