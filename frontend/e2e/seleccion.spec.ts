import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("un candidato se postula en el portal y Talento Humano lo pasa a entrevista", async ({ page }) => {
  const documento = String(1040000000 + Math.floor(Math.random() * 9_000_000));
  await page.goto("/empleos");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  await page.getByLabel("Nombres").fill("Camilo");
  await page.getByLabel("Apellidos").fill("Prueba Automática");
  await page.getByLabel("Número de documento").fill(documento);
  await page.getByLabel("Correo electrónico").fill(`camilo.${documento}@correo.com`);
  await page.getByLabel("Celular").fill("3005556677");
  await page.locator('input[name="hoja_vida"]').setInputFiles({ name: "hv.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n% hv\n%%EOF") });
  await page.getByLabel(/Autorizo el tratamiento de mis datos personales/).check();
  await page.getByRole("button", { name: "Enviar postulación" }).click();
  await expect(page.getByText("¡Postulación enviada!")).toBeVisible();

  await ingresar(page, "admin");
  await page.goto("/seleccion");
  await page.getByRole("link", { name: /Técnico de mantenimiento industrial/ }).click();
  const recibidas = page.getByRole("region", { name: "Recibidas" });
  await recibidas.getByRole("button", { name: /^Camilo Prueba Automática/ }).click();
  const ficha = page.getByRole("dialog", { name: "Camilo Prueba Automática" });
  await expect(ficha.getByText(`CC ${documento}`)).toBeVisible();
  await ficha.getByLabel("Mover a la etapa").selectOption({ label: "Entrevista" });
  await page.keyboard.press("Escape");
  await expect(ficha).toBeHidden();
  await expect(page.getByRole("region", { name: "Entrevista" }).getByRole("button", { name: /^Camilo Prueba Automática/ })).toBeVisible();
});
