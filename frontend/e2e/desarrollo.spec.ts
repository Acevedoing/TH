import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("la colaboradora responde una encuesta anónima calificando con la escala", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.goto("/mis-encuestas");
  await page.getByRole("button", { name: "Responder" }).first().click();
  const dialogo = page.getByRole("dialog");
  const enviar = dialogo.getByRole("button", { name: "Enviar respuestas" });
  await expect(enviar).toBeDisabled();
  await expect(dialogo.getByText(/Faltan \d+ respuestas/)).toBeVisible();
  for (const escala of await dialogo.getByRole("group").all()) {
    const cuatro = escala.getByRole("button", { name: "4", exact: true });
    await cuatro.click();
    await expect(cuatro).toHaveAttribute("aria-pressed", "true");
  }
  await enviar.click();
  await expect(page.getByText("Su respuesta quedó registrada")).toBeVisible();
});

test("en el celular el detalle de una sesión de formación cabe en la pantalla", async ({ page }) => {
  await ingresar(page, "admin");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/formacion?ver=sesiones");
  await page.getByText("Trabajo seguro en alturas").first().click();
  await expect(page.getByRole("button", { name: "Asistencia manual" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
