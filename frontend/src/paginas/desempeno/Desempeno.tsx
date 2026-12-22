import { useQuery } from "@tanstack/react-query";
import { AddRegular, ChevronDownRegular, DeleteRegular, RocketRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertaError, Aviso, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha } from "@/lib/formato";
import type { CicloDesempeno, Competencia, CompetenciaCargo, EstadoEvaluacion, EvaluacionResumen, Metodologia, PeriodoPrueba } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

export const ESTADO_EVALUACION: Record<EstadoEvaluacion, { texto: string; tono: "info" | "exito" | "neutro" }> = {
  en_curso: { texto: "En curso", tono: "info" },
  completada: { texto: "Consolidada", tono: "exito" },
  calibrada: { texto: "Calibrada", tono: "exito" },
};

const METODOLOGIAS: Record<Metodologia, string> = {
  "90": "90° — jefe inmediato",
  "180": "180° — jefe y autoevaluación",
  "360": "360° — jefe, auto, pares y colaboradores",
};

export function Puntaje({ valor }: { valor: string | null }) {
  if (valor === null) return <span className="text-slate-500">—</span>;
  const n = Number(valor);
  return <span className={`font-semibold tabular-nums ${n >= 80 ? "text-emerald-700" : n >= 60 ? "text-amber-700" : "text-red-600"}`}>{n.toLocaleString("es-CO")}</span>;
}

function NuevoCiclo({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const anio = new Date().getFullYear();
  const [f, setF] = useState({ nombre: `Evaluación de desempeño ${anio}`, tipo: "anual", metodologia: "180" as Metodologia, desde: `${anio}-01-01`, hasta: `${anio}-12-31`, peso_objetivos: 40, peso_competencias: 60 });
  const crear = useAccion(() => api("/desempeno/ciclos", { method: "POST", body: { ...f, empresa_id: empresa?.id } }), { exito: "Ciclo creado", invalidar: [["ciclos"]] });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Nombre" className="sm:col-span-2"><Entrada value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} /></Campo>
      <Campo etiqueta="Tipo"><Seleccion value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })}><option value="anual">Anual</option><option value="semestral">Semestral</option></Seleccion></Campo>
      <Campo etiqueta="Metodología"><Seleccion value={f.metodologia} onChange={(e) => setF({ ...f, metodologia: e.target.value as Metodologia })}>{Object.entries(METODOLOGIAS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
      <Campo etiqueta="Desde"><Entrada type="date" value={f.desde} onChange={(e) => setF({ ...f, desde: e.target.value })} /></Campo>
      <Campo etiqueta="Hasta"><Entrada type="date" value={f.hasta} onChange={(e) => setF({ ...f, hasta: e.target.value })} /></Campo>
      <Campo etiqueta="Peso de objetivos (%)"><Entrada type="number" min={0} max={100} value={f.peso_objetivos} onChange={(e) => setF({ ...f, peso_objetivos: Number(e.target.value), peso_competencias: 100 - Number(e.target.value) })} /></Campo>
      <Campo etiqueta="Peso de competencias (%)"><Entrada type="number" value={f.peso_competencias} disabled /></Campo>
      <p className="text-xs text-slate-500 sm:col-span-2">En 360° las calificaciones de pares y colaboradores son anónimas; si hay menos de 3 de un tipo, se agrupan como «otros».</p>
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Crear ciclo</Boton></PieFormulario></div>
    </div>
  );
}

function DetalleCiclo({ ciclo }: { ciclo: CicloDesempeno }) {
  const navegar = useNavigate();
  const evaluaciones = useQuery({ queryKey: ["evaluaciones-ciclo", ciclo.id], queryFn: () => api<EvaluacionResumen[]>(`/desempeno/ciclos/${ciclo.id}/evaluaciones`) });
  return (
    <Tabla
      filas={evaluaciones.data}
      cargando={evaluaciones.isLoading}
      clave={(e) => e.id}
      vacio="El ciclo aún no se ha lanzado."
      alSeleccionar={(e) => navegar(`/desempeno/evaluaciones/${e.id}`)}
      columnas={[
        { titulo: "Evaluado", celda: (e) => <><p className="font-medium">{e.evaluado_nombre}</p><p className="text-xs text-slate-500">{e.cargo_nombre}</p></> },
        { titulo: "Jefe", celda: (e) => e.jefe_nombre ?? "—" },
        { titulo: "Evaluadores", celda: (e) => <span className="tabular-nums">{e.evaluadores_completos}/{e.evaluadores_total}</span> },
        { titulo: "Puntaje", celda: (e) => <Puntaje valor={e.puntaje_final} /> },
        { titulo: "Estado", celda: (e) => <Insignia tono={ESTADO_EVALUACION[e.estado].tono}>{ESTADO_EVALUACION[e.estado].texto}</Insignia> },
      ]}
    />
  );
}

function Ciclos() {
  const { empresa } = useEmpresa();
  const { areas } = useCatalogoOrganizacion(empresa?.id);
  const [nuevo, setNuevo] = useState(false);
  const [abierto, setAbierto] = useState<string | null>(null);
  const [lanzando, setLanzando] = useState<CicloDesempeno | null>(null);
  const [areaIds, setAreaIds] = useState<string[]>([]);
  const ciclos = useQuery({ queryKey: ["ciclos", empresa?.id], queryFn: () => api<CicloDesempeno[]>("/desempeno/ciclos", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const lanzar = useAccion(
    () => api<{ evaluaciones: number; omitidos: { colaborador_nombre: string; motivo: string }[] }>(`/desempeno/ciclos/${lanzando?.id}/lanzar`, { method: "POST", body: { area_ids: areaIds } }),
    { exito: "Ciclo lanzado", invalidar: [["ciclos"], ["evaluaciones-ciclo"]] },
  );
  const cerrar = useAccion((id: string) => api(`/desempeno/ciclos/${id}/cerrar`, { method: "POST" }), { exito: "Ciclo cerrado", invalidar: [["ciclos"]] });
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-3 sm:flex-nowrap">
        <p className="text-sm text-slate-600">Cada evaluado se califica en las competencias de su cargo; el jefe fija y mide sus objetivos.</p>
        <Boton className="ml-auto!" onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Nuevo ciclo</Boton>
      </div>
      <AlertaError error={cerrar.error} />
      {lanzar.data && lanzar.data.omitidos.length > 0 && (
        <div className="mb-3"><Aviso>
          <p className="font-medium">{lanzar.data.evaluaciones} evaluaciones creadas; {lanzar.data.omitidos.length} personas omitidas:</p>
          <ul className="mt-1 list-disc pl-5 text-xs">{lanzar.data.omitidos.map((o) => <li key={o.colaborador_nombre}>{o.colaborador_nombre}: {o.motivo}</li>)}</ul>
        </Aviso></div>
      )}
      <div className="space-y-3">
        {ciclos.data?.map((c) => (
          <Tarjeta key={c.id}>
            <div className="flex flex-wrap items-center gap-3 px-4 py-3">
              <button type="button" className="flex min-w-0 items-start gap-2 text-left" aria-expanded={abierto === c.id} onClick={() => setAbierto(abierto === c.id ? null : c.id)}>
                <ChevronDownRegular className={cn("mt-0.5 size-4 shrink-0 text-slate-500 transition-transform", abierto !== c.id && "-rotate-90")} />
                <span>
                <span className="block font-medium">{c.nombre}</span>
                <span className="block text-xs text-slate-500">{fecha(c.desde)} – {fecha(c.hasta)} · {METODOLOGIAS[c.metodologia]} · objetivos {c.pesos.objetivos} % / competencias {c.pesos.competencias} %</span>
                </span>
              </button>
              <span className="ml-auto text-sm tabular-nums text-slate-600">{c.completadas}/{c.evaluaciones} consolidadas</span>
              <Insignia tono={c.estado === "abierto" ? "info" : c.estado === "cerrado" ? "exito" : "neutro"}>{c.estado === "borrador" ? "Borrador" : c.estado === "abierto" ? "Abierto" : "Cerrado"}</Insignia>
              {c.estado === "borrador" && <Boton tamano="sm" onClick={() => { setAreaIds([]); setLanzando(c); }}><RocketRegular className="size-4" /> Lanzar</Boton>}
              {c.estado === "abierto" && <Boton tamano="sm" variante="secundario" onClick={() => void confirmar({ titulo: "¿Cerrar el ciclo? Ya no se podrá calibrar." }).then((ok) => ok && cerrar.mutate(c.id))}>Cerrar</Boton>}
            </div>
            {abierto === c.id && <div className="border-t border-slate-100"><DetalleCiclo ciclo={c} /></div>}
          </Tarjeta>
        ))}
        {ciclos.data?.length === 0 && <Tarjeta className="p-5 text-sm text-slate-600">Aún no hay ciclos de evaluación.</Tarjeta>}
      </div>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo ciclo de evaluación" ancho="2xl"><NuevoCiclo alCerrar={() => setNuevo(false)} /></Dialogo>
      <Dialogo abierto={!!lanzando} alCambiar={() => setLanzando(null)} titulo={`Lanzar ${lanzando?.nombre ?? ""}`} descripcion="Se crea una evaluación por cada colaborador activo con jefe y competencias en su cargo.">
        <Campo etiqueta="Áreas (vacío: toda la empresa)">
          <div className="flex flex-wrap gap-1.5">
            {areas.map((a) => {
              const activo = areaIds.includes(a.id);
              return <button key={a.id} type="button" aria-pressed={activo} onClick={() => setAreaIds(activo ? areaIds.filter((x) => x !== a.id) : [...areaIds, a.id])} className={`rounded-full border px-3 py-1.5 text-xs ${activo ? "border-marca-600 bg-marca-50 text-marca-800" : "border-slate-300 text-slate-600"}`}>{a.nombre}</button>;
            })}
          </div>
        </Campo>
        <AlertaError error={lanzar.error} />
        <PieFormulario>
          <Boton variante="secundario" onClick={() => setLanzando(null)}>Cancelar</Boton>
          <Boton cargando={lanzar.isPending} onClick={() => lanzar.mutate(undefined, { onSuccess: () => { setAbierto(lanzando?.id ?? null); setLanzando(null); } })}>Lanzar</Boton>
        </PieFormulario>
      </Dialogo>
    </>
  );
}

function PeriodosPrueba() {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const lista = useQuery({ queryKey: ["periodos-prueba", empresa?.id], queryFn: () => api<PeriodoPrueba[]>("/desempeno/periodo-prueba", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const evaluar = useAccion((contratoId: string) => api<EvaluacionResumen>(`/desempeno/periodo-prueba/${contratoId}`, { method: "POST" }), { invalidar: [["periodos-prueba"]] });
  return (
    <Tarjeta>
      <p className="border-b border-slate-100 px-4 py-3 text-sm text-slate-600">Periodos de prueba vigentes (CST art. 78). La evaluación la hace el jefe inmediato antes del vencimiento; la decisión de continuar es de la empresa.</p>
      <AlertaError error={evaluar.error} />
      <Tabla
        filas={lista.data}
        cargando={lista.isLoading}
        clave={(p) => p.contrato_id}
        vacio="No hay periodos de prueba en curso."
        columnas={[
          { titulo: "Colaborador", celda: (p) => <><p className="font-medium">{p.colaborador_nombre}</p><p className="text-xs text-slate-500">{p.cargo_nombre} · jefe {p.jefe_nombre ?? "sin asignar"}</p></> },
          { titulo: "Periodo", celda: (p) => <span className="text-xs">{fecha(p.inicio)} – {fecha(p.fin)}</span> },
          {
            titulo: "Vence",
            celda: (p) => p.dias_restantes < 0
              ? <Insignia>Terminó</Insignia>
              : <Insignia tono={p.dias_restantes <= 15 && p.estado !== "completada" ? "peligro" : "neutro"}>{p.dias_restantes === 0 ? "Hoy" : `en ${p.dias_restantes} días`}</Insignia>,
          },
          {
            titulo: "Evaluación",
            celda: (p) => p.evaluacion_id
              ? <button className="text-left text-sm text-marca-800 hover:underline" onClick={() => navegar(`/desempeno/evaluaciones/${p.evaluacion_id}`)}>{ESTADO_EVALUACION[p.estado!].texto}{p.decision && ` · ${p.decision === "continuar" ? "continúa" : "no continúa"}`}</button>
              : <Boton tamano="sm" cargando={evaluar.isPending && evaluar.variables === p.contrato_id} onClick={() => evaluar.mutate(p.contrato_id, { onSuccess: (e) => navegar(`/desempeno/evaluaciones/${e.id}`) })}>Evaluar</Boton>,
          },
        ]}
      />
    </Tarjeta>
  );
}

function Competencias() {
  const { empresa } = useEmpresa();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const [nombre, setNombre] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const [fila, setFila] = useState({ cargo_id: "", competencia_id: "", nivel_esperado: 3 });
  const lista = useQuery({ queryKey: ["competencias", empresa?.id], queryFn: () => api<Competencia[]>("/desempeno/competencias", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const matriz = useQuery({ queryKey: ["competencias-cargo", empresa?.id], queryFn: () => api<CompetenciaCargo[]>("/desempeno/competencias-cargo", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const crear = useAccion(() => api("/desempeno/competencias", { method: "POST", body: { empresa_id: empresa?.id, nombre, descripcion: descripcion || null } }), { exito: "Competencia creada", invalidar: [["competencias"]] });
  const asignar = useAccion(() => api("/desempeno/competencias-cargo", { method: "POST", body: fila }), { invalidar: [["competencias-cargo"]] });
  const quitar = useAccion((id: string) => api(`/desempeno/competencias-cargo/${id}`, { method: "DELETE" }), { invalidar: [["competencias-cargo"]] });
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Catálogo de competencias</h2>
        <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] border-b border-slate-100 p-3">
          <Entrada placeholder="Nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} aria-label="Nombre" />
          <Entrada placeholder="Descripción (opcional)" value={descripcion} onChange={(e) => setDescripcion(e.target.value)} aria-label="Descripción" />
          <Boton disabled={nombre.length < 2} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: () => { setNombre(""); setDescripcion(""); } })}>Crear</Boton>
        </div>
        <AlertaError error={crear.error} />
        <Tabla filas={lista.data} cargando={lista.isLoading} clave={(c) => c.id} vacio="Sin competencias." columnas={[{ titulo: "Competencia", celda: (c) => <><p>{c.nombre}</p>{c.descripcion && <p className="text-xs text-slate-500">{c.descripcion}</p>}</> }]} />
      </Tarjeta>
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Competencias por cargo y nivel esperado</h2>
        <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_4.5rem_auto] border-b border-slate-100 p-3">
          <Seleccion value={fila.cargo_id} onChange={(e) => setFila({ ...fila, cargo_id: e.target.value })} aria-label="Cargo"><option value="">Cargo…</option>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion>
          <Seleccion value={fila.competencia_id} onChange={(e) => setFila({ ...fila, competencia_id: e.target.value })} aria-label="Competencia"><option value="">Competencia…</option>{lista.data?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion>
          <Entrada type="number" min={1} max={10} value={fila.nivel_esperado} onChange={(e) => setFila({ ...fila, nivel_esperado: Number(e.target.value) })} aria-label="Nivel esperado" />
          <Boton disabled={!fila.cargo_id || !fila.competencia_id} cargando={asignar.isPending} onClick={() => asignar.mutate(undefined)}>Asignar</Boton>
        </div>
        <AlertaError error={asignar.error ?? quitar.error} />
        <Tabla
          filas={matriz.data}
          cargando={matriz.isLoading}
          clave={(m) => m.id}
          vacio="Ningún cargo tiene competencias."
          columnas={[
            { titulo: "Cargo", celda: (m) => m.cargo_nombre },
            { titulo: "Competencia", celda: (m) => m.competencia_nombre },
            { titulo: "Nivel", celda: (m) => m.nivel_esperado },
            { titulo: "", className: "text-right", celda: (m) => <Boton tamano="icono" variante="fantasma" onClick={() => quitar.mutate(m.id)} aria-label={`Quitar ${m.competencia_nombre} de ${m.cargo_nombre}`}><DeleteRegular /></Boton> },
          ]}
        />
      </Tarjeta>
    </div>
  );
}

export function Desempeno() {
  return (
    <>
      <EncabezadoPagina titulo="Desempeño" descripcion="Ciclos de evaluación 90°, 180° y 360°, periodo de prueba y competencias por cargo." />
      <Pestanas
        parametro="ver"
        pestanas={[
          { id: "ciclos", titulo: "Ciclos", contenido: <Ciclos /> },
          { id: "prueba", titulo: "Periodo de prueba", contenido: <PeriodosPrueba /> },
          { id: "competencias", titulo: "Competencias", contenido: <Competencias /> },
        ]}
      />
    </>
  );
}
