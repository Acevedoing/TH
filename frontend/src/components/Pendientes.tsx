import { useQuery } from "@tanstack/react-query";
import { BriefcaseRegular, CalendarClockRegular, CheckmarkRegular, ChevronRightRegular, ClipboardCheckmarkRegular, ClipboardTaskRegular, ClockRegular, DismissRegular, DocumentSignatureRegular, MegaphoneRegular, PeopleChatRegular, PersonAvailableRegular, PersonFeedbackRegular, PollRegular, RadioButtonRegular, TargetArrowRegular, VoteRegular } from "@fluentui/react-icons";
import { useState, type ComponentType } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { pedir } from "@/components/Dialogos";
import { Boton, BotonAprobar, Cargando, Insignia, Vacio } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { conFechas, cn, fecha } from "@/lib/formato";
import type { Pendiente } from "@/lib/tipos";

const ICONOS: Record<Pendiente["tipo"], ComponentType<{ className?: string }>> = {
  aprobar_novedad: CalendarClockRegular,
  paz_salvo: ClipboardCheckmarkRegular,
  firma: DocumentSignatureRegular,
  encuesta: PollRegular,
  evaluacion: TargetArrowRegular,
  consolidar: TargetArrowRegular,
  votacion: VoteRegular,
  proceso: PersonAvailableRegular,
  periodo_prueba: TargetArrowRegular,
  comunicado: MegaphoneRegular,
  solicitud_feedback: PersonFeedbackRegular,
  acuerdo_1a1: PeopleChatRegular,
  accion_plan: ClipboardTaskRegular,
  jornada: ClockRegular,
  seleccion: BriefcaseRegular,
};

export function usePendientes() {
  const { empresa } = useEmpresa();
  return useQuery({
    queryKey: ["pendientes", empresa?.id],
    queryFn: () => api<Pendiente[]>("/inicio/pendientes", { query: { empresa_id: empresa?.id } }),
    refetchInterval: 60_000,
  });
}

/** Lo que dura a la vista la confirmación antes de que la fila salga de la bandeja. */
const CONFIRMACION_MS = 700;

function Fila({ p }: { p: Pendiente }) {
  const [aprobada, setAprobada] = useState(false);
  const Icono = ICONOS[p.tipo] ?? RadioButtonRegular; // un tipo nuevo del backend nunca debe romper la bandeja
  const decidir = useAccion(
    async (aprobar: boolean) => {
      let comentario: string | undefined;
      if (!aprobar) {
        const datos = await pedir({ titulo: "Rechazar solicitud", mensaje: p.titulo, campos: [{ nombre: "comentario", etiqueta: "Motivo del rechazo", tipo: "area" }], accion: "Rechazar" });
        if (!datos) return null;
        comentario = datos.comentario;
      }
      await api(`/tiempos/novedades/${p.id}/decision`, { method: "POST", body: { aprobar, comentario } });
      toast.success(aprobar ? "Solicitud aprobada" : "Solicitud rechazada");
      if (aprobar) {
        setAprobada(true);
        await new Promise((r) => setTimeout(r, CONFIRMACION_MS));
      }
      return true;
    },
    { invalidar: [["pendientes"], ["novedades"]] },
  );
  return (
    <li className={cn("flex items-center gap-3 px-4 py-2.5 transition-colors duration-200", aprobada && "bg-emerald-50")}>
      <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg", p.urgente ? "bg-red-50 text-red-600" : "bg-marca-50 text-marca-700")}>
        <Icono className="size-4" />
      </span>
      <Link to={p.enlace} className="min-w-0 flex-1 group">
        <p className="truncate text-sm font-medium group-hover:text-marca-800">{p.titulo}</p>
        <p className="truncate text-xs text-slate-500">
          {conFechas(p.detalle ?? "")}
          {p.fecha && <>{p.detalle && " · "}{p.urgente ? "vence " : "hasta "}{fecha(p.fecha)}</>}
        </p>
      </Link>
      {p.urgente && <Insignia tono="peligro" className="hidden! sm:inline-flex!">Urgente</Insignia>}
      {aprobada ? (
        <span className="flex shrink-0 items-center gap-1.5 text-sm font-medium text-emerald-800"><span className="confirma grid size-6 place-items-center rounded-full bg-emerald-700 text-white"><CheckmarkRegular className="size-4" /></span><span className="max-sm:sr-only">Aprobada</span></span>
      ) : p.acciones.includes("aprobar") ? (
        <div className="flex shrink-0 gap-1">
          <BotonAprobar tamano="sm" title="Aprobar" aria-label={`Aprobar: ${p.titulo}`} cargando={decidir.isPending && decidir.variables === true} onClick={() => decidir.mutate(true)}><CheckmarkRegular className="size-4" /><span className="hidden sm:inline">Aprobar</span></BotonAprobar>
          <Boton tamano="sm" variante="secundario" title="Rechazar" aria-label={`Rechazar: ${p.titulo}`} onClick={() => decidir.mutate(false)}><DismissRegular className="size-4" /></Boton>
        </div>
      ) : (
        <Link to={p.enlace} className="shrink-0 rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700" aria-label={`Abrir: ${p.titulo}`}><ChevronRightRegular className="size-4" /></Link>
      )}
    </li>
  );
}

/** Bandeja única: lo que espera al usuario en todos los módulos, agrupado y con lo urgente primero. */
export function ListaPendientes({ limite, agrupar = false }: { limite?: number; agrupar?: boolean }) {
  const pendientes = usePendientes();
  if (pendientes.isLoading) return <Cargando />;
  const todos = pendientes.data ?? [];
  if (!todos.length) {
    return <Vacio ilustracion="alDia">Al día</Vacio>;
  }
  if (!agrupar) {
    return <ul className="divide-y divide-slate-100">{todos.slice(0, limite).map((p) => <Fila key={`${p.tipo}-${p.id}`} p={p} />)}</ul>;
  }
  const grupos = ["Aprobaciones", "Para mí", "Gestión"] as const;
  return (
    <div className="divide-y divide-slate-100">
      {grupos.map((g) => {
        const lista = todos.filter((p) => p.grupo === g);
        if (!lista.length) return null;
        return (
          <section key={g}>
            <h3 className="bg-slate-50 px-4 py-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{g} · {lista.length}</h3>
            <ul className="divide-y divide-slate-100">{lista.map((p) => <Fila key={`${p.tipo}-${p.id}`} p={p} />)}</ul>
          </section>
        );
      })}
    </div>
  );
}
