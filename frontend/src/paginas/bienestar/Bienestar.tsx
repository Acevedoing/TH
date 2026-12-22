import { useQuery } from "@tanstack/react-query";
import { AddRegular, PeopleRegular, PollRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { SelectorColaborador, useColaboradoresActivos } from "@/components/SelectorColaborador";
import { AlertaError, AreaTexto, Boton, BotonEnlace, Campo, Casilla, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cop, fecha, hoyISO } from "@/lib/formato";
import type { ActividadBienestar, BeneficioBienestar, BeneficioOtorgado, PlanBienestar, TipoActividadBienestar, TipoBeneficio } from "@/lib/tipos";
import { confirmar, pedir } from "@/components/Dialogos";

const TIPOS_ACTIVIDAD: Record<TipoActividadBienestar, string> = {
  recreativa: "Recreativa",
  cultural: "Cultural",
  salud: "Salud",
  integracion_familiar: "Integración familiar",
  deportiva: "Deportiva",
  reconocimiento: "Reconocimiento",
};

const TIPOS_BENEFICIO: Record<TipoBeneficio, string> = {
  salario_emocional: "Salario emocional",
  reconocimiento: "Reconocimiento",
  dia_libre: "Día libre",
  auxilio_extralegal: "Auxilio extralegal",
  auxilio_conectividad: "Auxilio de conectividad",
};

const INVALIDAR = [["planes-bienestar"], ["actividades-bienestar"]];

function NuevaActividad({ plan, alCerrar }: { plan: PlanBienestar; alCerrar: () => void }) {
  const [f, setF] = useState({ nombre: "", tipo: "recreativa" as TipoActividadBienestar, aliado: "", fecha_programada: `${plan.anio}-12-01`, presupuesto: "", incluye_familia: false, descripcion: "" });
  const crear = useAccion(
    () => api("/bienestar/actividades", { method: "POST", body: { ...f, plan_id: plan.id, aliado: f.aliado || null, descripcion: f.descripcion || null, presupuesto: f.presupuesto || "0" } }),
    { exito: "Actividad programada", invalidar: INVALIDAR },
  );
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Nombre" className="sm:col-span-2"><Entrada value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} placeholder="Día de la familia" /></Campo>
      <Campo etiqueta="Tipo"><Seleccion value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value as TipoActividadBienestar })}>{Object.entries(TIPOS_ACTIVIDAD).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
      <Campo etiqueta="Aliado" ayuda="Caja de compensación u otro"><Entrada value={f.aliado} onChange={(e) => setF({ ...f, aliado: e.target.value })} /></Campo>
      <Campo etiqueta="Fecha"><Entrada type="date" value={f.fecha_programada} onChange={(e) => setF({ ...f, fecha_programada: e.target.value })} /></Campo>
      <Campo etiqueta="Presupuesto (COP)"><Entrada type="number" min={0} value={f.presupuesto} onChange={(e) => setF({ ...f, presupuesto: e.target.value })} /></Campo>
      <div className="sm:col-span-2"><Casilla etiqueta="Incluye a la familia (admite acompañantes)" checked={f.incluye_familia} onChange={(e) => setF({ ...f, incluye_familia: e.target.checked })} /></div>
      <Campo etiqueta="Descripción" className="sm:col-span-2"><AreaTexto value={f.descripcion} onChange={(e) => setF({ ...f, descripcion: e.target.value })} /></Campo>
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={f.nombre.length < 3} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Programar</Boton></PieFormulario></div>
    </div>
  );
}

function Asistencia({ actividad, alCerrar }: { actividad: ActividadBienestar; alCerrar: () => void }) {
  const colaboradores = useColaboradoresActivos();
  const [marcados, setMarcados] = useState<string[]>([]);
  const [acompanantes, setAcompanantes] = useState(0);
  const actuales = useQuery({ queryKey: ["asistentes-bienestar", actividad.id], queryFn: () => api<{ colaborador_id: string; colaborador_nombre: string; acompanantes: number }[]>(`/bienestar/actividades/${actividad.id}/asistentes`) });
  const ya = new Set(actuales.data?.map((a) => a.colaborador_id));
  const guardar = useAccion(() => api(`/bienestar/actividades/${actividad.id}/asistentes`, { method: "POST", body: { colaborador_ids: marcados, acompanantes } }), { exito: "Asistencia registrada", invalidar: [...INVALIDAR, ["asistentes-bienestar"]] });
  return (
    <div className="space-y-3">
      <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto rounded-md border border-slate-200">
        {colaboradores.map((c) => (
          <li key={c.id} className="px-3 py-1.5">
            {ya.has(c.id) ? <span className="text-sm text-slate-500">{c.apellidos} {c.nombres} · ya registrado</span> : (
              <Casilla etiqueta={`${c.apellidos} ${c.nombres}`} checked={marcados.includes(c.id)} onChange={(e) => setMarcados(e.target.checked ? [...marcados, c.id] : marcados.filter((x) => x !== c.id))} />
            )}
          </li>
        ))}
      </ul>
      {actividad.incluye_familia && <Campo etiqueta="Acompañantes por persona"><Entrada type="number" min={0} max={20} value={acompanantes} onChange={(e) => setAcompanantes(Number(e.target.value))} /></Campo>}
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cerrar</Boton>
        <Boton disabled={!marcados.length} cargando={guardar.isPending} onClick={() => guardar.mutate(undefined, { onSuccess: () => setMarcados([]) })}>Registrar {marcados.length || ""}</Boton>
      </PieFormulario>
    </div>
  );
}

function PlanAnual() {
  const { empresa } = useEmpresa();
  const actual = new Date().getFullYear();
  const [anio, setAnio] = useState(actual);
  const [presupuesto, setPresupuesto] = useState("");
  const [nueva, setNueva] = useState(false);
  const [asistencia, setAsistencia] = useState<ActividadBienestar | null>(null);
  const planes = useQuery({ queryKey: ["planes-bienestar", empresa?.id], queryFn: () => api<PlanBienestar[]>("/bienestar/planes", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const plan = planes.data?.find((p) => p.anio === anio);
  const actividades = useQuery({ queryKey: ["actividades-bienestar", plan?.id], queryFn: () => api<ActividadBienestar[]>(`/bienestar/planes/${plan?.id}/actividades`), enabled: !!plan });
  const crearPlan = useAccion(() => api("/bienestar/planes", { method: "POST", body: { empresa_id: empresa?.id, anio, presupuesto_total: presupuesto } }), { exito: "Plan creado", invalidar: INVALIDAR });
  const cambiar = useAccion(async ({ id, estado }: { id: string; estado: "realizada" | "cancelada" }) => {
    if (estado === "realizada") {
      const datos = await pedir({ titulo: "Actividad realizada", mensaje: "Registre lo que costó realmente para medir la ejecución del presupuesto.", campos: [{ nombre: "costo", etiqueta: "Costo real (COP)", tipo: "numero", min: 0 }] });
      if (!datos) return null;
      return api(`/bienestar/actividades/${id}`, { method: "PATCH", body: { estado, costo_real: datos.costo } });
    }
    if (!(await confirmar({ titulo: "¿Cancelar la actividad?", peligro: true, accion: "Cancelar actividad" }))) return null;
    return api(`/bienestar/actividades/${id}`, { method: "PATCH", body: { estado } });
  }, { invalidar: INVALIDAR });
  const satisfaccion = useAccion((id: string) => api(`/bienestar/actividades/${id}/satisfaccion`, { method: "POST", body: { dias: 7 } }), { exito: "Encuesta de satisfacción enviada a los asistentes", invalidar: INVALIDAR });
  const ejecutado = plan ? Math.round((Number(plan.costo_ejecutado) * 100) / Math.max(1, Number(plan.presupuesto_total))) : 0;
  return (
    <>
      <div className="mb-3 flex items-center gap-2">
        <Seleccion className="w-28!" value={anio} onChange={(e) => setAnio(Number(e.target.value))} aria-label="Año">{[actual + 1, actual, actual - 1].map((a) => <option key={a} value={a}>{a}</option>)}</Seleccion>
        {plan && <Boton className="ml-auto!" onClick={() => setNueva(true)}><AddRegular className="size-4" /> Programar actividad</Boton>}
      </div>
      {!plan ? (
        <Tarjeta className="flex flex-wrap items-end gap-3 p-4">
          <p className="w-full text-sm text-slate-600">No hay plan de bienestar para {anio}.</p>
          <Campo etiqueta="Presupuesto anual (COP)"><Entrada type="number" min={0} value={presupuesto} onChange={(e) => setPresupuesto(e.target.value)} /></Campo>
          <Boton disabled={!presupuesto} cargando={crearPlan.isPending} onClick={() => crearPlan.mutate(undefined)}>Crear plan {anio}</Boton>
          <div className="w-full"><AlertaError error={crearPlan.error} /></div>
        </Tarjeta>
      ) : (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Tarjeta className="p-4"><dl><Dato titulo="Presupuesto">{cop(plan.presupuesto_total)}<span className="block text-xs text-slate-500">programado {cop(plan.presupuesto_programado)}</span></Dato></dl></Tarjeta>
            <Tarjeta className="p-4"><dl><Dato titulo="Ejecutado">{cop(plan.costo_ejecutado)}<span className="mt-1 block h-1.5 overflow-hidden rounded bg-slate-100"><span className="block h-full bg-marca-600" style={{ width: `${Math.min(100, ejecutado)}%` }} /></span><span className="text-xs text-slate-500">{ejecutado} % del presupuesto</span></Dato></dl></Tarjeta>
            <Tarjeta className="p-4"><dl><Dato titulo="Actividades">{plan.realizadas} de {plan.actividades} realizadas</Dato></dl></Tarjeta>
            <Tarjeta className="p-4"><dl><Dato titulo="Cobertura">{plan.cobertura_pct ? `${Number(plan.cobertura_pct).toLocaleString("es-CO")} %` : "—"}<span className="block text-xs text-slate-500">{plan.participaciones} participaciones</span></Dato></dl></Tarjeta>
          </div>
          <AlertaError error={cambiar.error ?? satisfaccion.error} />
          <Tarjeta>
            <Tabla
              filas={actividades.data}
              cargando={actividades.isLoading}
              clave={(a) => a.id}
              vacio="Sin actividades programadas."
              columnas={[
                { titulo: "Actividad", celda: (a) => <><p className="font-medium">{a.nombre}</p><p className="text-xs text-slate-500">{TIPOS_ACTIVIDAD[a.tipo]}{a.aliado && ` · ${a.aliado}`}{a.incluye_familia && " · con familia"}</p></> },
                { titulo: "Fecha", celda: (a) => fecha(a.fecha_programada) },
                { titulo: "Presupuesto / costo", celda: (a) => <span className="text-xs tabular-nums">{cop(a.presupuesto)}{a.costo_real && <span className="block">real {cop(a.costo_real)}</span>}</span> },
                { titulo: "Asistentes", celda: (a) => <span className="tabular-nums">{a.asistentes}{a.acompanantes > 0 && ` + ${a.acompanantes}`}</span> },
                { titulo: "Estado", celda: (a) => <Insignia tono={a.estado === "realizada" ? "exito" : a.estado === "cancelada" ? "neutro" : "info"}>{a.estado === "realizada" ? "Realizada" : a.estado === "cancelada" ? "Cancelada" : "Programada"}</Insignia> },
                {
                  titulo: "",
                  celda: (a) => (
                    <div className="flex flex-wrap items-center gap-1">
                      {a.estado !== "cancelada" && <Boton tamano="sm" variante="secundario" onClick={() => setAsistencia(a)}><PeopleRegular className="size-4" /> Asistencia</Boton>}
                      {a.estado === "programada" && <Boton tamano="sm" onClick={() => cambiar.mutate({ id: a.id, estado: "realizada" })}>Realizada</Boton>}
                      {a.estado === "programada" && <Boton tamano="sm" variante="fantasma" onClick={() => cambiar.mutate({ id: a.id, estado: "cancelada" })}>Cancelar</Boton>}
                      {a.estado === "realizada" && !a.aplicacion_encuesta_id && <Boton tamano="sm" variante="secundario" title="Encuesta anónima a los asistentes (mínimo 5)" onClick={() => satisfaccion.mutate(a.id)}><PollRegular className="size-4" /> Satisfacción</Boton>}
                      {a.aplicacion_encuesta_id && <BotonEnlace tamano="sm" variante="fantasma" a={`/encuestas/aplicaciones/${a.aplicacion_encuesta_id}`}>Ver satisfacción</BotonEnlace>}
                    </div>
                  ),
                },
              ]}
            />
          </Tarjeta>
          <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Programar actividad" ancho="2xl"><NuevaActividad plan={plan} alCerrar={() => setNueva(false)} /></Dialogo>
          <Dialogo abierto={!!asistencia} alCambiar={() => setAsistencia(null)} titulo={`Asistencia — ${asistencia?.nombre ?? ""}`}>{asistencia && <Asistencia actividad={asistencia} alCerrar={() => setAsistencia(null)} />}</Dialogo>
        </>
      )}
    </>
  );
}

function Beneficios() {
  const { empresa } = useEmpresa();
  const anio = new Date().getFullYear();
  const [nuevo, setNuevo] = useState({ nombre: "", tipo: "salario_emocional" as TipoBeneficio, constituye_salario: false, valor: "" });
  const [otorgar, setOtorgar] = useState({ beneficio_id: "", colaborador_id: "", fecha: hoyISO(), valor: "", motivo: "", genera_novedad_prenomina: false });
  const [abierto, setAbierto] = useState(false);
  const catalogo = useQuery({ queryKey: ["beneficios", empresa?.id], queryFn: () => api<BeneficioBienestar[]>("/bienestar/beneficios", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const otorgados = useQuery({ queryKey: ["otorgados", empresa?.id, anio], queryFn: () => api<BeneficioOtorgado[]>("/bienestar/otorgados", { query: { empresa_id: empresa?.id, anio } }), enabled: !!empresa });
  const crear = useAccion(() => api("/bienestar/beneficios", { method: "POST", body: { ...nuevo, empresa_id: empresa?.id, valor: nuevo.valor || null } }), { exito: "Beneficio creado", invalidar: [["beneficios"]] });
  const dar = useAccion(() => api("/bienestar/otorgados", { method: "POST", body: { ...otorgar, valor: otorgar.valor || null } }), { exito: "Beneficio otorgado", invalidar: [["otorgados"]] });
  const anular = useAccion((id: string) => api(`/bienestar/otorgados/${id}/anular`, { method: "POST" }), { invalidar: [["otorgados"]] });
  return (
    <div className="grid gap-4 xl:grid-cols-[22rem_1fr]">
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Catálogo</h2>
        <div className="space-y-2 border-b border-slate-100 p-3">
          <Entrada placeholder="Nombre" value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} aria-label="Nombre" />
          <div className="grid grid-cols-2 gap-2">
            <Seleccion value={nuevo.tipo} onChange={(e) => setNuevo({ ...nuevo, tipo: e.target.value as TipoBeneficio, constituye_salario: e.target.value === "auxilio_conectividad" ? false : nuevo.constituye_salario })} aria-label="Tipo">{Object.entries(TIPOS_BENEFICIO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion>
            <Entrada type="number" min={0} placeholder="Valor (opcional)" value={nuevo.valor} onChange={(e) => setNuevo({ ...nuevo, valor: e.target.value })} aria-label="Valor" />
          </div>
          <Casilla etiqueta="Constituye salario (CST art. 128)" disabled={nuevo.tipo === "auxilio_conectividad"} checked={nuevo.constituye_salario} onChange={(e) => setNuevo({ ...nuevo, constituye_salario: e.target.checked })} />
          <AlertaError error={crear.error} />
          <Boton className="w-full!" disabled={nuevo.nombre.length < 2} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: () => setNuevo({ ...nuevo, nombre: "", valor: "" }) })}>Agregar</Boton>
        </div>
        <ul className="divide-y divide-slate-100 text-sm">
          {catalogo.data?.map((b) => (
            <li key={b.id} className="px-4 py-2">
              <p>{b.nombre}</p>
              <p className="text-xs text-slate-500">{TIPOS_BENEFICIO[b.tipo]} · {b.constituye_salario ? "constituye salario" : "no constituye salario"}{b.valor && ` · ${cop(b.valor)}`}</p>
            </li>
          ))}
        </ul>
      </Tarjeta>
      <Tarjeta>
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold">Otorgados en {anio}</h2>
          <Boton tamano="sm" onClick={() => setAbierto(true)}><AddRegular className="size-4" /> Otorgar</Boton>
        </div>
        <AlertaError error={anular.error} />
        <Tabla
          filas={otorgados.data}
          cargando={otorgados.isLoading}
          clave={(o) => o.id}
          vacio="Aún no se han otorgado beneficios este año."
          columnas={[
            { titulo: "Colaborador", celda: (o) => <span className="font-medium">{o.colaborador_nombre}</span> },
            { titulo: "Fecha", celda: (o) => fecha(o.fecha) },
            { titulo: "Beneficio", celda: (o) => <><p>{o.beneficio_nombre}</p><p className="text-xs text-slate-500">{o.motivo}</p></> },
            { titulo: "Valor", celda: (o) => <span className="text-xs">{o.valor ? cop(o.valor) : "—"}{o.genera_novedad_prenomina && <Insignia className="ml-1!" tono="info">Prenómina</Insignia>}</span> },
            { titulo: "", className: "text-right", celda: (o) => o.anulado ? <Insignia>Anulado</Insignia> : <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Anular el beneficio otorgado?", peligro: true }).then((ok) => ok && anular.mutate(o.id))}>Anular</Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={abierto} alCambiar={setAbierto} titulo="Otorgar beneficio" ancho="2xl">
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo etiqueta="Beneficio"><Seleccion value={otorgar.beneficio_id} onChange={(e) => setOtorgar({ ...otorgar, beneficio_id: e.target.value })}><option value="">Seleccione…</option>{catalogo.data?.map((b) => <option key={b.id} value={b.id}>{b.nombre}</option>)}</Seleccion></Campo>
          <Campo etiqueta="Colaborador"><SelectorColaborador value={otorgar.colaborador_id} onChange={(e) => setOtorgar({ ...otorgar, colaborador_id: e.target.value })} /></Campo>
          <Campo etiqueta="Fecha"><Entrada type="date" value={otorgar.fecha} onChange={(e) => setOtorgar({ ...otorgar, fecha: e.target.value })} /></Campo>
          <Campo etiqueta="Valor" ayuda="Vacío: el valor del catálogo"><Entrada type="number" min={0} value={otorgar.valor} onChange={(e) => setOtorgar({ ...otorgar, valor: e.target.value })} /></Campo>
          <Campo etiqueta="Motivo" className="sm:col-span-2"><Entrada value={otorgar.motivo} onChange={(e) => setOtorgar({ ...otorgar, motivo: e.target.value })} /></Campo>
          <div className="sm:col-span-2"><Casilla etiqueta="Llevar a la prenómina del periodo" checked={otorgar.genera_novedad_prenomina} onChange={(e) => setOtorgar({ ...otorgar, genera_novedad_prenomina: e.target.checked })} /></div>
          <div className="sm:col-span-2"><AlertaError error={dar.error} /></div>
          <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={() => setAbierto(false)}>Cancelar</Boton><Boton disabled={!otorgar.beneficio_id || !otorgar.colaborador_id || otorgar.motivo.length < 3} cargando={dar.isPending} onClick={() => dar.mutate(undefined, { onSuccess: () => setAbierto(false) })}>Otorgar</Boton></PieFormulario></div>
        </div>
      </Dialogo>
    </div>
  );
}

export function Bienestar() {
  return (
    <>
      <EncabezadoPagina titulo="Bienestar" descripcion="Plan anual de bienestar, actividades con asistencia y satisfacción, y beneficios." />
      <Pestanas parametro="ver" pestanas={[{ id: "plan", titulo: "Plan y actividades", contenido: <PlanAnual /> }, { id: "beneficios", titulo: "Beneficios", contenido: <Beneficios /> }]} />
    </>
  );
}
