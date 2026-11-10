import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: {
    port: 5173,
    // Mismo origen para la API: la cookie del refresh token (SameSite=strict) funciona sin CORS.
    proxy: { "/api": "http://localhost:8000" },
  },
});
