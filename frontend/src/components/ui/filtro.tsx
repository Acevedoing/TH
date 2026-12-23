import { useLayoutEffect, useRef, useState } from "react";
import { cn } from "@/lib/formato";

export interface OpcionFiltro<V extends string> {
  valor: V;
  etiqueta: string;
  /** Cuántas filas deja esta opción; sin dato no se muestra. */
  cantidad?: number;
  /** Color del estado, el mismo de su `Insignia`. */
  color?: string;
}

/** Filtro de pocas opciones a la vista, con la cantidad de cada una. Para más de seis opciones, `Seleccion`. */
export function Filtro<V extends string>({ etiqueta, opciones, valor, alCambiar, className }: { etiqueta: string; opciones: OpcionFiltro<V>[]; valor: V; alCambiar: (valor: V) => void; className?: string }) {
  const caja = useRef<HTMLDivElement>(null);
  const [fondo, setFondo] = useState<{ x: number; ancho: number } | null>(null);
  // El fondo se desliza hasta la opción elegida; se mide de nuevo si cambian las cantidades o la fuente.
  useLayoutEffect(() => {
    const c = caja.current;
    if (!c) return;
    const medir = () => {
      const b = c.querySelector<HTMLElement>("[aria-pressed=true]");
      if (b) setFondo((f) => (f?.x === b.offsetLeft && f.ancho === b.offsetWidth ? f : { x: b.offsetLeft, ancho: b.offsetWidth }));
    };
    medir();
    const o = new ResizeObserver(medir);
    c.querySelectorAll("button").forEach((b) => o.observe(b));
    return () => o.disconnect();
  }, [valor, opciones.length]);
  return (
    <div className={cn("max-w-full overflow-x-auto rounded-lg bg-gray-100 [scrollbar-width:none]", className)}>
      <div ref={caja} role="group" aria-label={etiqueta} className="relative flex w-max p-0.5">
        {fondo && <span aria-hidden className="absolute inset-y-0.5 left-0 rounded-md bg-white shadow-xs transition-[transform,width] duration-200 ease-out motion-reduce:transition-none" style={{ width: fondo.ancho, transform: `translateX(${fondo.x}px)` }} />}
        {opciones.map((o) => (
          <button
            key={o.valor}
            type="button"
            aria-pressed={o.valor === valor}
            onClick={() => alCambiar(o.valor)}
            className={cn("relative flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium whitespace-nowrap max-lg:py-3", o.valor === valor ? "text-slate-900" : "text-slate-600 hover:text-slate-900")}
          >
            {o.color && <span aria-hidden className="size-2 rounded-full" style={{ backgroundColor: o.color }} />}
            {o.etiqueta}
            {o.cantidad !== undefined && <span className="font-normal tabular-nums">{o.cantidad.toLocaleString("es-CO")}</span>}
          </button>
        ))}
      </div>
    </div>
  );
}
