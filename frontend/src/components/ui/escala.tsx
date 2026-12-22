import { cn } from "@/lib/formato";

/** Calificación por números (1 a 5, 0 a 10…). Con `extremos` se explica qué significa cada punta. */
export function Escala({ desde = 1, hasta, valor, alCambiar, etiqueta, extremos }: { desde?: number; hasta: number; valor?: number; alCambiar: (v: number) => void; etiqueta: string; extremos?: [string, string] }) {
  return (
    <div className="w-fit max-w-full">
      <div className="flex flex-wrap gap-1.5" role="group" aria-label={etiqueta}>
        {Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i).map((n) => (
          <button
            key={n}
            type="button"
            aria-pressed={valor === n}
            onClick={() => alCambiar(n)}
            className={cn("size-11 rounded-md border text-sm font-medium tabular-nums md:size-9", valor === n ? "border-marca-700 bg-marca-700 text-white" : "border-slate-300 bg-white hover:bg-slate-50")}
          >
            {n}
          </button>
        ))}
      </div>
      {extremos && <div className="mt-1 flex justify-between gap-4 text-xs text-slate-500"><span>{desde} = {extremos[0]}</span><span className="text-right">{hasta} = {extremos[1]}</span></div>}
    </div>
  );
}
