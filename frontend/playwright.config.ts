import { defineConfig, devices } from "@playwright/test";

// Pruebas de punta a punta: levantan una API con base SQLite nueva y datos de demostración
// (backend/scripts/e2e_servidor.py) y el frontend en modo desarrollo apuntando a ella.
const python = process.env.E2E_PYTHON ?? "python";
const API = "http://127.0.0.1:8100";
const WEB = "http://localhost:5174";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1, // comparten una base: un escenario a la vez
  retries: process.env.CI ? 1 : 0,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI ? [["list"], ["github"], ["html", { open: "never" }]] : "list",
  use: { baseURL: WEB, locale: "es-CO", timezoneId: "America/Bogota", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    { command: `${python} -m scripts.e2e_servidor 8100`, cwd: "../backend", url: `${API}/api/v1/publico/empleos`, timeout: 180_000, reuseExistingServer: false },
    { command: "npm run dev -- --port 5174 --strictPort", url: WEB, env: { API_URL: API }, timeout: 60_000, reuseExistingServer: false },
  ],
});
