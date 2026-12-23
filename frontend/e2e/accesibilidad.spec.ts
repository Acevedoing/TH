import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { ingresar } from "./util";

// Reglas automáticas WCAG 2.1 A y AA (axe) en todas las pantallas, en computador y celular.
const ADMIN = [
  "/", "/pendientes", "/cambiar-password", "/calendario", "/colaboradores", "/colaboradores/importar", "/directorio", "/organigrama", "/reconocimientos", "/comunicados",
  "/planes-accion", "/contratos", "/contratos/vencimientos", "/contratos/plantillas", "/novedades", "/encuestas", "/ciclo-vida", "/ciclo-vida?ver=offboarding", "/ciclo-vida?ver=plantillas",
  "/paz-salvo", "/rotacion", "/sst", "/desempeno", "/bienestar", "/comites", "/formacion", "/jornadas", "/seleccion", "/analitica", "/documentos", "/incapacidades", "/horas", "/prenomina",
  "/organizacion", "/habeas-data", "/parametros", "/usuarios", "/auditoria",
];
const COLABORADORA = [
  "/", "/pendientes", "/directorio", "/reconocimientos", "/comunicados", "/retroalimentacion", "/uno-a-uno", "/novedades", "/firmas", "/mi-formacion", "/mis-encuestas", "/mis-evaluaciones", "/votaciones", "/marcar",
];
const PUBLICAS = ["/login", "/empleos", "/verificar", "/verificar-laboral"];

// Sin animaciones: a mitad de una entrada los textos son semitransparentes y axe mediría un contraste que no es el final.
test.use({ contextOptions: { reducedMotion: "reduce" } });

async function revisar(page: Page, donde: string) {
  await expect(page.locator("h1").first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  const { violations } = await new AxeBuilder({ page }).exclude("[data-tabster-dummy]") // marcas internas de Fluent para el teclado
    .exclude("[aria-label='Mi cuenta']") // las iniciales del avatar son un adorno, no el nombre del botón
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const faltas = violations.flatMap((v) => v.nodes.map((n) => `${v.id} | ${n.target.join(" ")} | ${n.html.slice(0, 160)} | ${(n.any[0] ?? n.all[0] ?? n.none[0])?.message ?? ""}`));
  expect.soft(faltas, donde).toEqual([]);
}

async function recorrer(page: Page, rutas: string[]) {
  for (const ruta of rutas) {
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto(ruta);
      await revisar(page, `${ruta} a ${width} px`);
    }
  }
}

test("pantallas públicas accesibles", async ({ page }) => {
  await recorrer(page, PUBLICAS);
});

for (let parte = 0; parte < 3; parte++) {
  test(`pantallas de Talento Humano accesibles (${parte + 1} de 3)`, async ({ page }) => {
    test.setTimeout(180_000);
    await ingresar(page, "admin");
    await recorrer(page, ADMIN.filter((_, i) => i % 3 === parte));
  });
}

test("pantallas del colaborador accesibles", async ({ page }) => {
  test.setTimeout(150_000);
  await ingresar(page, "colaboradora");
  await recorrer(page, COLABORADORA);
});

test("detalles, panel y diálogos accesibles", async ({ page }) => {
  test.setTimeout(150_000);
  await ingresar(page, "admin");
  for (const lista of ["/contratos", "/ciclo-vida", "/seleccion"]) {
    await page.goto(lista);
    await (lista === "/seleccion" ? page.locator("tbody a") : page.locator("tbody tr")).first().click();
    await expect(page).not.toHaveURL(new RegExp(`${lista}$`));
    await revisar(page, `detalle de ${lista}`);
  }
  await page.goto("/colaboradores");
  await page.getByRole("row").nth(1).click();
  await page.getByRole("dialog").waitFor();
  await revisar(page, "panel de una persona");
  await page.goto("/colaboradores");
  await page.getByRole("button", { name: /Nuevo colaborador/ }).click();
  await page.getByRole("dialog").waitFor();
  await revisar(page, "diálogo de colaborador");
});

test("se puede llegar al contenido y cambiar de pantalla solo con el teclado", async ({ page }) => {
  await ingresar(page, "admin");
  await page.goto("/");
  await expect(page).toHaveTitle("Inicio · Talento Humano");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Saltar al contenido" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();

  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: /búsqueda|Nombre|buscar/i }).or(page.getByPlaceholder("Nombre, documento o pantalla…")).first().fill("Parámetros");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/parametros$/);
  await expect(page).toHaveTitle("Parámetros legales · Talento Humano");
  await expect(page.getByRole("main")).toBeFocused();
});
