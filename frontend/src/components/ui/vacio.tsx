import type { ReactNode } from "react";
import { cn } from "@/lib/formato";

const DIBUJOS = {
  calendario: <><rect x="38" y="16" width="74" height="68" rx="10" fill="#fff" stroke="#c9d6e8" strokeWidth="2"/><path d="M38 34h74V26a10 10 0 0 0-10-10H48a10 10 0 0 0-10 10z" fill="#1e56a3"/><g fill="#e3ebf6"><rect x="48" y="43" width="12" height="9" rx="3"/><rect x="69" y="43" width="12" height="9" rx="3"/><rect x="90" y="43" width="12" height="9" rx="3"/><rect x="48" y="61" width="12" height="9" rx="3"/></g><circle cx="98" cy="68" r="15" fill="#17897f"/><path d="M91 68l5 5 9-10" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/></>,
  alDia: <><path d="M36 50l14-30h50l14 30v26a8 8 0 0 1-8 8H44a8 8 0 0 1-8-8z" fill="#dce8f8"/><path d="M36 50h22c0 9 7 14 17 14s17-5 17-14h22v26a8 8 0 0 1-8 8H44a8 8 0 0 1-8-8z" fill="#1e56a3"/><path d="M62 34l9 9 17-18" fill="none" stroke="#1d7a46" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/></>,
  personas: <><circle cx="52" cy="42" r="12" fill="#a9d9d3"/><path d="M30 84c0-14 10-22 22-22s22 8 22 22z" fill="#a9d9d3"/><circle cx="92" cy="34" r="15" fill="#1e56a3"/><path d="M64 84c0-17 12-28 28-28s28 11 28 28z" fill="#1e56a3"/><circle cx="118" cy="28" r="11" fill="#1d7a46"/><path d="M118 23v10M113 28h10" stroke="#fff" strokeWidth="2.5" strokeLinecap="round"/></>,
  lupa: <><rect x="34" y="22" width="62" height="60" rx="9" fill="#fff" stroke="#c9d6e8" strokeWidth="2"/><g fill="#e3ebf6"><rect x="44" y="34" width="42" height="6" rx="3"/><rect x="44" y="48" width="30" height="6" rx="3"/><rect x="44" y="62" width="36" height="6" rx="3"/></g><circle cx="94" cy="58" r="19" fill="#e1f4f2cc" stroke="#17897f" strokeWidth="5"/><path d="M108 72l13 13" stroke="#17897f" strokeWidth="7" strokeLinecap="round"/></>,
  documento: <><rect x="58" y="14" width="52" height="66" rx="8" fill="#a9d9d3" /><path d="M40 28a8 8 0 0 1 8-8h30l16 16v42a8 8 0 0 1-8 8H48a8 8 0 0 1-8-8z" fill="#fff" stroke="#c9d6e8" strokeWidth="2" /><path d="M78 20v10a6 6 0 0 0 6 6h10z" fill="#1e56a3" /><g fill="#e3ebf6"><rect x="50" y="44" width="34" height="6" rx="3" /><rect x="50" y="56" width="26" height="6" rx="3" /></g><path d="M50 74c5-7 8-7 9-2s5 3 8-1 5-2 8 1" fill="none" stroke="#17897f" strokeWidth="3" strokeLinecap="round" /></>,
  mensaje: <><path d="M34 28a9 9 0 0 1 9-9h46a9 9 0 0 1 9 9v24a9 9 0 0 1-9 9H60L46 73V61h-3a9 9 0 0 1-9-9z" fill="#1e56a3" /><g fill="#fff"><rect x="46" y="31" width="40" height="5" rx="2.5" /><rect x="46" y="43" width="26" height="5" rx="2.5" /></g><path d="M78 56a8 8 0 0 1 8-8h24a8 8 0 0 1 8 8v16a8 8 0 0 1-8 8v9L99 80H86a8 8 0 0 1-8-8z" fill="#a9d9d3" /><path d="M98 73c-6-4-9-7-9-10a4.500 4.500 0 0 1 9-1 4.500 4.500 0 0 1 9 1c0 3-3 6-9 10z" fill="#17897f" /></>,
  escudo: <><path d="M75 12l32 11v22c0 20-13 34-32 42-19-8-32-22-32-42V23z" fill="#dce8f8" /><path d="M75 12l32 11v22c0 20-13 34-32 42z" fill="#1e56a3" /><circle cx="75" cy="48" r="16" fill="#fff" /><path d="M75 39v18M66 48h18" stroke="#1d7a46" strokeWidth="5" strokeLinecap="round" /></>,
  grafico: <><rect x="32" y="18" width="86" height="66" rx="10" fill="#fff" stroke="#c9d6e8" strokeWidth="2" /><g><rect x="46" y="56" width="12" height="18" rx="3" fill="#a9d9d3" /><rect x="65" y="44" width="12" height="30" rx="3" fill="#17897f" /><rect x="84" y="34" width="12" height="40" rx="3" fill="#1e56a3" /></g><path d="M46 42l19-10 14 4 24-14" fill="none" stroke="#1d7a46" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /></>,
};

export type Ilustracion = keyof typeof DIBUJOS;

/**
 * Lugar sin datos: dibujo, frase de 1 a 4 palabras y, si la persona puede hacer algo, la acción que sigue.
 * `compacto` para secciones dentro de una pantalla con más contenido.
 */
export function Vacio({ ilustracion, children, accion, compacto, className }: { ilustracion: Ilustracion; children: ReactNode; accion?: ReactNode; compacto?: boolean; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-3 px-4 text-center", compacto ? "py-5" : "py-10", className)}>
      <svg aria-hidden viewBox="0 0 150 104" className={cn("aparece", compacto ? "h-14" : "h-24")}>
        <ellipse cx="75" cy="97" rx="50" ry="5" fill="#e9eef5" />
        {DIBUJOS[ilustracion]}
      </svg>
      <p className={cn("text-sm", compacto ? "text-slate-500" : "font-medium text-slate-700")}>{children}</p>
      {accion && <div>{accion}</div>}
    </div>
  );
}
