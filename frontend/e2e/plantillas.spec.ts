import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("Talento Humano genera un contrato desde la plantilla y lo envía a firma", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/contratos");
  await page.getByRole("row").filter({ hasText: "Laura" }).first().click();
  await page.getByRole("button", { name: "Generar documento", exact: true }).click();
  const generar = page.getByRole("dialog", { name: "Generar documento", exact: true });
  await generar.getByLabel("Plantilla").selectOption({ label: "Contrato de trabajo" });
  // El representante legal ya trae su valor fijo; la dirección solo se pide si no está en la ficha.
  await expect(generar.getByLabel(/^Representante legal/)).toHaveValue("Carlos Demo Andino");
  const direccion = generar.getByLabel("Dirección de residencia");
  if (await direccion.isVisible()) await direccion.fill("Calle 10 # 20-30");
  await generar.getByRole("button", { name: "Generar borrador" }).click();
  await expect(generar).toBeHidden();

  const fila = page.getByRole("row").filter({ hasText: "Borrador" });
  await expect(fila.getByText("Plantilla: Contrato de trabajo (versión 1)")).toBeVisible();
  const [word] = await Promise.all([page.waitForEvent("download"), fila.getByRole("button", { name: "Word" }).click()]);
  expect(word.suggestedFilename()).toMatch(/^Contrato de trabajo - Laura.*\.docx$/);

  await fila.getByRole("button", { name: "Pasar al expediente" }).click();
  const archivar = page.getByRole("dialog", { name: "Pasar al expediente" });
  await expect(archivar.getByRole("button", { name: "Pasar al expediente" })).toBeEnabled();
  // Sin LibreOffice en el servidor se pide el PDF hecho a mano.
  const pdf = archivar.locator('input[type="file"]');
  if (await pdf.count()) await pdf.setInputFiles({ name: "contrato.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n% contrato\n%%EOF") });
  await archivar.getByRole("button", { name: "Pasar al expediente" }).click();
  await expect(page.getByText("Firma pendiente")).toBeVisible();
});
