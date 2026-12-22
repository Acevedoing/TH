import { useQuery } from "@tanstack/react-query";
import { AddRegular, LockClosedRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { fecha, hoyISO } from "@/lib/formato";
import type { CasoConvivencia, Comite, EstadoCaso } from "@/lib/tipos";

const ESTADOS: Record<EstadoCaso, string> = {
  recibido: "Recibido",
  en_tramite: "En trámite",
  conciliado: "Conciliado",
  cerrado_sin_acuerdo: "Cerrado sin acuerdo",
  remitido: "Remitido",
};
/** El historial llega como texto: «[AAAA-MM-DD] estado: actuación», separado por una línea en blanco. */
const separar = (texto: string) =>
  texto.split(/\n\n(?=\[\d{4}-\d{2}-\d{2}\] )/).map((t) => {
    const m = /^\[(\d{4}-\d{2}-\d{2})\] (\w+): ([\s\S]*)$/.exec(t);
    return m ? { fecha: m[1], estado: ESTADOS[m[2] as EstadoCaso] ?? m[2], texto: m[3] } : { fecha: null, estado: null, texto: t };
  });
const CERRADOS: EstadoCaso[] = ["conciliado", "cerrado_sin_acuerdo", "remitido"];

function Actuacion({ caso, alCerrar }: { caso: CasoConvivencia; alCerrar: () => void }) {
  const [f, setF] = useState({ estado: "en_tramite" as EstadoCaso, actuacion: "", fecha: hoyISO() });
  const guardar = useAccion(() => api(`/comites/convivencia/casos/${caso.id}/actuaciones`, { method: "POST", body: f }), { exito: "Actuación registrada", invalidar: [["casos-convivencia"]] });
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Nuevo estado"><Seleccion value={f.estado} onChange={(e) => setF({ ...f, estado: e.target.value as EstadoCaso })}>{Object.entries(ESTADOS).filter(([k]) => k !== "recibido").map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Fecha"><Entrada type="date" value={f.fecha} onChange={(e) => setF({ ...f, fecha: e.target.value })} /></Campo>
      </div>
      <Campo etiqueta="Actuación"><AreaTexto className="min-h-28!" value={f.actuacion} onChange={(e) => setF({ ...f, actuacion: e.target.value })} placeholder="Escucha a las partes, propuesta de acuerdo, seguimiento…" /></Campo>
      {CERRADOS.includes(f.estado) && <Aviso>Este estado cierra el caso.</Aviso>}
      <AlertaError error={guardar.error} />
      <PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={f.actuacion.length < 5} cargando={guardar.isPending} onClick={() => guardar.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton></PieFormulario>
    </div>
  );
}

/** Casos del Comité de Convivencia Laboral (Ley 1010/2006): solo los ve el comité. */
export function Convivencia() {
  const { empresa } = useEmpresa();
  const [nuevo, setNuevo] = useState(false);
  const [actuando, setActuando] = useState<CasoConvivencia | null>(null);
  const [f, setF] = useState({ fecha_recepcion: hoyISO(), descripcion: "", partes: "" });
  const comites = useQuery({ queryKey: ["comites", empresa?.id], queryFn: () => api<Comite[]>("/comites", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const comite = comites.data?.find((c) => c.tipo === "convivencia" && c.vigente);
  const casos = useQuery({ queryKey: ["casos-convivencia", empresa?.id], queryFn: () => api<CasoConvivencia[]>("/comites/convivencia/casos", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const radicar = useAccion(() => api("/comites/convivencia/casos", { method: "POST", body: { ...f, comite_id: comite?.id } }), { exito: "Caso radicado", invalidar: [["casos-convivencia"]] });
  return (
    <>
      <EncabezadoPagina
        titulo="Casos de convivencia"
        descripcion="Confidenciales (Ley 1010 de 2006): cifrados y visibles solo para el Comité de Convivencia Laboral."
        acciones={comite && <Boton onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Radicar caso</Boton>}
      />
      {!comite && comites.data && <div className="mb-4"><Aviso>No hay un Comité de Convivencia vigente. Talento Humano debe crearlo en Comités antes de radicar casos.</Aviso></div>}
      <AlertaError error={casos.error} />
      <div className="space-y-3">
        {casos.data?.map((c) => (
          <Tarjeta key={c.id} className="p-4">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold tabular-nums">{c.radicado}</h2>
              <Insignia tono={CERRADOS.includes(c.estado) ? "exito" : "info"}>{ESTADOS[c.estado]}</Insignia>
              <span className="text-xs text-slate-500">Recibido el {fecha(c.fecha_recepcion)}{c.fecha_cierre && ` · cerrado el ${fecha(c.fecha_cierre)}`}</span>
              {!CERRADOS.includes(c.estado) && <Boton className="sm:ml-auto!" tamano="sm" variante="secundario" onClick={() => setActuando(c)}>Registrar actuación</Boton>}
            </div>
            <dl className="mt-3 space-y-2">
              <Dato titulo="Partes">{c.partes}</Dato>
              <Dato titulo="Hechos"><span className="whitespace-pre-wrap">{c.descripcion}</span></Dato>
            </dl>
            {c.actuaciones && (
              <div className="mt-3 border-t border-slate-100 pt-3">
                <h3 className="mb-2 text-sm font-semibold">Actuaciones</h3>
                <ol className="space-y-3 border-l-2 border-slate-200 pl-3 text-sm">
                  {separar(c.actuaciones).map((a, i) => (
                    <li key={i}>
                      {a.fecha && <p className="text-xs text-slate-500">{fecha(a.fecha)} · {a.estado}</p>}
                      <p className="whitespace-pre-wrap text-slate-700">{a.texto}</p>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </Tarjeta>
        ))}
        {casos.data?.length === 0 && <Tarjeta className="flex items-center gap-2 p-5 text-sm text-slate-600"><LockClosedRegular className="size-4" /> No hay casos radicados.</Tarjeta>}
      </div>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Radicar caso" descripcion="La descripción y las partes se guardan cifradas." ancho="2xl">
        <div className="space-y-3">
          <Campo etiqueta="Fecha de recepción"><Entrada type="date" value={f.fecha_recepcion} onChange={(e) => setF({ ...f, fecha_recepcion: e.target.value })} /></Campo>
          <Campo etiqueta="Partes"><Entrada value={f.partes} onChange={(e) => setF({ ...f, partes: e.target.value })} /></Campo>
          <Campo etiqueta="Descripción de los hechos"><AreaTexto className="min-h-32!" value={f.descripcion} onChange={(e) => setF({ ...f, descripcion: e.target.value })} /></Campo>
          <AlertaError error={radicar.error} />
          <PieFormulario><Boton variante="secundario" onClick={() => setNuevo(false)}>Cancelar</Boton><Boton disabled={f.descripcion.length < 10 || f.partes.length < 3} cargando={radicar.isPending} onClick={() => radicar.mutate(undefined, { onSuccess: () => { setNuevo(false); setF({ fecha_recepcion: hoyISO(), descripcion: "", partes: "" }); } })}>Radicar</Boton></PieFormulario>
        </div>
      </Dialogo>
      <Dialogo abierto={!!actuando} alCambiar={() => setActuando(null)} titulo={`Actuación — ${actuando?.radicado ?? ""}`} ancho="2xl">{actuando && <Actuacion caso={actuando} alCerrar={() => setActuando(null)} />}</Dialogo>
    </>
  );
}
