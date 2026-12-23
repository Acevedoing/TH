import { flushSync } from "react-dom";
import type { NavigateFunction } from "react-router-dom";

export const movimientoReducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Lo que se espera a la pantalla nueva: mientras tanto el navegador no pinta, así que tiene que ser poco. */
const ESPERA_MS = 400;

async function aparece(selector: string) {
  const limite = performance.now() + ESPERA_MS;
  while (!document.querySelector(selector) && performance.now() < limite) await new Promise((r) => setTimeout(r, 16));
}

/**
 * Abre la ficha llevando el avatar de la lista hasta su portada (View Transitions).
 * Sin soporte del navegador, sin avatar o con «reducir movimiento», navega como siempre.
 */
export function abrirConAvatar(navegar: NavigateFunction, ruta: string, avatar: HTMLElement | null | undefined) {
  if (!avatar || !document.startViewTransition || movimientoReducido()) {
    navegar(ruta);
    return;
  }
  avatar.style.viewTransitionName = "avatar-persona";
  const t = document.startViewTransition(async () => {
    avatar.style.viewTransitionName = "";
    flushSync(() => navegar(ruta));
    await aparece("[data-avatar-ficha]");
  });
  // El navegador puede omitir la animación (otra pestaña, otra transición): la navegación ya ocurrió.
  t.ready.catch(() => {});
  t.finished.catch(() => {});
}
