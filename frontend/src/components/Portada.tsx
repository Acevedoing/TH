import { makeStyles, mergeClasses, tokens } from "@fluentui/react-components";
import type { ReactNode } from "react";
import { cn } from "@/lib/formato";

const useEstilos = makeStyles({
  // Sólido o translúcido, nunca con degradado. El blanco contrasta con todos los tonos de la portada.
  claro: {
    color: "#0D2854",
    backgroundColor: "#FFFFFF",
    ":hover": { color: "#0D2854", backgroundColor: "#E8F0FB" },
    ":hover:active": { color: "#0D2854", backgroundColor: "#CCE0F9" },
  },
  vidrio: {
    color: "#FFFFFF",
    backgroundColor: "rgb(255 255 255 / 0.10)",
    borderTopColor: "rgb(255 255 255 / 0.35)",
    borderRightColor: "rgb(255 255 255 / 0.35)",
    borderBottomColor: "rgb(255 255 255 / 0.35)",
    borderLeftColor: "rgb(255 255 255 / 0.35)",
    ":hover": { color: "#FFFFFF", backgroundColor: "rgb(255 255 255 / 0.18)", borderTopColor: "#FFFFFF", borderRightColor: "#FFFFFF", borderBottomColor: "#FFFFFF", borderLeftColor: "#FFFFFF" },
    ":hover:active": { color: "#FFFFFF", backgroundColor: "rgb(255 255 255 / 0.24)" },
  },
  foco: { ":focus-visible": { outlineColor: "#FFFFFF", outlineStyle: "solid", outlineWidth: tokens.strokeWidthThick, outlineOffset: "2px" } },
});

/** Clases para `Boton` y `BotonEnlace` dentro de una portada: `claro` para la acción principal y `vidrio` para las demás. */
export function useBotonesPortada() {
  const e = useEstilos();
  return { claro: mergeClasses(e.claro, e.foco), vidrio: mergeClasses(e.vidrio, e.foco) };
}

/** Franja con el degradado de marca (`.aurora` en index.css). Solo para portadas: nunca detrás de tablas ni formularios. */
export function Portada({ titulo, sobre, avatar, children, lado, className }: { titulo: string; avatar?: ReactNode; /** Dato corto encima del título. */ sobre?: string; children?: ReactNode; lado?: ReactNode; className?: string }) {
  return (
    <header className={cn("aurora mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-5 rounded-2xl p-5 sm:p-6", className)}>
      <div className="flex max-w-full min-w-0 items-center gap-4">
        {avatar}
        <div className="min-w-0">
          {sobre && <p className="text-[13px]">{sobre}</p>}
          <h1 className="text-2xl">{titulo}</h1>
          {children}
        </div>
      </div>
      {lado}
    </header>
  );
}

/** Parte de un total en anillo; la cifra va al centro. */
export function Anillo({ valor, total, texto, etiqueta }: { valor: number; total: number; texto: string; etiqueta: string }) {
  const largo = 2 * Math.PI * 44;
  const parte = total > 0 ? Math.min(1, Math.max(0, valor / total)) : 0;
  return (
    <svg viewBox="0 0 100 100" className="size-24 shrink-0" role="img" aria-label={etiqueta}>
      <circle cx="50" cy="50" r="44" fill="none" stroke="currentColor" strokeOpacity={0.22} strokeWidth={8} />
      {parte > 0 && <circle cx="50" cy="50" r="44" fill="none" stroke="currentColor" strokeWidth={8} strokeLinecap="round" transform="rotate(-90 50 50)" className="anillo" style={{ strokeDasharray: largo, strokeDashoffset: largo * (1 - parte), "--largo": largo } as React.CSSProperties} />}
      <text x="50" y="57" textAnchor="middle" fill="currentColor" className="text-[21px] font-semibold tabular-nums">{texto}</text>
    </svg>
  );
}
