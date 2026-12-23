import { Button, CounterBadge, makeStyles, mergeClasses, Popover, PopoverSurface, PopoverTrigger, Text, tokens } from "@fluentui/react-components";
import { AlertRegular, ArrowSyncRegular, CheckmarkRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { movimientoGlobo } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { fechaHora } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Bandeja, Notificacion } from "@/lib/tipos";

const useEstilos = makeStyles({
  campana: { position: "relative", minWidth: "44px", minHeight: "44px", "@media (min-width: 1024px)": { minWidth: "32px", minHeight: "32px" } },
  contador: { position: "absolute", top: "0", right: "0" },
  panel: { width: "min(384px, calc(100vw - 32px))", boxSizing: "border-box", padding: "0" },
  alerta: {
    display: "flex",
    columnGap: "10px",
    width: "100%",
    padding: "10px 12px",
    border: "none",
    borderTop: `1px solid ${tokens.colorNeutralStroke2}`,
    backgroundColor: "transparent",
    color: tokens.colorNeutralForeground1,
    textAlign: "left",
    cursor: "pointer",
    ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
  },
  sinLeer: { backgroundColor: tokens.colorBrandBackground2 },
  punto: { flexShrink: 0, width: "8px", height: "8px", marginTop: "6px", borderRadius: "50%", backgroundColor: tokens.colorNeutralStroke1 },
  urgente: { backgroundColor: tokens.colorPaletteRedBackground3 },
  aviso: { backgroundColor: tokens.colorPaletteDarkOrangeBackground3 },
  info: { backgroundColor: tokens.colorBrandBackground },
  secundario: { color: tokens.colorNeutralForeground3 },
});

/** Campana del encabezado: alertas que genera el worker (contratos, periodo de prueba, SST, …). */
export function CampanaNotificaciones() {
  const e = useEstilos();
  const { puede } = useSesion();
  const navegar = useNavigate();
  const [abierta, setAbierta] = useState(false);
  const bandeja = useQuery({
    queryKey: ["notificaciones"],
    queryFn: () => api<Bandeja>("/notificaciones", { query: { limite: 30 } }),
    refetchInterval: 60_000,
  });
  const leer = useAccion((id: string) => api(`/notificaciones/${id}/leer`, { method: "POST" }), { invalidar: [["notificaciones"]] });
  const leerTodas = useAccion(() => api("/notificaciones/leer-todas", { method: "POST" }), { invalidar: [["notificaciones"]] });
  const ejecutar = useAccion(() => api<{ creadas: number }>("/notificaciones/ejecutar", { method: "POST" }), { invalidar: [["notificaciones"]] });

  const abrir = (n: Notificacion) => {
    if (!n.leida_at) leer.mutate(n.id);
    setAbierta(false);
    if (n.enlace) navegar(n.enlace);
  };
  const noLeidas = bandeja.data?.no_leidas ?? 0;

  return (
    <Popover surfaceMotion={movimientoGlobo} open={abierta} onOpenChange={(_, d) => setAbierta(d.open)} positioning="below-end" trapFocus>
      <PopoverTrigger disableButtonEnhancement>
        <Button appearance="subtle" className={e.campana} title="Notificaciones" aria-label={`Notificaciones${noLeidas ? `: ${noLeidas} sin leer` : ""}`} icon={<AlertRegular />}>
          {noLeidas > 0 && <CounterBadge count={noLeidas} color="danger" size="small" className={e.contador} />}
        </Button>
      </PopoverTrigger>
      <PopoverSurface className={e.panel} aria-label="Notificaciones">
        <div className="flex flex-wrap items-center gap-1 px-3 py-2">
          <Text weight="semibold">Notificaciones</Text>
          <div className="ml-auto flex gap-1">
            {puede("notificaciones:administrar", "empresa") && (
              <Button
                appearance="subtle"
                size="small"
                icon={<ArrowSyncRegular />}
                disabled={ejecutar.isPending}
                onClick={() => ejecutar.mutate(undefined, { onSuccess: (r) => toast.success(`Revisión completada: ${r.creadas} alertas nuevas`) })}
                title="Revisar alertas ahora (además de la revisión diaria)"
              >
                {ejecutar.isPending ? "Revisando…" : "Revisar ahora"}
              </Button>
            )}
            {noLeidas > 0 && (
              <Button appearance="subtle" size="small" icon={<CheckmarkRegular />} onClick={() => leerTodas.mutate(undefined)}>
                Marcar leídas
              </Button>
            )}
          </div>
        </div>
        <ul className="max-h-[28rem] overflow-y-auto">
          {bandeja.data?.items.map((n) => (
            <li key={n.id}>
              <button onClick={() => abrir(n)} className={mergeClasses(e.alerta, !n.leida_at && e.sinLeer)}>
                <span className={mergeClasses(e.punto, !n.leida_at && e[n.severidad])} />
                <span className="min-w-0">
                  <Text block weight={n.leida_at ? "regular" : "semibold"}>{n.titulo}</Text>
                  <Text block size={200}>{n.mensaje}</Text>
                  <Text block size={100} className={e.secundario}>{fechaHora(n.created_at)}</Text>
                </span>
              </button>
            </li>
          ))}
          {bandeja.data?.items.length === 0 && (
            <li className="px-3 py-6 text-center">
              <Text className={e.secundario}>Sin notificaciones</Text>
            </li>
          )}
        </ul>
      </PopoverSurface>
    </Popover>
  );
}
