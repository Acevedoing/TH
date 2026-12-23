import { useQuery } from "@tanstack/react-query";
import { AddRegular, DeleteRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { CeldaPersona } from "@/components/Iniciales";
import { AlertaError, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Filtro, Insignia, Pestanas, PieFormulario, Seleccion, Tabla, Tarjeta, Vacio } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { contar, fecha } from "@/lib/formato";
import type { AreaResponsable, EstadoProceso, PlantillaChecklist, PlantillaTarea, ProcesoResumen, TipoProceso } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

export const AREAS: Record<AreaResponsable, string> = {
  TH: "Talento Humano",
  JEFE: "Jefe inmediato",
  TI: "Tecnología",
  HSEQ: "HSEQ / SST",
  ALMACEN: "Almacén",
  CONTABILIDAD: "Contabilidad",
};

const ESTADOS: Record<EstadoProceso, { texto: string; tono: "info" | "exito" | "neutro" }> = {
  abierto: { texto: "Abierto", tono: "info" },
  cerrado: { texto: "Cerrado", tono: "exito" },
  cancelado: { texto: "Cancelado", tono: "neutro" },
};

export function EstadoProcesoInsignia({ estado }: { estado: EstadoProceso }) {
  return <Insignia tono={ESTADOS[estado].tono}>{ESTADOS[estado].texto}</Insignia>;
}

export function Avance({ valor }: { valor: number }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 overflow-hidden rounded bg-slate-100" role="progressbar" aria-label="Avance" aria-valuenow={valor} aria-valuemin={0} aria-valuemax={100}>
        <div className={valor === 100 ? "h-full bg-emerald-500" : "h-full bg-marca-600"} style={{ width: `${valor}%` }} />
      </div>
      <span className="text-xs tabular-nums text-slate-600">{valor} %</span>
    </div>
  );
}

function Procesos({ tipo }: { tipo: TipoProceso }) {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const [estado, setEstado] = useState<EstadoProceso | "">("abierto");
  const procesos = useQuery({
    queryKey: ["procesos", empresa?.id, tipo],
    queryFn: () => api<ProcesoResumen[]>("/ciclo-vida/procesos", { query: { empresa_id: empresa?.id, tipo } }),
    enabled: !!empresa,
  });
  const cuantos = (e: EstadoProceso) => procesos.data?.filter((p) => p.estado === e).length;
  return (
    <Tarjeta>
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
        <Filtro etiqueta="Estado" valor={estado} alCambiar={setEstado} opciones={[{ valor: "", etiqueta: "Todos", cantidad: procesos.data?.length }, { valor: "abierto", etiqueta: "Abiertos", cantidad: cuantos("abierto") }, { valor: "cerrado", etiqueta: "Cerrados", cantidad: cuantos("cerrado") }, { valor: "cancelado", etiqueta: "Cancelados", cantidad: cuantos("cancelado") }]} />
      </div>
      <Tabla
        filas={procesos.data?.filter((p) => !estado || p.estado === estado)}
        cargando={procesos.isLoading}
        clave={(p) => p.id}
        vacio={`Sin ${tipo === "onboarding" ? "ingresos" : "retiros"}${estado === "abierto" ? " abiertos" : ""}`}
        ilustracion={estado === "abierto" ? "alDia" : "personas"}
        alSeleccionar={(p) => navegar(`/ciclo-vida/${p.id}`)}
        columnas={[
          { titulo: "Colaborador", celda: (p) => <CeldaPersona nombre={p.colaborador_nombre} detalle={`${p.cargo_nombre} · ${p.area_nombre ?? "sin área"}`} /> },
          { titulo: tipo === "onboarding" ? "Ingreso" : "Retiro", celda: (p) => fecha(p.fecha_evento) },
          { titulo: "Contrato", celda: (p) => <span className="font-mono text-xs">{p.contrato_numero}</span> },
          { titulo: "Avance", celda: (p) => <Avance valor={p.avance} /> },
          { titulo: "Tareas", celda: (p) => <span>{p.tareas_hechas} de {p.tareas_total}{p.tareas_vencidas > 0 && p.estado === "abierto" && <Insignia tono="peligro" className="ml-2!">{contar(p.tareas_vencidas, "vencida")}</Insignia>}</span> },
          { titulo: "Estado", celda: (p) => <EstadoProcesoInsignia estado={p.estado} /> },
        ]}
      />
    </Tarjeta>
  );
}

function NuevaPlantilla({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const defecto = useQuery({ queryKey: ["plantillas-ciclo-defecto"], queryFn: () => api<Record<TipoProceso, PlantillaTarea[]>>("/ciclo-vida/plantillas/por-defecto") });
  const [tipo, setTipo] = useState<TipoProceso>("onboarding");
  const [cargo, setCargo] = useState("");
  const [nombre, setNombre] = useState("");
  const [tareas, setTareas] = useState<PlantillaTarea[] | null>(null);
  const lista = tareas ?? defecto.data?.[tipo] ?? [];
  const cambiar = (i: number, t: Partial<PlantillaTarea>) => setTareas(lista.map((x, j) => (j === i ? { ...x, ...t } : x)));
  const crear = useAccion(
    () => api("/ciclo-vida/plantillas", { method: "POST", body: { empresa_id: empresa?.id, tipo, cargo_id: cargo || null, nombre, tareas: lista } }),
    { exito: "Plantilla creada", invalidar: [["plantillas-ciclo"]] },
  );
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Tipo">
          <Seleccion value={tipo} onChange={(e) => { setTipo(e.target.value as TipoProceso); setTareas(null); }}>
            <option value="onboarding">Ingreso</option>
            <option value="offboarding">Retiro</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Cargo" ayuda="Vacío: aplica a todos los cargos">
          <Seleccion value={cargo} onChange={(e) => setCargo(e.target.value)}>
            <option value="">Todos los cargos</option>
            {cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Nombre"><Entrada value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ingreso de técnicos" /></Campo>
      </div>
      <div className="hidden grid-cols-[minmax(0,1fr)_11rem_4.5rem_6.5rem_2rem] gap-2 text-xs font-medium text-slate-500 md:grid" aria-hidden>
        <span>Tarea</span><span>Responsable</span><span>Días</span>
      </div>
      <div className="space-y-3 md:max-h-80 md:space-y-2 md:overflow-y-auto">
        {lista.map((t, i) => (
          <div key={i} className="grid grid-cols-[minmax(0,1fr)_4.5rem] items-center gap-2 border-b border-slate-100 pb-3 md:grid-cols-[minmax(0,1fr)_11rem_4.5rem_6.5rem_2rem] md:border-0 md:pb-0">
            <div className="col-span-2 md:col-span-1"><Entrada value={t.nombre} onChange={(e) => cambiar(i, { nombre: e.target.value })} aria-label={`Tarea ${i + 1}`} /></div>
            <Seleccion value={t.area_responsable} onChange={(e) => cambiar(i, { area_responsable: e.target.value as AreaResponsable })} aria-label={`Responsable de la tarea ${i + 1}`}>
              {Object.entries(AREAS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Seleccion>
            <Entrada type="number" min={0} value={t.dias_desde_evento} onChange={(e) => cambiar(i, { dias_desde_evento: Number(e.target.value) })} aria-label={`Días hábiles de la tarea ${i + 1}`} />
            <Casilla etiqueta="Obligatoria" checked={t.obligatoria} onChange={(e) => cambiar(i, { obligatoria: e.target.checked })} />
            <Boton type="button" tamano="icono" variante="fantasma" onClick={() => setTareas(lista.filter((_, j) => j !== i))} aria-label={`Quitar la tarea ${i + 1}`}><DeleteRegular /></Boton>
          </div>
        ))}
      </div>
      <Boton variante="secundario" tamano="sm" onClick={() => setTareas([...lista, { nombre: "", area_responsable: "TH", dias_desde_evento: 0, obligatoria: true }])}><AddRegular /> Agregar tarea</Boton>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={nombre.length < 3 || !lista.length} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Crear plantilla</Boton>
      </PieFormulario>
    </div>
  );
}

function Plantillas() {
  const { empresa } = useEmpresa();
  const [nueva, setNueva] = useState(false);
  const plantillas = useQuery({
    queryKey: ["plantillas-ciclo", empresa?.id],
    queryFn: () => api<PlantillaChecklist[]>("/ciclo-vida/plantillas", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa,
  });
  const retirar = useAccion((id: string) => api(`/ciclo-vida/plantillas/${id}`, { method: "DELETE" }), { exito: "Plantilla retirada", invalidar: [["plantillas-ciclo"]] });
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 sm:flex-nowrap">
        <Boton onClick={() => setNueva(true)}><AddRegular /> Nueva plantilla</Boton>
      </div>
      <AlertaError error={retirar.error} />
      <div className="grid gap-3 lg:grid-cols-2">
        {plantillas.data?.map((p) => (
          <Tarjeta key={p.id} className="p-4">
            <div className="mb-2 flex items-start justify-between gap-2">
              <div>
                <p className="font-medium">{p.nombre}</p>
                <p className="text-xs text-slate-500">{p.tipo === "onboarding" ? "Ingreso" : "Retiro"} · {p.cargo_nombre ?? "Todos los cargos"}</p>
              </div>
              <Boton variante="secundario" tamano="sm" onClick={() => void confirmar({ titulo: "¿Retirar la plantilla?", peligro: true }).then((ok) => ok && retirar.mutate(p.id))}>Retirar</Boton>
            </div>
            <ol className="list-decimal space-y-0.5 pl-5 text-sm">
              {p.tareas.map((t) => <li key={t.id}>{t.nombre} <span className="text-xs text-slate-500">· {AREAS[t.area_responsable]} · día {t.dias_desde_evento}{t.obligatoria ? "" : " · opcional"}</span></li>)}
            </ol>
          </Tarjeta>
        ))}
        {plantillas.data?.length === 0 && <Tarjeta><Vacio ilustracion="documento">Sin plantillas propias: se usa la lista por defecto</Vacio></Tarjeta>}
      </div>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Nueva plantilla" ancho="3xl">
        <NuevaPlantilla alCerrar={() => setNueva(false)} />
      </Dialogo>
    </>
  );
}

export function CicloVida() {
  return (
    <>
      <EncabezadoPagina titulo="Ingresos y retiros" />
      <Pestanas
        parametro="ver"
        pestanas={[
          { id: "onboarding", titulo: "Ingresos", contenido: <Procesos tipo="onboarding" /> },
          { id: "offboarding", titulo: "Retiros", contenido: <Procesos tipo="offboarding" /> },
          { id: "plantillas", titulo: "Plantillas", contenido: <Plantillas /> },
        ]}
      />
    </>
  );
}
