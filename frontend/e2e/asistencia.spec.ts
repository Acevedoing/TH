import { expect, test } from "@playwright/test";
import { ingresar } from "./util";

test("el jefe aprueba una jornada con horas de más y quedan como horas extra", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/jornadas");
  // Los datos de demostración traen jornadas de la última semana con tiempo por encima de lo pactado.
  const fila = page.getByRole("row").filter({ hasText: "Por aprobar" }).filter({ has: page.getByText(/\d h$/) }).first();
  await expect(fila).toBeVisible();
  const colaborador = (await fila.getByRole("cell").first().innerText()).trim();
  await fila.getByRole("button", { name: "Aprobar" }).click();
  const dialogo = page.getByRole("dialog", { name: "Aprobar jornada" });
  await expect(dialogo.getByText("por encima de la jornada")).toBeVisible();
  await dialogo.getByRole("button", { name: "Autorizar horas extra" }).click();
  await expect(dialogo).toBeHidden();

  await page.goto("/horas");
  const registro = page.getByRole("row").filter({ hasText: colaborador }).filter({ hasText: "Extra" });
  await expect(registro.first()).toBeVisible();
  await expect(registro.first().getByText(/HED/)).toBeVisible();
});
