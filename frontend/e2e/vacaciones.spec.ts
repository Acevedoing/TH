import { expect, test } from "@playwright/test";
import { ingresar, lunesEnSemanas, sumarDias } from "./util";

test("la colaboradora solicita vacaciones y Talento Humano las aprueba desde «Mis pendientes»", async ({ page }) => {
  const desde = lunesEnSemanas(6);
  await ingresar(page, "colaboradora");
  await page.goto("/novedades");
  await page.getByRole("button", { name: "Solicitar" }).click();
  const dialogo = page.getByRole("dialog");
  await dialogo.getByLabel("Tipo de novedad").selectOption({ label: "Vacaciones" });
  await dialogo.getByLabel("Desde").fill(desde);
  await dialogo.getByLabel("Hasta").fill(sumarDias(desde, 2));
  await dialogo.getByLabel("Motivo u observación").fill("Viaje familiar");
  await dialogo.getByRole("button", { name: "Registrar" }).click();
  await expect(dialogo).toBeHidden();
  await expect(page.getByText("Viaje familiar").or(page.getByText("Pendiente").first())).toBeVisible();
  await page.getByRole("button", { name: "Cerrar sesión" }).click();

  await ingresar(page, "admin");
  await page.goto("/pendientes");
  const item = page.getByRole("listitem").filter({ hasText: "Laura Gómez Ruiz: Vacaciones" });
  await expect(item).toBeVisible();
  await item.getByRole("button", { name: "Aprobar" }).click();
  await expect(item).toHaveCount(0);

  await page.goto("/novedades");
  await page.getByRole("tab", { name: "Todas" }).click();
  const fila = page.getByRole("row").filter({ hasText: "Laura Gómez Ruiz" }).filter({ hasText: "Vacaciones" });
  await expect(fila.getByText("aprobada", { exact: true })).toBeVisible();
});
