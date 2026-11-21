import * as DialogPrimitive from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { CornerDownLeft, Search, UserRound } from "lucide-react";
import { useEffect, useMemo, useState, type ComponentType } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn } from "@/lib/formato";
import type { ResultadoBusqueda } from "@/lib/tipos";

export interface PaginaBuscable {
  a: string;
  titulo: string;
  seccion: string;
  icono: ComponentType<{ className?: string }>;
}

const sinTildes = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function useDiferido(valor: string, ms = 250) {
  const [v, setV] = useState(valor);
  useEffect(() => {
    const t = setTimeout(() => setV(valor), ms);
    return () => clearTimeout(t);
  }, [valor, ms]);
  return v;
}

/** Búsqueda global (Ctrl/⌘ + K): pantallas del menú y personas, según los permisos del usuario. */
export function BusquedaGlobal({ paginas }: { paginas: PaginaBuscable[] }) {
  const [abierta, setAbierta] = useState(false);
  const [texto, setTexto] = useState("");
  const [activo, setActivo] = useState(0);
  const navegar = useNavigate();
  const { empresa } = useEmpresa();
  const q = useDiferido(texto.trim());

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setAbierta((a) => !a);
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, []);

  const personas = useQuery({
    queryKey: ["buscar", empresa?.id, q],
    queryFn: () => api<ResultadoBusqueda[]>("/personas/buscar", { query: { q, empresa_id: empresa?.id } }),
    enabled: abierta && q.length >= 2,
    staleTime: 30_000,
  });

  const resultados = useMemo(() => {
    const t = sinTildes(texto.trim());
    const pantallas = paginas
      .filter((p) => !t || sinTildes(`${p.titulo} ${p.seccion}`).includes(t))
      .slice(0, t ? 6 : 8)
      .map((p) => ({ clave: `p${p.a}`, titulo: p.titulo, detalle: p.seccion, enlace: p.a, icono: p.icono, grupo: "Pantallas" }));
    const gente = (q.length >= 2 ? (personas.data ?? []) : []).map((r) => ({
      clave: `c${r.id}`,
      titulo: r.titulo,
      detalle: r.detalle ?? (r.tipo === "persona" ? "Directorio" : ""),
      enlace: r.enlace,
      icono: UserRound,
      grupo: "Personas",
    }));
    return [...gente, ...pantallas];
  }, [texto, q, paginas, personas.data]);

  useEffect(() => setActivo(0), [texto, resultados.length]);

  const ir = (enlace: string) => {
    setAbierta(false);
    setTexto("");
    navegar(enlace);
  };
  const teclas = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActivo((i) => Math.min(i + 1, resultados.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActivo((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter" && resultados[activo]) {
      e.preventDefault();
      ir(resultados[activo].enlace);
    }
  };

  return (
    <>
      <button
        onClick={() => setAbierta(true)}
        className="flex h-8 items-center gap-2 rounded-md border border-slate-300 bg-slate-50 px-2.5 text-sm text-slate-500 hover:bg-slate-100 sm:w-64"
        aria-label="Buscar personas y pantallas"
      >
        <Search className="size-4" />
        <span className="hidden sm:inline">Buscar…</span>
        <kbd className="ml-auto hidden rounded border border-slate-300 bg-white px-1 text-[10px] text-slate-500 sm:inline">Ctrl K</kbd>
      </button>
      <DialogPrimitive.Root open={abierta} onOpenChange={setAbierta}>
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-slate-900/40" />
          <DialogPrimitive.Content className="fixed left-1/2 top-[12vh] z-50 w-[calc(100%-2rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-lg bg-white shadow-xl">
            <DialogPrimitive.Title className="sr-only">Búsqueda global</DialogPrimitive.Title>
            <DialogPrimitive.Description className="sr-only">Busque personas por nombre o documento, o vaya a una pantalla.</DialogPrimitive.Description>
            <div className="flex items-center gap-2 border-b border-slate-200 px-3">
              <Search className="size-4 text-slate-400" />
              <input
                autoFocus
                value={texto}
                onChange={(e) => setTexto(e.target.value)}
                onKeyDown={teclas}
                placeholder="Nombre, documento o pantalla…"
                className="h-12 flex-1 bg-transparent text-sm outline-none"
                role="combobox"
                aria-expanded
                aria-controls="resultados-busqueda"
                aria-activedescendant={resultados[activo] ? `res-${activo}` : undefined}
              />
            </div>
            <ul id="resultados-busqueda" role="listbox" className="max-h-[60vh] overflow-y-auto p-2">
              {resultados.length === 0 && (
                <li className="px-3 py-6 text-center text-sm text-slate-500">{personas.isFetching ? "Buscando…" : "Sin resultados"}</li>
              )}
              {resultados.map((r, i) => (
                <li key={r.clave}>
                  {(i === 0 || resultados[i - 1].grupo !== r.grupo) && <p className="px-2 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-slate-400">{r.grupo}</p>}
                  <button
                    id={`res-${i}`}
                    role="option"
                    aria-selected={i === activo}
                    onMouseEnter={() => setActivo(i)}
                    onClick={() => ir(r.enlace)}
                    className={cn("flex w-full items-center gap-3 rounded-md px-2 py-2 text-left text-sm", i === activo && "bg-marca-50")}
                  >
                    <r.icono className="size-4 shrink-0 text-slate-500" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{r.titulo}</span>
                      {r.detalle && <span className="block truncate text-xs text-slate-500">{r.detalle}</span>}
                    </span>
                    {i === activo && <CornerDownLeft className="size-3.5 text-slate-400" />}
                  </button>
                </li>
              ))}
            </ul>
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>
    </>
  );
}
