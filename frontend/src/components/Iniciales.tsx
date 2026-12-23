import type { ReactNode } from "react";
import { cn } from "@/lib/formato";

export function letras(nombre: string) {
  const partes = nombre.split(" ").filter(Boolean);
  const apellido = partes.length > 3 ? partes[2] : partes[1];
  return ((partes[0]?.[0] ?? "") + (apellido?.[0] ?? "")).toUpperCase();
}

/** Tonos suaves de las categorías del menú; cada persona conserva siempre el suyo. */
const TONOS = [["#e8f0fb", "#1e4f94"], ["#e2f5f2", "#0f6b64"], ["#f0ebfb", "#5f3cb0"], ["#fdf0e0", "#964306"], ["#fcebf4", "#9c2868"], ["#e9edf2", "#46546c"]] as const;

/** «Castro Peña Julián» → «Julián Castro Peña»: las listas en orden alfabético traen dos apellidos y luego los nombres. */
function nombrePrimero(nombre: string) {
  const p = nombre.split(" ").filter(Boolean);
  return p.length < 3 ? p.reverse().join(" ") : [...p.slice(2), ...p.slice(0, 2)].join(" ");
}

/** Avatar con iniciales de nombre y primer apellido (con dos nombres, el apellido es la tercera palabra). Las letras van en CSS: no se copian ni se leen con el nombre. */
export function Iniciales({ nombre, tamano = 40 }: { nombre: string; tamano?: 28 | 32 | 40 | 48 | 56 }) {
  let n = 0;
  // Por las palabras ordenadas: el mismo color aunque la lista ponga primero los apellidos.
  for (const c of nombre.split(" ").filter(Boolean).sort().join()) n = (n * 31 + c.charCodeAt(0)) >>> 0;
  const [fondo, color] = TONOS[n % TONOS.length];
  return <span aria-hidden data-letras={letras(nombre)} className="grid shrink-0 place-items-center rounded-full font-semibold select-none before:content-[attr(data-letras)]" style={{ width: tamano, height: tamano, fontSize: Math.round(tamano * 0.36), backgroundColor: fondo, color }} />;
}

/** Persona en la primera columna de una tabla: avatar, nombre y un dato que la ubica. */
export function CeldaPersona({ nombre, iniciales, apellidosPrimero, detalle, anulado }: { nombre: string | null | undefined; /** Nombre en orden «nombre apellido», si se conoce y `nombre` va al revés. */ iniciales?: string; /** `nombre` llega como «apellidos nombres». */ apellidosPrimero?: boolean; detalle?: ReactNode; anulado?: boolean }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Iniciales nombre={iniciales ?? (nombre ? (apellidosPrimero ? nombrePrimero(nombre) : nombre) : "—")} tamano={32} />
      <div className="min-w-0">
        <p className={cn(anulado ? "text-slate-500 line-through" : "font-medium")}>{nombre ?? "—"}</p>
        {detalle && <p className="text-xs text-slate-500">{detalle}</p>}
      </div>
    </div>
  );
}

/** Avatares superpuestos; los que no caben quedan en un círculo «+N». */
export function PilaAvatares({ nombres, maximo = 4 }: { nombres: string[]; maximo?: number }) {
  if (!nombres.length) return null;
  const resto = nombres.length - maximo;
  return (
    <div className="flex -space-x-2" role="img" aria-label={nombres.join(", ")}>
      {nombres.slice(0, maximo).map((n) => <span key={n} title={n} className="rounded-full ring-2 ring-white"><Iniciales nombre={n} tamano={32} /></span>)}
      {resto > 0 && <span className="grid size-8 place-items-center rounded-full bg-gray-100 text-xs font-medium text-slate-700 ring-2 ring-white">+{resto}</span>}
    </div>
  );
}
