import { DismissRegular, ErrorCircleRegular, WarningRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, contar, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertasSst, AlertaVencimiento, CuotaSena } from "@/lib/tipos";

/** Margen de práctica para avisar de un preaviso próximo a su límite; no es un valor legal. */
const DIAS_PREAVISO = 7;

interface Alerta {
  clave: string;
  intencion: "error" | "warning";
  titulo: string;
  detalle: string;
  enlace: string;
}

function sumarDias(iso: string, dias: number) {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + dias);
  return d.toISOString().slice(0, 10);
}

const nombres = (lista: (string | null)[]) => {
  const n = [...new Set(lista.filter((x): x is string => !!x))];
  return n.length > 3 ? `${n.slice(0, 3).join(", ")} y ${n.length - 3} más` : n.join(", ");
};

function leer(clave: string): string[] {
  try {
    return JSON.parse(localStorage.getItem(clave) ?? "[]") as string[];
  } catch {
    return [];
  }
}

/** Avisos que no dan espera, según los permisos. Al cerrarlos vuelven al día siguiente, o antes si aparece un caso nuevo. */
export function AlertasCriticas({ contratos, cuota }: { contratos?: AlertaVencimiento[]; cuota?: CuotaSena }) {
  const { me, puede } = useSesion();
  const { empresa } = useEmpresa();
  const almacen = `th.alertas.${me?.id}`;
  const [cerradas, setCerradas] = useState(() => leer(almacen));
  const sst = useQuery({
    queryKey: ["alertas-sst", empresa?.id],
    queryFn: () => api<AlertasSst>("/sst/alertas", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa && puede("examenes_medicos:gestionar", "empresa"),
  });

  const hoy = hoyISO();
  const sinPreaviso = (contratos ?? []).filter((a) => !a.preaviso_notificado_el);
  const vencidos = sinPreaviso.filter((a) => a.fecha_limite_preaviso < hoy);
  const proximos = sinPreaviso.filter((a) => a.fecha_limite_preaviso >= hoy && a.fecha_limite_preaviso <= sumarDias(hoy, DIAS_PREAVISO));
  const examenes = sst.data?.ordenes_vencidas ?? [];
  const faltanAprendices = cuota?.faltantes ?? 0;
  const firma = (tipo: string, ids: string[]) => `${hoy}|${tipo}|${[...ids].sort().join(",")}`;

  const alertas: Alerta[] = [
    ...(vencidos.length
      ? [{
          clave: firma("preaviso-vencido", vencidos.map((a) => a.contrato_id)),
          intencion: "error" as const,
          titulo: vencidos.length === 1 ? "1 preaviso vencido" : `${vencidos.length} preavisos vencidos`,
          detalle: nombres(vencidos.map((a) => a.colaborador_nombre)),
          enlace: "/contratos/vencimientos",
        }]
      : []),
    ...(proximos.length
      ? [{
          clave: firma("preaviso-proximo", proximos.map((a) => a.contrato_id)),
          intencion: "warning" as const,
          titulo: `${contar(proximos.length, "preaviso")} por decidir esta semana`,
          detalle: nombres(proximos.map((a) => a.colaborador_nombre)),
          enlace: "/contratos/vencimientos",
        }]
      : []),
    ...(examenes.length
      ? [{
          clave: firma("examenes", examenes.map((o) => o.id)),
          intencion: "error" as const,
          titulo: examenes.length === 1 ? "1 examen médico vencido" : `${examenes.length} exámenes médicos vencidos`,
          detalle: nombres(examenes.map((o) => o.colaborador_nombre)),
          enlace: "/sst",
        }]
      : []),
    ...(faltanAprendices > 0
      ? [{
          clave: firma("aprendices", [String(faltanAprendices)]),
          intencion: "warning" as const,
          titulo: `${faltanAprendices === 1 ? "Falta" : "Faltan"} ${contar(faltanAprendices, "aprendiz", "aprendices")} SENA`,
          detalle: `${cuota!.aprendices_vinculados} de ${cuota!.aprendices_requeridos}`,
          enlace: "/contratos",
        }]
      : []),
  ].filter((a) => !cerradas.includes(a.clave));

  const cerrar = (clave: string) => {
    const nuevas = [...cerradas.filter((c) => c.startsWith(hoy)), clave];
    setCerradas(nuevas);
    try {
      localStorage.setItem(almacen, JSON.stringify(nuevas));
    } catch {
      /* preferencia opcional */
    }
  };

  if (!alertas.length) return null;
  return (
    <section aria-label="Alertas críticas" className="mt-4 flex flex-wrap gap-2 text-slate-900">
      {alertas.map((a) => {
        const grave = a.intencion === "error";
        const Icono = grave ? ErrorCircleRegular : WarningRegular;
        return (
          <div key={a.clave} className={cn("flex max-w-full items-center rounded-lg text-sm max-sm:w-full", grave ? "bg-red-50 text-red-800" : "bg-amber-50 text-amber-900")}>
            <Link to={a.enlace} title={a.detalle} className="flex min-w-0 flex-1 items-center gap-2 py-2 pl-3 hover:underline max-lg:py-3">
              <Icono className="size-4 shrink-0" />
              <span className="shrink-0 font-medium">{a.titulo}</span>
              <span className="max-w-72 truncate opacity-90 max-sm:hidden">{a.detalle}</span>
            </Link>
            <button type="button" aria-label={`Cerrar aviso: ${a.titulo}`} onClick={() => cerrar(a.clave)} className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-lg hover:bg-black/5 max-lg:size-11"><DismissRegular className="size-3.5" /></button>
          </div>
        );
      })}
    </section>
  );
}
