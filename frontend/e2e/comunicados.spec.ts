import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("la colaboradora confirma un comunicado obligatorio y sale de sus pendientes", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.goto("/pendientes");
  const pendiente = page.getByText("Confirmar lectura: Actualización del reglamento interno de trabajo");
  await expect(pendiente).toBeVisible();

  await page.goto("/comunicados");
  await page.getByRole("button", { name: "Leí y entendí" }).click();
  await expect(page.getByText(/Confirmó la lectura el/)).toBeVisible();

  await page.goto("/pendientes");
  await expect(page.getByRole("heading", { name: "Mis pendientes" })).toBeVisible();
  await expect(pendiente).toHaveCount(0);
});
