import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, CheckmarkCircleRegular, CircleRegular, ClipboardTaskRegular, LockClosedRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { pedir } from "@/components/Dialogos";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, Dialogo, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, hoyISO, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AplicacionEncuesta, DimensionEncuesta, PlanAccion } from "@/lib/tipos";
import { useDirectorio } from "../personas/Personas";

const SEGMENTOS = { "": "Total", area: "Por área", sede: "Por sede", antiguedad: "Por antigüedad" } as const;

function SelectorPersona({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const personas = useDirectorio();
  return (
    <Seleccion required value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Seleccione…</option>
      {(personas.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.nombre}{p.cargo ? ` — ${p.cargo}` : ""}</option>)}
    </Seleccion>
  );
}

function NuevoPlan({ aplicacionId, d, segmentarPor, alCerrar }: { aplicacionId: string; d: DimensionEncuesta; segmentarPor: string; alCerrar: () => void }) {
  const [objetivo, setObjetivo] = useState("");
  const [responsable, setResponsable] = useState("");
  const [limite, setLimite] = useState("");
  const [accion, setAccion] = useState("");
  const crear = useAccion(
    () =>
      api(`/encuestas/aplicaciones/${aplicacionId}/planes`, {
        method: "POST",
        body: {
          dimension: d.dimension,
          segmentar_por: segmentarPor || null,
          segmento: segmentarPor ? d.segmento : null,
          objetivo,
          responsable_id: responsable,
          fecha_limite: limite,
          acciones: accion ? [{ descripcion: accion, responsable_id: responsable, fecha_limite: limite }] : [],
        },
      }),
    { exito: "Plan creado", invalidar: [["planes"]] },
  );
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); crear.mutate(undefined, { onSuccess: alCerrar }); }}>
      <p className="rounded-md bg-slate-50 p-3 text-sm">
        <span className="font-medium">{d.dimension}</span>{segmentarPor && ` · ${d.segmento}`}: {numero(d.favorable ?? 0)} % favorable ({d.n} respuestas)
      </p>
      <Campo etiqueta="Objetivo" ayuda="Qué quiere lograr. Ej.: que la información llegue a tiempo a todos los turnos."><AreaTexto required minLength={10} rows={2} value={objetivo} onChange={(e) => setObjetivo(e.target.value)} /></Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Responsable del plan"><SelectorPersona value={responsable} onChange={setResponsable} /></Campo>
        <Campo etiqueta="Fecha límite"><Entrada type="date" required min={hoyISO()} value={limite} onChange={(e) => setLimite(e.target.value)} /></Campo>
      </div>
      <Campo etiqueta="Primera acción (opcional)" ayuda="Podrá agregar más acciones después."><Entrada value={accion} onChange={(e) => setAccion(e.target.value)} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={crear.isPending}>Crear plan</Boton></PieFormulario>
    </form>
  );
}

function Diagnostico() {
  const { empresa } = useEmpresa();
  const aplicaciones = useQuery({ queryKey: ["aplicaciones", empresa?.id], queryFn: () => api<AplicacionEncuesta[]>("/encuestas/aplicaciones", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  // Primero clima y pulso (las que miden dimensiones), las más recientes arriba.
  const prioridad = (a: AplicacionEncuesta) => (a.tipo === "clima" || a.tipo === "pulso" ? 0 : 1);
  const anonimas = (aplicaciones.data ?? []).filter((a) => a.anonima).sort((a, b) => prioridad(a) - prioridad(b) || b.desde.localeCompare(a.desde));
  const [aplicacion, setAplicacion] = useState("");
  const [segmentar, setSegmentar] = useState("");
  const actual = aplicacion || anonimas[0]?.id || "";
  const dims = useQuery({
    queryKey: ["dimensiones", actual, segmentar],
    queryFn: () => api<DimensionEncuesta[]>(`/encuestas/aplicaciones/${actual}/dimensiones`, { query: { segmentar_por: segmentar || undefined } }),
    enabled: !!actual,
  });
  const [elegida, setElegida] = useState<DimensionEncuesta | null>(null);
  if (aplicaciones.isLoading) return <Cargando />;
  if (!anonimas.length) return <Tarjeta className="p-6 text-center text-sm text-slate-500">Aún no hay encuestas de clima o pulso aplicadas.</Tarjeta>;
  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <Seleccion className="min-w-64! flex-1!" value={actual} onChange={(e) => setAplicacion(e.target.value)} aria-label="Encuesta aplicada">
          {anonimas.map((a) => <option key={a.id} value={a.id}>{a.encuesta_nombre} · {fecha(a.desde)} – {fecha(a.hasta)}</option>)}
        </Seleccion>
        <Seleccion className="w-48!" value={segmentar} onChange={(e) => setSegmentar(e.target.value)} aria-label="Segmentar">
          {Object.entries(SEGMENTOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Seleccion>
      </div>
      <Tarjeta className="p-5">
        <p className="mb-3 flex items-center gap-1.5 text-xs text-slate-500"><LockClosedRegular className="size-3.5 shrink-0" /> Solo aparecen los grupos con el mínimo de respuestas que protege el anonimato.</p>
        {dims.isLoading ? <Cargando /> : !dims.data?.length ? <p className="text-sm text-slate-500">Aún no hay resultados publicables para esta encuesta.</p> : (
          <ul className="space-y-3 sm:space-y-2">
            {dims.data.map((d) => (
              <li key={d.segmento + d.dimension} className="flex flex-wrap items-center gap-x-3 gap-y-1 sm:flex-nowrap">
                <span className="w-full shrink-0 text-sm sm:w-48"><span className="font-medium">{d.dimension}</span>{segmentar && <span className="block text-xs text-slate-500">{d.segmento}</span>}</span>
                <span className="h-2.5 flex-1 rounded bg-slate-100"><span className={cn("block h-2.5 rounded", d.bajo ? "bg-amber-500" : "bg-emerald-500")} style={{ width: `${Number(d.favorable ?? 0)}%` }} /></span>
                <span className="w-16 text-right text-sm tabular-nums">{numero(d.favorable ?? 0)} %</span>
                <Boton tamano="sm" variante={d.bajo ? "primario" : "secundario"} onClick={() => setElegida(d)}><AddRegular className="size-4" /> Plan</Boton>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-xs text-slate-400">En ámbar, las dimensiones por debajo de 60 % favorable (referencia sugerida para priorizar).</p>
      </Tarjeta>
      <Dialogo abierto={!!elegida} alCambiar={(a) => !a && setElegida(null)} titulo="Nuevo plan de acción" ancho="xl">
        {elegida && <NuevoPlan aplicacionId={actual} d={elegida} segmentarPor={segmentar} alCerrar={() => setElegida(null)} />}
      </Dialogo>
    </>
  );
}

function NuevaAccion({ plan, alCerrar }: { plan: PlanAccion; alCerrar: () => void }) {
  const [descripcion, setDescripcion] = useState("");
  const [responsable, setResponsable] = useState(plan.responsable_id);
  const [limite, setLimite] = useState(plan.fecha_limite);
  const crear = useAccion(() => api(`/encuestas/planes/${plan.id}/acciones`, { method: "POST", body: { descripcion, responsable_id: responsable, fecha_limite: limite } }), { invalidar: [["planes"]] });
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); crear.mutate(undefined, { onSuccess: alCerrar }); }}>
      <Campo etiqueta="Acción"><AreaTexto required minLength={5} rows={2} value={descripcion} onChange={(e) => setDescripcion(e.target.value)} /></Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Responsable"><SelectorPersona value={responsable} onChange={setResponsable} /></Campo>
        <Campo etiqueta="Fecha límite"><Entrada type="date" required value={limite} onChange={(e) => setLimite(e.target.value)} /></Campo>
      </div>
      <AlertaError error={crear.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={crear.isPending}>Agregar</Boton></PieFormulario>
    </form>
  );
}

function TarjetaPlan({ p }: { p: PlanAccion }) {
  const cliente = useQueryClient();
  const { me, puede } = useSesion();
  const editable = p.estado === "abierto" && (puede("encuestas:gestionar", "empresa") || p.responsable_id === me?.colaborador_id);
  const [agregando, setAgregando] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const refrescar = () => Promise.all([cliente.invalidateQueries({ queryKey: ["planes"] }), cliente.invalidateQueries({ queryKey: ["pendientes"] })]);
  const completar = async (id: string) => {
    const d = await pedir({ titulo: "Completar acción", campos: [{ nombre: "evidencia", etiqueta: "Evidencia de lo realizado", tipo: "area", requerido: true, min: 5 }], accion: "Completar" });
    if (!d) return;
    try {
      await api(`/encuestas/acciones/${id}/completar`, { method: "POST", body: d });
      await refrescar();
    } catch (e) {
      setError(e);
    }
  };
  const cerrar = async () => {
    const d = await pedir({ titulo: "Cerrar el plan", mensaje: "Describa el resultado. Se compara en la siguiente medición.", campos: [{ nombre: "cierre", etiqueta: "Resultado", tipo: "area", requerido: true, min: 10 }], accion: "Cerrar plan" });
    if (!d) return;
    try {
      await api(`/encuestas/planes/${p.id}/cerrar`, { method: "POST", body: d });
      await refrescar();
    } catch (e) {
      setError(e);
    }
  };
  const vencido = p.estado === "abierto" && p.fecha_limite < hoyISO();
  return (
    <Tarjeta className="p-5">
      <div className="mb-2 flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold">{p.dimension}{p.segmento && <span className="font-normal text-slate-500"> · {p.segmento.replace(/^\w+: /, "")}</span>}</p>
          <p className="text-xs text-slate-500">{p.encuesta} · partió de {numero(p.favorable_inicial ?? 0)} % favorable ({p.n_respuestas} respuestas)</p>
        </div>
        <div className="flex items-center gap-2">
          {vencido && <Insignia tono="peligro">Vencido</Insignia>}
          <Insignia tono={p.estado === "cerrado" ? "exito" : "info"}>{p.estado === "cerrado" ? "Cerrado" : `${p.avance} % de avance`}</Insignia>
        </div>
      </div>
      <p className="text-sm text-slate-700">{p.objetivo}</p>
      <p className="mt-1 text-xs text-slate-500">Responsable: {p.responsable_nombre} · hasta {fecha(p.fecha_limite)}</p>
      <ul className="mt-3 space-y-1.5">
        {p.acciones.map((a) => {
          const puedeCompletar = p.estado === "abierto" && !a.completada_el && (editable || a.responsable_id === me?.colaborador_id);
          return (
            <li key={a.id} className="flex items-start gap-2 text-sm">
              {a.completada_el ? <CheckmarkCircleRegular className="mt-0.5 size-4 shrink-0 text-emerald-600" /> : <CircleRegular className="mt-0.5 size-4 shrink-0 text-slate-300" />}
              <span className="flex-1">
                <span className={cn(a.completada_el && "text-slate-500")}>{a.descripcion}</span>
                <span className="block text-xs text-slate-500">{a.responsable_nombre} · {a.completada_el ? `completada el ${fecha(a.completada_el)}` : `hasta ${fecha(a.fecha_limite)}`}</span>
                {a.evidencia && <span className="block text-xs italic text-slate-500">{a.evidencia}</span>}
              </span>
              {puedeCompletar && <Boton tamano="sm" variante="secundario" onClick={() => void completar(a.id)}>Completar</Boton>}
            </li>
          );
        })}
      </ul>
      {p.cierre && <p className="mt-3 rounded-md bg-emerald-50 p-3 text-sm text-emerald-900">{p.cierre}</p>}
      <AlertaError error={error} />
      {editable && (
        <div className="mt-3 flex justify-end gap-2">
          <Boton tamano="sm" variante="secundario" onClick={() => setAgregando(true)}><AddRegular className="size-4" /> Acción</Boton>
          <Boton tamano="sm" onClick={() => void cerrar()}>Cerrar plan</Boton>
        </div>
      )}
      <Dialogo abierto={agregando} alCambiar={setAgregando} titulo="Nueva acción">{agregando && <NuevaAccion plan={p} alCerrar={() => setAgregando(false)} />}</Dialogo>
    </Tarjeta>
  );
}

function ListaPlanes({ propios }: { propios: boolean }) {
  const { empresa } = useEmpresa();
  const planes = useQuery({
    queryKey: ["planes", propios ? "mios" : empresa?.id],
    queryFn: () => (propios ? api<PlanAccion[]>("/encuestas/planes/mios") : api<PlanAccion[]>("/encuestas/planes", { query: { empresa_id: empresa!.id } })),
    enabled: propios || !!empresa,
  });
  if (planes.isLoading) return <Cargando />;
  if (planes.error) return <AlertaError error={planes.error} />;
  if (!planes.data?.length) return <Tarjeta className="p-6 text-center text-sm text-slate-500">{propios ? "No tiene planes ni acciones a su cargo." : "Aún no hay planes de acción. Créelos desde el diagnóstico."}</Tarjeta>;
  return <div className="grid gap-3 xl:grid-cols-2">{planes.data.map((p) => <TarjetaPlan key={p.id} p={p} />)}</div>;
}

export function PlanesAccion() {
  const { puede, me } = useSesion();
  const gestiona = puede("encuesta_resultado:ver", "empresa");
  return (
    <>
      <EncabezadoPagina titulo="Planes de acción" descripcion="Convierta los resultados de clima en acciones concretas, con responsables y fechas." />
      {gestiona ? (
        <Pestanas
          parametro="ver"
          pestanas={[
            { id: "planes", titulo: "Planes", contenido: <ListaPlanes propios={false} /> },
            ...(puede("encuestas:gestionar", "empresa") ? [{ id: "diagnostico", titulo: "Diagnóstico", contenido: <Diagnostico /> }] : []),
            ...(me?.colaborador_id ? [{ id: "mios", titulo: "A mi cargo", contenido: <ListaPlanes propios /> }] : []),
          ]}
        />
      ) : (
        <>
          <p className="mb-3 flex items-center gap-1.5 text-sm text-slate-600"><ClipboardTaskRegular className="size-4" /> Planes y acciones a su cargo</p>
          <ListaPlanes propios />
        </>
      )}
    </>
  );
}
