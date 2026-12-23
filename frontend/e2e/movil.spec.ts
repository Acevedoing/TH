import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test.describe("en el celular", () => {
  // El punto de marcación de la demo.
  test.use({ geolocation: { latitude: 4.6097, longitude: -74.0817 }, permissions: ["geolocation"] });

  test("marcar entrada confirma y no deja marcar la salida con un segundo toque", async ({ page }) => {
    await ingresar(page, "colaboradora");
    await page.setViewportSize({ width: 390, height: 780 });
    await page.getByRole("navigation", { name: "Accesos rápidos" }).getByRole("link", { name: "Marcar" }).click();
    await expect(page.getByText("Fuera", { exact: true })).toBeVisible();
    await expect(page.getByText(/Sus coordenadas no se guardan/)).toBeVisible();
    await page.getByRole("button", { name: "Marcar entrada" }).click();
    const confirmacion = page.getByRole("button", { name: /^Entrada \d\d:\d\d$/ });
    await expect(confirmacion).toBeVisible();
    await expect(confirmacion).toBeDisabled();
    await expect(page.getByRole("status").filter({ hasText: "Entrada registrada" })).toBeVisible();
    await expect(page.getByText(/^Dentro desde/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Marcar salida" })).toBeEnabled();
  });
});

test("el avatar lleva a la ficha y «atrás» vuelve al resumen", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/colaboradores");
  await page.getByRole("row", { name: /Laura/ }).click();
  await page.getByRole("dialog", { name: /Resumen de Laura/ }).getByRole("link", { name: "Abrir expediente" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /Laura/ })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.goBack();
  // Vuelve a donde estaba: la lista con el resumen abierto.
  const panel = page.getByRole("dialog", { name: /Resumen de Laura/ });
  await panel.getByRole("button", { name: "Cerrar" }).click();
  await expect(panel).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1, name: "Colaboradores" })).toBeVisible();
});
