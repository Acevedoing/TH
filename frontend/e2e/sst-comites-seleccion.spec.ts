import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

const sinDesborde = (page: import("@playwright/test").Page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

test("en el celular, el portal de empleo lleva al formulario y no se sale de la pantalla", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await page.goto("/empleos");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  await expect(page).toHaveTitle(/Técnico de mantenimiento industrial/);
  await page.getByRole("button", { name: "Ir al formulario de postulación" }).click();
  await expect(page.getByLabel("Nombres")).toBeInViewport();
  await page.locator('input[name="hoja_vida"]').setInputFiles({ name: "mi-hoja-de-vida.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n%%EOF") });
  await expect(page.getByText("mi-hoja-de-vida.pdf")).toBeVisible();
  expect(await sinDesborde(page)).toBe(true);
});

test("SST, comités y el embudo de selección caben en el celular", async ({ page }) => {
  await ingresar(page, "admin");
  await page.setViewportSize({ width: 390, height: 850 });
  for (const ver of ["examenes", "restricciones", "dotacion", "psicosocial"]) {
    await page.goto(`/sst?ver=${ver}`);
    await expect(page.getByRole("tabpanel")).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await sinDesborde(page), ver).toBe(true);
  }
  await page.goto("/comites");
  await page.getByRole("tab", { name: "Elecciones" }).first().click();
  await expect(page.getByText("Elección de representantes de los trabajadores")).toBeVisible();
  expect(await sinDesborde(page), "comités").toBe(true);
  await page.goto("/seleccion");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  await expect(page.getByRole("region", { name: "Oferta" })).toBeVisible();
  expect(await sinDesborde(page), "embudo").toBe(true);
});

test("una colaboradora vota una sola vez en la elección del comité", async ({ page }) => {
  await ingresar(page, "colaboradora");
  await page.goto("/votaciones");
  await page.getByRole("button", { name: "Votar" }).click();
  const dialogo = page.getByRole("dialog");
  await expect(dialogo.getByRole("button", { name: "Votar" })).toBeDisabled();
  await dialogo.getByRole("radio", { name: "Voto en blanco" }).check();
  await dialogo.getByRole("button", { name: "Votar" }).click();
  await expect(page.getByText("Su voto quedó registrado.")).toBeVisible();
  await expect(page.getByText("Ya votó")).toBeVisible();
  await expect(page.getByRole("button", { name: "Votar" })).toBeHidden();
});
