import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowDownloadRegular, LockClosedRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { AlertaError, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Tabla, Tarjeta } from "@/components/ui";
import { api, descargar } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { conFechas, etiqueta, fecha, fechaHora } from "@/lib/formato";
import type { Corte, ItemPrenomina, TipoNovedad } from "@/lib/tipos";
import { CONCEPTOS } from "./Horas";
import { confirmar } from "@/components/Dialogos";

const CONCEPTOS_FIJOS: Record<string, string> = {
  ...CONCEPTOS,
  INGRESO: "Ingreso",
  RETIRO: "Retiro",
  INC_EMPLEADOR: "Incapacidad a cargo del empleador",
  INC_EPS: "Incapacidad a cargo de la EPS",
  INC_AFP: "Incapacidad a cargo de la AFP",
  INC_ARL: "Incapacidad a cargo de la ARL",
  BENEF_SALARIAL: "Beneficio salarial",
  BENEF_NO_SALARIAL: "Beneficio no salarial",
  AUX_CONECTIVIDAD: "Auxilio de conectividad",
};

const UNIDADES: Record<string, string> = { dias_habiles: "días hábiles", dias_calendario: "días", horas: "h", evento: "" };

function primerYUltimoDelMes() {
  const h = new Date();
  const ultimo = new Date(h.getFullYear(), h.getMonth() + 1, 0).getDate();
  const m = String(h.getMonth() + 1).padStart(2, "0");
  return { periodo_desde: `${h.getFullYear()}-${m}-01`, periodo_hasta: `${h.getFullYear()}-${m}-${ultimo}` };
}

export function Prenomina() {
  const { empresa } = useEmpresa();
  const [seleccionado, setSeleccionado] = useState<string | null>(null);
  const [nuevo, setNuevo] = useState(false);
  const { register, handleSubmit } = useForm({ defaultValues: primerYUltimoDelMes() });

  const cortes = useQuery({
    queryKey: ["cortes", empresa?.id],
    queryFn: () => api<Corte[]>("/tiempos/prenomina/cortes", { query: { empresa_id: empresa!.id } }),
    enabled: !!empresa,
  });
  const corte = cortes.data?.find((c) => c.id === seleccionado) ?? cortes.data?.[0];
  const items = useQuery({
    queryKey: ["cortes", "items", corte?.id, corte?.estado],
    queryFn: () => api<ItemPrenomina[]>(`/tiempos/prenomina/cortes/${corte!.id}/items`),
    enabled: !!corte,
  });

  const crear = useAccion((d: { periodo_desde: string; periodo_hasta: string }) => api<Corte>("/tiempos/prenomina/cortes", { method: "POST", body: { ...d, empresa_id: empresa?.id } }), {
    exito: "Corte creado",
    invalidar: [["cortes"]],
  });
  const cerrar = useAccion((c: Corte) => api(`/tiempos/prenomina/cortes/${c.id}/cerrar`, { method: "POST" }), {
    exito: "Corte cerrado: el consolidado quedó congelado",
    invalidar: [["cortes"]],
  });
  const exportar = (formato: "csv" | "xlsx" | "json") =>
    corte && descargar(`/tiempos/prenomina/cortes/${corte.id}/exportar`, { formato }).catch((e) => toast.error(mensajeError(e)));

  // Las novedades llegan con el código de su tipo (VAC, LUTO…).
  const tipos = useQuery({ queryKey: ["tipos-novedad"], queryFn: () => api<TipoNovedad[]>("/tiempos/tipos-novedad") });
  const nombreConcepto = (codigo: string) => CONCEPTOS_FIJOS[codigo] ?? tipos.data?.find((t) => t.codigo === codigo)?.nombre;

  const colaboradores = new Set(items.data?.map((i) => i.colaborador_id)).size;

  return (
    <>
      <EncabezadoPagina
        titulo="Pre-nómina"
        descripcion="Consolidado de novedades del periodo para el software de nómina. No liquida valores ni transmite a la DIAN o la PILA."
        acciones={<Boton onClick={() => setNuevo(true)}><AddRegular /> Nuevo corte</Boton>}
      />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Tarjeta className="h-fit">
          <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Cortes</h2>
          {cortes.data?.length ? (
            <ul className="divide-y divide-slate-100">
              {cortes.data.map((c) => (
                <li key={c.id}>
                  <button type="button" aria-current={c.id === corte?.id} onClick={() => setSeleccionado(c.id)} className={`gap-2 flex w-full items-center justify-between px-4 py-2.5 text-left text-sm hover:bg-slate-50 ${c.id === corte?.id ? "bg-marca-50" : ""}`}>
                    <span>{fecha(c.periodo_desde)} – {fecha(c.periodo_hasta)}</span>
                    <Insignia tono={c.estado === "cerrado" ? "neutro" : "aviso"}>{etiqueta(c.estado)}</Insignia>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="p-4 text-sm text-slate-500">Aún no hay cortes.</p>
          )}
        </Tarjeta>

        {corte && (
          <Tarjeta>
            <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-3 xl:flex-nowrap">
              <div className="mr-auto min-w-0">
                <p className="text-sm font-semibold">{fecha(corte.periodo_desde)} – {fecha(corte.periodo_hasta)}</p>
                <p className="text-xs text-slate-500">
                  {corte.estado === "cerrado" ? `Cerrado ${fechaHora(corte.cerrado_at)} · fotografía congelada` : "Abierto · se recalcula con cada novedad aprobada"} · {colaboradores} colaboradores, {items.data?.length ?? 0} conceptos
                </p>
              </div>
              <Boton tamano="sm" variante="secundario" onClick={() => exportar("xlsx")}><ArrowDownloadRegular /> Excel</Boton>
              <Boton tamano="sm" variante="secundario" onClick={() => exportar("csv")}><ArrowDownloadRegular /> CSV</Boton>
              <Boton tamano="sm" variante="secundario" onClick={() => exportar("json")}><ArrowDownloadRegular /> JSON</Boton>
              {corte.estado === "abierto" && (
                <Boton tamano="sm" cargando={cerrar.isPending} onClick={() => void confirmar({ titulo: "¿Cerrar el corte?", mensaje: "El consolidado queda congelado y ya no se recalcula.", accion: "Cerrar corte" }).then((ok) => ok && cerrar.mutate(corte))}>
                  <LockClosedRegular /> Cerrar corte
                </Boton>
              )}
            </div>
            <AlertaError error={cerrar.error} />
            <Tabla
              filas={items.data}
              cargando={items.isLoading}
              clave={(i) => `${i.colaborador_id}-${i.concepto}-${i.detalle}`}
              vacio="No hay novedades en el periodo."
              columnas={[
                { titulo: "Colaborador", celda: (i) => (<><p className="font-medium">{i.nombre}</p><p className="text-xs text-slate-500">{i.documento}</p></>) },
                { titulo: "C. costo", celda: (i) => i.centro_costo ?? "—" },
                { titulo: "Concepto", celda: (i) => (<><p>{nombreConcepto(i.concepto) ?? i.concepto}</p>{nombreConcepto(i.concepto) && <p className="text-xs text-slate-500">{i.concepto}</p>}</>) },
                { titulo: "Cantidad", className: "text-right", celda: (i) => <span className="tabular-nums">{Number(i.cantidad).toLocaleString("es-CO")} <span className="text-xs text-slate-500">{UNIDADES[i.unidad] ?? i.unidad}</span></span> },
                { titulo: "Detalle", celda: (i) => <span className="text-xs">{conFechas(i.detalle ?? "")}</span> },
              ]}
            />
          </Tarjeta>
        )}
      </div>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo corte de pre-nómina">
        <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: (c) => { setSeleccionado(c.id); setNuevo(false); } }))} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Campo etiqueta="Desde"><Entrada type="date" required {...register("periodo_desde")} /></Campo>
            <Campo etiqueta="Hasta"><Entrada type="date" required {...register("periodo_hasta")} /></Campo>
          </div>
          <AlertaError error={crear.error} />
          <PieFormulario>
            <Boton type="button" variante="secundario" onClick={() => setNuevo(false)}>Cancelar</Boton>
            <Boton type="submit" cargando={crear.isPending}>Crear</Boton>
          </PieFormulario>
        </form>
      </Dialogo>
    </>
  );
}
