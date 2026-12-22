import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  build: {
    rollupOptions: {
      output: {
        // React, rutas y consultas cambian poco: en archivo aparte siguen en la caché del navegador al publicar una versión.
        manualChunks: (id) => (/node_modules|th-front-nm/.test(id) && /[\\/](react|react-dom|scheduler|react-router|react-router-dom|@tanstack[\\/][^\\/]+)[\\/]/.test(id) ? "base" : undefined),
      },
    },
  },
  server: {
    port: Number(process.env.WEB_PUERTO ?? 5173),
    // Mismo origen para la API: la cookie del refresh token (SameSite=strict) funciona sin CORS.
    // API_URL: otra API (p. ej. la de las pruebas de punta a punta).
    proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" },
  },
});
