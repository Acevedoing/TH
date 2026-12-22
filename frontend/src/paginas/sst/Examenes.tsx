import { useQuery } from "@tanstack/react-query";
import { AddRegular, EyeRegular, LockClosedRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Dialogo, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertasSst, ConceptoAptitud, EstadoOrden, MomentoExamen, OrdenExamen, RestriccionMedica } from "@/lib/tipos";
import { pedir } from "@/components/Dialogos";

export const MOMENTOS: Record<MomentoExamen, string> = {
  ingreso: "Ingreso",
  periodico: "Periódico",
  egreso: "Egreso",
  post_incapacidad: "Post incapacidad",
  cambio_cargo: "Cambio de cargo",
};

const CONCEPTOS: Record<ConceptoAptitud, { texto: string; tono: "exito" | "aviso" | "neutro" | "peligro" }> = {
  apto: { texto: "Apto", tono: "exito" },
  apto_con_restricciones: { texto: "Apto con restricciones", tono: "aviso" },
  aplazado: { texto: "Aplazado", tono: "neutro" },
  no_apto: { texto: "No apto", tono: "peligro" },
};

const EXAMENES_SUGERIDOS = ["Examen médico ocupacional", "Audiometría", "Visiometría", "Optometría", "Espirometría", "Examen para trabajo en alturas", "Psicosensométrico", "Laboratorios"];

const INVALIDAR = [["ordenes-examen"], ["alertas-sst"], ["restricciones"]];

/** Pide la finalidad antes de mostrar un dato de salud: la consulta queda registrada (Ley 1581/2012). */
function LecturaSensible({ titulo, ruta, alCerrar, mostrar }: { titulo: string; ruta: string; alCerrar: () => void; mostrar: (datos: Record<string, string | null>) => React.ReactNode }) {
  const [finalidad, setFinalidad] = useState("");
  const leer = useAccion(() => api<Record<string, string | null>>(ruta, { method: "POST", body: { finalidad } }));
  return (
    <Dialogo abierto alCambiar={alCerrar} titulo={titulo} descripcion="Dato de salud: la consulta queda registrada con su finalidad.">
      {leer.data ? (
        <div className="space-y-3 text-sm">{mostrar(leer.data)}</div>
      ) : (
        <>
          <Campo etiqueta="¿Para qué lo consulta?"><Entrada value={finalidad} onChange={(e) => setFinalidad(e.target.value)} placeholder="Asignar tareas compatibles" /></Campo>
          <AlertaError error={leer.error} />
          <PieFormulario>
            <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
            <Boton disabled={finalidad.trim().length < 5} cargando={leer.isPending} onClick={() => leer.mutate(undefined)}><LockClosedRegular className="size-4" /> Consultar</Boton>
          </PieFormulario>
        </>
      )}
    </Dialogo>
  );
}

function NuevaOrden({ alCerrar }: { alCerrar: () => void }) {
  const [f, setF] = useState({ colaborador_id: "", momento: "periodico" as MomentoExamen, ips: "", fecha_orden: hoyISO(), fecha_programada: "" });
  const [examenes, setExamenes] = useState<string[]>(["Examen médico ocupacional"]);
  const crear = useAccion(
    () => api("/sst/examenes", { method: "POST", body: { ...f, ips: f.ips || null, fecha_programada: f.fecha_programada || null, examenes } }),
    { exito: "Orden registrada", invalidar: INVALIDAR },
  );
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Colaborador"><SelectorColaborador value={f.colaborador_id} onChange={(e) => setF({ ...f, colaborador_id: e.target.value })} /></Campo>
        <Campo etiqueta="Momento"><Seleccion value={f.momento} onChange={(e) => setF({ ...f, momento: e.target.value as MomentoExamen })}>{Object.entries(MOMENTOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
        <Campo etiqueta="IPS"><Entrada value={f.ips} onChange={(e) => setF({ ...f, ips: e.target.value })} /></Campo>
        <Campo etiqueta="Fecha de la orden"><Entrada type="date" value={f.fecha_orden} onChange={(e) => setF({ ...f, fecha_orden: e.target.value })} /></Campo>
        <Campo etiqueta="Programado para"><Entrada type="date" value={f.fecha_programada} onChange={(e) => setF({ ...f, fecha_programada: e.target.value })} /></Campo>
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium text-slate-700">Exámenes</legend>
        <div className="flex flex-wrap gap-1.5">
          {EXAMENES_SUGERIDOS.map((x) => {
            const activo = examenes.includes(x);
            return (
              <button key={x} type="button" aria-pressed={activo} onClick={() => setExamenes(activo ? examenes.filter((y) => y !== x) : [...examenes, x])} className={`min-h-11 rounded-full border px-3 py-1 text-xs md:min-h-7 ${activo ? "border-marca-600 bg-marca-50 text-marca-800" : "border-slate-300 text-slate-600 hover:bg-slate-50"}`}>
                {x}
              </button>
            );
          })}
        </div>
      </fieldset>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!f.colaborador_id || !examenes.length} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar orden</Boton>
      </PieFormulario>
    </div>
  );
}

function RegistrarResultado({ orden, alCerrar }: { orden: OrdenExamen; alCerrar: () => void }) {
  const [f, setF] = useState({ fecha_realizacion: hoyISO(), concepto: "apto" as ConceptoAptitud, recomendaciones: "", proximo_examen: "" });
  const [restriccion, setRestriccion] = useState({ descripcion: "", hasta: "" });
  const conRestriccion = f.concepto === "apto_con_restricciones";
  const guardar = useAccion(
    () => api(`/sst/examenes/${orden.id}/resultado`, {
      method: "POST",
      body: {
        ...f,
        recomendaciones: f.recomendaciones || null,
        proximo_examen: f.proximo_examen || null,
        restriccion: conRestriccion ? { descripcion: restriccion.descripcion, hasta: restriccion.hasta || null } : null,
      },
    }),
    { exito: "Resultado registrado", invalidar: INVALIDAR },
  );
  return (
    <div className="space-y-3">
      <Aviso tono="info">Registre solo el <b>concepto de aptitud</b> y las recomendaciones del certificado. La historia clínica la custodia la IPS y no se guarda aquí.</Aviso>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Realizado el"><Entrada type="date" value={f.fecha_realizacion} max={hoyISO()} onChange={(e) => setF({ ...f, fecha_realizacion: e.target.value })} /></Campo>
        <Campo etiqueta="Concepto"><Seleccion value={f.concepto} onChange={(e) => setF({ ...f, concepto: e.target.value as ConceptoAptitud })}>{Object.entries(CONCEPTOS).map(([k, v]) => <option key={k} value={k}>{v.texto}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Próximo examen"><Entrada type="date" value={f.proximo_examen} onChange={(e) => setF({ ...f, proximo_examen: e.target.value })} /></Campo>
      </div>
      <Campo etiqueta="Recomendaciones" ayuda="Se guardan cifradas; solo se ven con permiso de datos sensibles."><AreaTexto value={f.recomendaciones} onChange={(e) => setF({ ...f, recomendaciones: e.target.value })} /></Campo>
      {conRestriccion && (
        <div className="grid gap-3 rounded-md border border-slate-200 p-3 sm:grid-cols-[minmax(0,1fr)_10rem]">
          <Campo etiqueta="Restricción"><AreaTexto value={restriccion.descripcion} onChange={(e) => setRestriccion({ ...restriccion, descripcion: e.target.value })} placeholder="No levantar cargas de más de 15 kg" /></Campo>
          <Campo etiqueta="Hasta" ayuda="Vacío: indefinida"><Entrada type="date" value={restriccion.hasta} onChange={(e) => setRestriccion({ ...restriccion, hasta: e.target.value })} /></Campo>
        </div>
      )}
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={conRestriccion && restriccion.descripcion.trim().length < 3} cargando={guardar.isPending} onClick={() => guardar.mutate(undefined, { onSuccess: alCerrar })}>Guardar</Boton>
      </PieFormulario>
    </div>
  );
}

function Alertas() {
  const { empresa } = useEmpresa();
  const alertas = useQuery({ queryKey: ["alertas-sst", empresa?.id], queryFn: () => api<AlertasSst>("/sst/alertas", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const a = alertas.data;
  if (!a) return null;
  const tarjeta = (titulo: string, valor: string | number, detalle: string, alerta = false) => (
    <Tarjeta className="p-3 sm:p-4">
      <p className="text-xs font-medium text-slate-600">{titulo}</p>
      <p className={`mt-1 text-xl font-semibold tabular-nums sm:text-2xl ${alerta ? "text-red-600" : "text-slate-900"}`}>{valor}</p>
      <p className="text-xs text-slate-500">{detalle}</p>
    </Tarjeta>
  );
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
      {tarjeta("Órdenes vencidas", a.ordenes_vencidas.length, "Pasó la fecha límite sin resultado", a.ordenes_vencidas.length > 0)}
      {tarjeta("Periódicos próximos", a.periodicos_proximos.length, a.periodicos_proximos[0] ? `${a.periodicos_proximos[0].colaborador_nombre}: ${fecha(a.periodicos_proximos[0].proximo_examen)}` : "En los próximos 30 días")}
      {tarjeta("Restricciones vigentes", a.restricciones_vigentes, "Considérelas al asignar tareas")}
      {tarjeta("Próxima batería psicosocial", a.proxima_bateria ? fecha(a.proxima_bateria) : "—", "Res. 2764 de 2022")}
    </div>
  );
}

export function Examenes() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const sensibles = puede("datos_sensibles:leer", "empresa");
  const [estado, setEstado] = useState<EstadoOrden | "">("ordenada");
  const [nueva, setNueva] = useState(false);
  const [resultado, setResultado] = useState<OrdenExamen | null>(null);
  const [viendo, setViendo] = useState<OrdenExamen | null>(null);
  const ordenes = useQuery({
    queryKey: ["ordenes-examen", empresa?.id, estado],
    queryFn: () => api<OrdenExamen[]>("/sst/examenes", { query: { empresa_id: empresa?.id, estado } }),
    enabled: !!empresa,
  });
  const anular = useAccion(async (o: OrdenExamen) => {
    const datos = await pedir({ titulo: `Anular la orden de ${o.colaborador_nombre}`, campos: [{ nombre: "motivo", etiqueta: "Motivo", ayuda: "Por ejemplo: no asistió dentro del plazo." }], accion: "Anular orden" });
    if (!datos) return null;
    return api(`/sst/examenes/${o.id}/anular`, { method: "POST", body: { observacion: datos.motivo } });
  }, { invalidar: INVALIDAR });
  return (
    <>
      <Alertas />
      <Tarjeta>
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
          <h2 className="w-full text-sm font-semibold sm:w-auto">Órdenes de examen</h2>
          <Seleccion className="w-40! sm:ml-auto!" value={estado} onChange={(e) => setEstado(e.target.value as EstadoOrden | "")} aria-label="Estado">
            <option value="ordenada">Pendientes</option>
            <option value="realizada">Realizadas</option>
            <option value="anulada">Anuladas</option>
            <option value="">Todas</option>
          </Seleccion>
          <Boton onClick={() => setNueva(true)}><AddRegular className="size-4" /> Nueva orden</Boton>
        </div>
        <AlertaError error={anular.error} />
        <Tabla
          filas={ordenes.data}
          cargando={ordenes.isLoading}
          clave={(o) => o.id}
          vacio="No hay órdenes en este estado."
          columnas={[
            { titulo: "Colaborador", celda: (o) => <><p className="font-medium">{o.colaborador_nombre}</p><p className="text-xs text-slate-500">{o.cargo_nombre}</p></> },
            { titulo: "Momento", celda: (o) => MOMENTOS[o.momento] },
            { titulo: "Exámenes", celda: (o) => <span className="text-xs">{o.examenes.join(", ")}{o.ips && <span className="block text-slate-500">{o.ips}</span>}</span> },
            { titulo: "Orden", celda: (o) => <span className="text-xs">{fecha(o.fecha_orden)}{o.fecha_limite && <span className="block">límite {fecha(o.fecha_limite)}</span>}{o.vencida && <Insignia tono="peligro" className="mt-0.5!">Vencida</Insignia>}</span> },
            {
              titulo: "Resultado",
              celda: (o) => o.resultado ? (
                <div className="text-xs">
                  <Insignia tono={CONCEPTOS[o.resultado.concepto].tono}>{CONCEPTOS[o.resultado.concepto].texto}</Insignia>
                  <p className="mt-0.5 text-slate-500">{fecha(o.resultado.fecha_realizacion)}{o.resultado.proximo_examen && ` · próximo ${fecha(o.resultado.proximo_examen)}`}</p>
                  {o.resultado.tiene_recomendaciones && sensibles && <Boton className="mt-1!" tamano="sm" variante="secundario" onClick={() => setViendo(o)}><EyeRegular className="size-4" /> Recomendaciones</Boton>}
                </div>
              ) : o.estado === "anulada" ? <span className="text-xs text-slate-500">Anulada{o.observacion && `: ${o.observacion}`}</span> : null,
            },
            {
              titulo: "",
              celda: (o) => o.estado === "ordenada" && (
                <div className="flex gap-1">
                  <Boton tamano="sm" onClick={() => setResultado(o)}>Resultado</Boton>
                  <Boton tamano="sm" variante="fantasma" onClick={() => anular.mutate(o)}>Anular</Boton>
                </div>
              ),
            },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Nueva orden de examen" ancho="2xl"><NuevaOrden alCerrar={() => setNueva(false)} /></Dialogo>
      <Dialogo abierto={!!resultado} alCambiar={() => setResultado(null)} titulo="Resultado del examen" descripcion={resultado ? `${resultado.colaborador_nombre} · ${MOMENTOS[resultado.momento]}` : undefined} ancho="2xl">
        {resultado && <RegistrarResultado orden={resultado} alCerrar={() => setResultado(null)} />}
      </Dialogo>
      {viendo && <LecturaSensible titulo={`Recomendaciones — ${viendo.colaborador_nombre}`} ruta={`/sst/examenes/${viendo.id}/recomendaciones`} alCerrar={() => setViendo(null)} mostrar={(d) => <p className="whitespace-pre-wrap">{d.recomendaciones ?? "Sin recomendaciones."}</p>} />}
    </>
  );
}

function NuevaRestriccion({ alCerrar }: { alCerrar: () => void }) {
  const [f, setF] = useState({ colaborador_id: "", origen: "examen", descripcion: "", desde: hoyISO(), hasta: "" });
  const crear = useAccion(() => api("/sst/restricciones", { method: "POST", body: { ...f, hasta: f.hasta || null } }), { exito: "Restricción registrada", invalidar: INVALIDAR });
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Colaborador"><SelectorColaborador value={f.colaborador_id} onChange={(e) => setF({ ...f, colaborador_id: e.target.value })} /></Campo>
        <Campo etiqueta="Origen">
          <Seleccion value={f.origen} onChange={(e) => setF({ ...f, origen: e.target.value })}>
            <option value="examen">Examen médico</option>
            <option value="incapacidad">Incapacidad</option>
            <option value="calificacion_pcl">Calificación de pérdida de capacidad</option>
            <option value="otro">Otro</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Desde"><Entrada type="date" value={f.desde} onChange={(e) => setF({ ...f, desde: e.target.value })} /></Campo>
        <Campo etiqueta="Hasta" ayuda="Vacío: indefinida"><Entrada type="date" value={f.hasta} onChange={(e) => setF({ ...f, hasta: e.target.value })} /></Campo>
      </div>
      <Campo etiqueta="Restricción" ayuda="Se guarda cifrada."><AreaTexto value={f.descripcion} onChange={(e) => setF({ ...f, descripcion: e.target.value })} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!f.colaborador_id || f.descripcion.trim().length < 3} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton>
      </PieFormulario>
    </div>
  );
}

export function Restricciones() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const [todas, setTodas] = useState(false);
  const [nueva, setNueva] = useState(false);
  const [viendo, setViendo] = useState<RestriccionMedica | null>(null);
  const lista = useQuery({
    queryKey: ["restricciones", empresa?.id, todas],
    queryFn: () => api<RestriccionMedica[]>("/sst/restricciones", { query: { empresa_id: empresa?.id, solo_vigentes: !todas } }),
    enabled: !!empresa,
  });
  return (
    <Tarjeta>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
        <p className="w-full text-sm text-slate-600 lg:w-auto">La descripción es un dato de salud: se consulta con finalidad y queda registrada.</p>
        <Seleccion className="w-36! lg:ml-auto!" value={todas ? "todas" : "vigentes"} onChange={(e) => setTodas(e.target.value === "todas")} aria-label="Filtro">
          <option value="vigentes">Vigentes</option>
          <option value="todas">Todas</option>
        </Seleccion>
        <Boton onClick={() => setNueva(true)}><AddRegular className="size-4" /> Nueva restricción</Boton>
      </div>
      <Tabla
        filas={lista.data}
        cargando={lista.isLoading}
        clave={(r) => r.id}
        vacio="Sin restricciones."
        columnas={[
          { titulo: "Colaborador", celda: (r) => <span className="font-medium">{r.colaborador_nombre}</span> },
          { titulo: "Origen", celda: (r) => ({ examen: "Examen médico", incapacidad: "Incapacidad", calificacion_pcl: "Calificación PCL", otro: "Otro" })[r.origen] },
          { titulo: "Vigencia", celda: (r) => <span className="text-xs">{fecha(r.desde)} – {r.hasta ? fecha(r.hasta) : "indefinida"}</span> },
          { titulo: "Estado", celda: (r) => <Insignia tono={r.vigente ? "aviso" : "neutro"}>{r.vigente ? "Vigente" : "Terminada"}</Insignia> },
          { titulo: "", celda: (r) => puede("datos_sensibles:leer", "empresa") && <Boton tamano="sm" variante="secundario" onClick={() => setViendo(r)}><EyeRegular className="size-4" /> Ver</Boton> },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Nueva restricción médica" ancho="2xl"><NuevaRestriccion alCerrar={() => setNueva(false)} /></Dialogo>
      {viendo && (
        <LecturaSensible
          titulo={`Restricción — ${viendo.colaborador_nombre}`}
          ruta={`/sst/restricciones/${viendo.id}/leer`}
          alCerrar={() => setViendo(null)}
          mostrar={(d) => (
            <>
              <p className="whitespace-pre-wrap">{d.descripcion}</p>
              {d.seguimiento && <div><p className="text-xs font-medium text-slate-600">Seguimiento</p><p className="whitespace-pre-wrap">{d.seguimiento}</p></div>}
            </>
          )}
        />
      )}
    </Tarjeta>
  );
}
