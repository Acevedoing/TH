import { createPresenceComponent, motionTokens } from "@fluentui/react-components";
import type { ComponentProps, ReactNode } from "react";

/*
 * Movimiento de la aplicación: entradas de 150 a 250 ms y salidas más cortas.
 * Con «reducir movimiento» en el sistema, Fluent omite estas animaciones.
 */
const ENTRA = motionTokens.curveDecelerateMid;
const SALE = motionTokens.curveAccelerateMin;

/** Superficies ancladas (menús, avisos, ayudas): crecen desde 0,95. Se suma al `transform` con que Fluent las ubica. */
const Crecer = createPresenceComponent({
  enter: [
    { keyframes: [{ opacity: 0 }, { opacity: 1 }], duration: 150, easing: ENTRA },
    { keyframes: [{ transform: "scale(0.95)" }, { transform: "scale(1)" }], duration: 180, easing: ENTRA, composite: "add" },
  ],
  exit: [
    { keyframes: [{ opacity: 1 }, { opacity: 0 }], duration: 100, easing: SALE },
    { keyframes: [{ transform: "scale(1)" }, { transform: "scale(0.95)" }], duration: 100, easing: SALE, composite: "add" },
  ],
});

const CrecerDialogo = createPresenceComponent({
  enter: { keyframes: [{ opacity: 0, transform: "scale(0.95)" }, { opacity: 1, transform: "scale(1)" }], duration: 220, easing: ENTRA },
  exit: { keyframes: [{ opacity: 1, transform: "scale(1)" }, { opacity: 0, transform: "scale(0.97)" }], duration: 130, easing: SALE },
});

/** Paneles que entran desde la derecha. */
const Deslizar = createPresenceComponent({
  enter: { keyframes: [{ opacity: 0, transform: "translateX(100%)" }, { opacity: 1, transform: "translateX(0)" }], duration: 250, easing: ENTRA },
  exit: { keyframes: [{ opacity: 1, transform: "translateX(0)" }, { opacity: 0, transform: "translateX(100%)" }], duration: 170, easing: SALE },
});

const Desplegar = createPresenceComponent(({ element }) => {
  const abierto = { height: `${element.scrollHeight}px`, opacity: 1, overflow: "hidden" };
  const cerrado = { height: "0px", opacity: 0, overflow: "hidden" };
  return {
    enter: { keyframes: [cerrado, abierto], duration: 200, easing: ENTRA },
    exit: { keyframes: [abierto, cerrado], duration: 150, easing: SALE },
  };
});

/** Para la propiedad `surfaceMotion` de Popover y Menu, Dialog y Drawer. */
const ranura = (Movimiento: typeof Crecer) => ({ children: (_: unknown, p: ComponentProps<typeof Crecer>) => <Movimiento {...p} /> });
export const movimientoGlobo = ranura(Crecer);
export const movimientoDialogo = ranura(CrecerDialogo);
export const movimientoPanel = ranura(Deslizar);

/** Contenido que se abre y se cierra; cerrado no está en la página. */
export function Plegable({ abierto, children }: { abierto: boolean; children: ReactNode }) {
  return (
    <Desplegar visible={abierto} unmountOnExit>
      <div>{children}</div>
    </Desplegar>
  );
}
