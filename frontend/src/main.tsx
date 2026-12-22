import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/plus-jakarta-sans/wght.css";
import { FluentProvider } from "@fluentui/react-components";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ApiError } from "@/lib/api";
import { Avisos } from "@/components/Avisos";
import { eccosisLightTheme } from "@/theme/eccosisTheme";
import { Aplicacion } from "./Aplicacion";
import "./index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // No reintentar errores de negocio o de permisos: solo fallas de red/servidor.
      retry: (intentos, error) => !(error instanceof ApiError && error.status < 500) && intentos < 2,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {/* Fondo transparente: el de la página lo pone index.css. */}
    <FluentProvider theme={eccosisLightTheme} style={{ background: "transparent" }}>
      <QueryClientProvider client={queryClient}>
        <Aplicacion />
        <Avisos />
      </QueryClientProvider>
    </FluentProvider>
  </StrictMode>,
);

// PWA: solo en la compilación de producción (en desarrollo el service worker interferiría con la recarga en caliente).
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => void navigator.serviceWorker.register("/sw.js"));
}

// Tras publicar una versión nueva, una pestaña abierta puede pedir pantallas que ya no existen:
// se recarga una vez para tomar la versión vigente (la marca evita recargas en bucle).
window.addEventListener("vite:preloadError", () => {
  const ultima = Number(sessionStorage.getItem("th.recarga") ?? 0);
  if (Date.now() - ultima < 30_000) return;
  sessionStorage.setItem("th.recarga", String(Date.now()));
  window.location.reload();
});
