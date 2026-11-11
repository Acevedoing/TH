import { useQuery } from "@tanstack/react-query";
import { Bell, CheckCheck, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { cn, fechaHora } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Bandeja, Notificacion } from "@/lib/tipos";

const PUNTO: Record<Notificacion["severidad"], string> = {
  urgente: "bg-red-500",
  aviso: "bg-amber-500",
  info: "bg-marca-500",
};

/** Campana del encabezado: alertas que genera el worker (contratos, periodo de prueba, SST, …). */
export function CampanaNotificaciones() {
  const { puede } = useSesion();
  const navegar = useNavigate();
  const [abierta, setAbierta] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const bandeja = useQuery({
    queryKey: ["notificaciones"],
    queryFn: () => api<Bandeja>("/notificaciones", { query: { limite: 30 } }),
    refetchInterval: 60_000,
  });
  const leer = useAccion((id: string) => api(`/notificaciones/${id}/leer`, { method: "POST" }), { invalidar: [["notificaciones"]] });
  const leerTodas = useAccion(() => api("/notificaciones/leer-todas", { method: "POST" }), { invalidar: [["notificaciones"]] });
  const ejecutar = useAccion(() => api<{ creadas: number }>("/notificaciones/ejecutar", { method: "POST" }), { invalidar: [["notificaciones"]] });

  useEffect(() => {
    if (!abierta) return;
    const cerrar = (e: MouseEvent) => {
      if (panel.current && !panel.current.contains(e.target as Node)) setAbierta(false);
    };
    document.addEventListener("mousedown", cerrar);
    return () => document.removeEventListener("mousedown", cerrar);
  }, [abierta]);

  const abrir = (n: Notificacion) => {
    if (!n.leida_at) leer.mutate(n.id);
    setAbierta(false);
    if (n.enlace) navegar(n.enlace);
  };
  const noLeidas = bandeja.data?.no_leidas ?? 0;

  return (
    <div className="relative" ref={panel}>
      <button onClick={() => setAbierta(!abierta)} className="relative rounded p-2 text-slate-600 hover:bg-slate-100" title="Notificaciones" aria-label={`Notificaciones${noLeidas ? `: ${noLeidas} sin leer` : ""}`}>
        <Bell className="size-4" />
        {noLeidas > 0 && <span className="absolute -right-0.5 -top-0.5 grid min-w-4 place-items-center rounded-full bg-red-600 px-1 text-[10px] font-semibold leading-4 text-white">{noLeidas > 99 ? "99+" : noLeidas}</span>}
      </button>
      {abierta && (
        <div className="absolute right-0 z-40 mt-1 w-[min(24rem,calc(100vw-2rem))] overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
          <div className="flex items-center gap-2 border-b border-slate-100 px-3 py-2">
            <p className="text-sm font-semibold">Notificaciones</p>
            {puede("notificaciones:administrar", "empresa") && (
              <button
                className="ml-auto inline-flex items-center gap-1 rounded px-1.5 py-1 text-xs text-slate-600 hover:bg-slate-100 disabled:opacity-50"
                disabled={ejecutar.isPending}
                onClick={() => ejecutar.mutate(undefined, { onSuccess: (r) => toast.success(`Revisión completada: ${r.creadas} alertas nuevas`) })}
                title="Revisar alertas ahora (además de la revisión diaria)"
              >
                <RefreshCw className={cn("size-3", ejecutar.isPending && "animate-spin")} /> Revisar ahora
              </button>
            )}
            {noLeidas > 0 && (
              <button className={cn("inline-flex items-center gap-1 rounded px-1.5 py-1 text-xs text-slate-600 hover:bg-slate-100", !puede("notificaciones:administrar", "empresa") && "ml-auto")} onClick={() => leerTodas.mutate(undefined)}>
                <CheckCheck className="size-3" /> Marcar leídas
              </button>
            )}
          </div>
          <ul className="max-h-[28rem] divide-y divide-slate-100 overflow-y-auto">
            {bandeja.data?.items.map((n) => (
              <li key={n.id}>
                <button onClick={() => abrir(n)} className={cn("flex w-full gap-2.5 px-3 py-2.5 text-left hover:bg-slate-50", !n.leida_at && "bg-marca-50/40")}>
                  <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", n.leida_at ? "bg-slate-200" : PUNTO[n.severidad])} />
                  <span className="min-w-0">
                    <span className={cn("block text-sm", !n.leida_at && "font-medium")}>{n.titulo}</span>
                    <span className="block text-xs text-slate-600">{n.mensaje}</span>
                    <span className="block text-[11px] text-slate-400">{fechaHora(n.created_at)}</span>
                  </span>
                </button>
              </li>
            ))}
            {bandeja.data?.items.length === 0 && <li className="px-3 py-6 text-center text-sm text-slate-500">No tiene notificaciones.</li>}
          </ul>
        </div>
      )}
    </div>
  );
}
