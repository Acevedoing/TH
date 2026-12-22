import { expect, test, type Page } from "@playwright/test";
import { ingresar } from "./util";

const sinDesborde = (page: Page) => expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);

test("la colaboradora firma en el celular un documento enviado por Talento Humano", async ({ page, browser }) => {
  await ingresar(page, "admin");
  await page.goto("/documentos");
  await page.getByRole("button", { name: "Cargar documento" }).click();
  const cargar = page.getByRole("dialog", { name: "Cargar documento de la empresa" });
  await cargar.getByLabel("Tipo de documento").selectOption({ label: "Política o reglamento" });
  await cargar.locator('input[type="file"]').setInputFiles({ name: "politica-sst.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n% politica\n%%EOF") });
  await cargar.getByLabel(/^Descripción/).fill("Política de seguridad y salud");
  await cargar.getByRole("button", { name: "Cargar" }).click();
  const fila = page.getByRole("row").filter({ hasText: "Política de seguridad y salud" });
  await fila.getByRole("button", { name: "Enviar a firma" }).click();
  const enviar = page.getByRole("dialog", { name: "Enviar a firma" });
  await enviar.getByLabel(/Laura/).check();
  await enviar.getByRole("button", { name: "Enviar a firma" }).click();
  await expect(page.getByText("1 solicitud de firma enviada")).toBeVisible();

  const contexto = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const celular = await contexto.newPage();
  await ingresar(celular, "colaboradora");
  await celular.setViewportSize({ width: 390, height: 800 });
  await celular.goto("/firmas");
  const tarjeta = celular.locator("div").filter({ hasText: "politica-sst.pdf" }).filter({ has: celular.getByRole("button", { name: "2. Firmar" }) }).last();
  await expect(tarjeta.getByRole("button", { name: "2. Firmar" })).toBeDisabled();
  await sinDesborde(celular);
  const [documento] = await Promise.all([contexto.waitForEvent("page"), tarjeta.getByRole("button", { name: "1. Leer documento" }).click()]);
  await expect(tarjeta.getByRole("button", { name: "Volver a leer" })).toBeVisible();
  await documento.close();

  await tarjeta.getByRole("button", { name: "2. Firmar" }).click();
  const firmar = celular.getByRole("dialog", { name: "Firmar documento" });
  await expect(firmar.getByText("Falta escribir su nombre, dibujar la firma, aceptar el contenido.")).toBeVisible();
  await firmar.getByLabel("Escriba su nombre completo").fill("Laura Gómez Ruiz");
  const lienzo = firmar.getByLabel("Área para firmar");
  await lienzo.scrollIntoViewIfNeeded();
  const caja = (await lienzo.boundingBox())!;
  await celular.mouse.move(caja.x + 40, caja.y + 90);
  await celular.mouse.down();
  await celular.mouse.move(caja.x + 120, caja.y + 40, { steps: 5 });
  await celular.mouse.move(caja.x + 220, caja.y + 100, { steps: 5 });
  await celular.mouse.up();
  await firmar.getByRole("checkbox").check();
  await firmar.getByRole("button", { name: "Firmar", exact: true }).click();
  await expect(firmar).toBeHidden();

  await celular.getByRole("row").filter({ hasText: "politica-sst.pdf" }).getByRole("button", { name: "Constancia" }).click();
  await expect(celular.getByText("El documento no ha cambiado desde que se envió a firma.")).toBeVisible();
  await sinDesborde(celular);
  await contexto.close();
});

test("un retiro muestra lo que falta y se firma un paz y salvo con pendientes", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/ciclo-vida?ver=offboarding");
  await page.getByRole("row").filter({ hasText: "Mateo" }).click();
  await page.getByText(/^Falta para cerrar/).click();
  await expect(page.getByText("Paz y salvo sin firmar: Almacén")).toBeVisible();
  await page.getByRole("link", { name: "Ingresos y retiros" }).last().click();
  await expect(page.getByRole("tab", { name: "Retiros" })).toHaveAttribute("aria-selected", "true");

  await page.goto("/paz-salvo");
  await page.getByText("Almacén").locator("xpath=ancestor::div[.//button][1]").getByRole("button", { name: "Firmar" }).click();
  const dialogo = page.getByRole("dialog", { name: "Paz y salvo de Almacén" });
  await dialogo.getByRole("radio", { name: /^Con pendientes/ }).check();
  await expect(dialogo.getByRole("button", { name: "Firmar" })).toBeDisabled();
  await dialogo.getByLabel("Pendientes", { exact: true }).fill("Falta devolver el carné");
  await dialogo.getByRole("button", { name: "Firmar" }).click();
  await expect(dialogo).toBeHidden();
});

test("las pantallas de configuración y analítica caben en el celular", async ({ page }) => {
  await ingresar(page, "admin");
  await page.setViewportSize({ width: 390, height: 800 });
  for (const [ruta, titulo] of [
    ["/ciclo-vida?ver=plantillas", "Ingresos y retiros"], ["/rotacion", "Rotación y retención"], ["/analitica", "Analítica de personas"], ["/organizacion", "Organización"],
    ["/habeas-data", "Habeas data y entidades"], ["/parametros", "Parámetros legales"], ["/usuarios", "Usuarios y roles"], ["/auditoria", "Auditoría"],
  ]) {
    await page.goto(ruta);
    await expect(page.getByRole("heading", { level: 1, name: titulo })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await sinDesborde(page);
  }
});
