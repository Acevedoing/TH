import { useQuery } from "@tanstack/react-query";
import { AddRegular, LockClosedRegular, VoteRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, contar, etiqueta, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Comite, EleccionComite, MiEleccion, ReunionComite, TipoComite } from "@/lib/tipos";
import { confirmar, pedir } from "@/components/Dialogos";

export const TIPOS_COMITE: Record<TipoComite, string> = {
  copasst: "COPASST",
  vigia_sst: "Vigía de SST",
  convivencia: "Comité de Convivencia Laboral",
  brigada: "Brigada de emergencias",
  otro: "Otro comité",
};

const INVALIDAR = [["comites"], ["elecciones"], ["reuniones-comite"]];

function NuevoComite({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const [f, setF] = useState({ tipo: "copasst" as TipoComite, nombre: "", periodo_desde: hoyISO() });
  const crear = useAccion(() => api("/comites", { method: "POST", body: { ...f, empresa_id: empresa?.id, nombre: f.nombre || null } }), { exito: "Comité creado", invalidar: INVALIDAR });
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Tipo"><Seleccion value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value as TipoComite })}>{Object.entries(TIPOS_COMITE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Inicio del periodo" ayuda="La vigencia legal se calcula sola"><Entrada type="date" value={f.periodo_desde} onChange={(e) => setF({ ...f, periodo_desde: e.target.value })} /></Campo>
        <Campo etiqueta="Nombre (opcional)" className="sm:col-span-2"><Entrada value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} /></Campo>
      </div>
      <p className="text-xs text-slate-500">Con menos de 10 trabajadores corresponde un vigía de SST en lugar del COPASST; el sistema lo valida según la planta activa.</p>
      <AlertaError error={crear.error} />
      <PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Crear</Boton></PieFormulario>
    </div>
  );
}

function NuevoMiembro({ comite, alCerrar }: { comite: Comite; alCerrar: () => void }) {
  const [f, setF] = useState({ colaborador_id: "", representacion: "empleador", calidad: "principal", cargo_comite: "", desde: hoyISO() });
  const crear = useAccion(() => api(`/comites/${comite.id}/miembros`, { method: "POST", body: { ...f, cargo_comite: f.cargo_comite || null } }), { exito: "Miembro registrado", invalidar: INVALIDAR });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Colaborador" className="sm:col-span-2"><SelectorColaborador value={f.colaborador_id} onChange={(e) => setF({ ...f, colaborador_id: e.target.value })} /></Campo>
      <Campo etiqueta="Representa a"><Seleccion value={f.representacion} onChange={(e) => setF({ ...f, representacion: e.target.value })}><option value="empleador">Empleador (designado)</option><option value="trabajadores">Trabajadores</option></Seleccion></Campo>
      <Campo etiqueta="Calidad"><Seleccion value={f.calidad} onChange={(e) => setF({ ...f, calidad: e.target.value })}><option value="principal">Principal</option><option value="suplente">Suplente</option></Seleccion></Campo>
      <Campo etiqueta="Cargo en el comité"><Seleccion value={f.cargo_comite} onChange={(e) => setF({ ...f, cargo_comite: e.target.value })}><option value="">—</option><option value="presidente">Presidente</option><option value="secretario">Secretario</option></Seleccion></Campo>
      <Campo etiqueta="Desde"><Entrada type="date" value={f.desde} onChange={(e) => setF({ ...f, desde: e.target.value })} /></Campo>
      {f.representacion === "trabajadores" && <div className="sm:col-span-2"><Aviso>Los representantes de los trabajadores se eligen por votación: úselo solo para registrar un resultado ya escrutado o resolver un empate.</Aviso></div>}
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={!f.colaborador_id} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton></PieFormulario></div>
    </div>
  );
}

function Elecciones({ comite, gestiona }: { comite: Comite; gestiona: boolean }) {
  const lista = useQuery({ queryKey: ["elecciones", comite.id], queryFn: () => api<EleccionComite[]>(`/comites/${comite.id}/elecciones`) });
  const [f, setF] = useState({ fecha_convocatoria: hoyISO(), votacion_desde: hoyISO(), votacion_hasta: hoyISO() });
  const [candidato, setCandidato] = useState("");
  const crear = useAccion(() => api(`/comites/${comite.id}/elecciones`, { method: "POST", body: f }), { exito: "Elección convocada", invalidar: INVALIDAR });
  const inscribir = useAccion((id: string) => api(`/comites/elecciones/${id}/candidatos`, { method: "POST", body: { colaborador_id: candidato } }), { invalidar: INVALIDAR });
  const accion = useAccion(({ id, que }: { id: string; que: "abrir" | "escrutar" }) => api(`/comites/elecciones/${id}/${que}`, { method: "POST" }), { invalidar: INVALIDAR });
  const enCurso = lista.data?.find((e) => e.estado !== "escrutada");
  return (
    <div className="space-y-3">
      {lista.data?.map((e) => (
        <div key={e.id} className="rounded-md border border-slate-200 p-3">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-medium">Elección de representantes de los trabajadores</p>
            <Insignia tono={e.estado === "escrutada" ? "exito" : "info"}>{e.estado === "inscripcion" ? "Inscripción" : e.estado === "votacion" ? "Votación" : "Escrutada"}</Insignia>
            <span className="text-xs text-slate-500">Votación del {fecha(e.votacion_desde)} al {fecha(e.votacion_hasta)} · {contar(e.votantes, "persona ha votado", "personas han votado")}</span>
          </div>
          <ul className="mt-2 space-y-0.5 text-sm">
            {e.candidatos.map((c) => <li key={c.id} className="flex justify-between gap-3"><span>{c.colaborador_nombre}</span>{c.votos !== null && <span className="tabular-nums">{contar(c.votos, "voto")}</span>}</li>)}
            {e.resultado && <li className="flex justify-between gap-3 text-slate-500"><span>En blanco</span><span className="tabular-nums">{contar(e.resultado.en_blanco, "voto")}</span></li>}
          </ul>
          {e.resultado?.empate && <div className="mt-2"><Aviso>Hubo empate en el corte: resuélvalo según el reglamento de la elección y registre los miembros a mano.</Aviso></div>}
          {gestiona && e.estado === "inscripcion" && (
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <SelectorColaborador className="w-64!" aria-label="Candidato" value={candidato} onChange={(x) => setCandidato(x.target.value)} />
              <Boton tamano="sm" variante="secundario" disabled={!candidato} onClick={() => inscribir.mutate(e.id, { onSuccess: () => setCandidato("") })}>Inscribir candidato</Boton>
              <Boton tamano="sm" disabled={!e.candidatos.length} onClick={() => accion.mutate({ id: e.id, que: "abrir" })}>Abrir votación</Boton>
            </div>
          )}
          {gestiona && e.estado === "votacion" && <Boton className="mt-2!" tamano="sm" onClick={() => void confirmar({ titulo: "¿Escrutar la votación?", mensaje: "Se cierra la votación y los elegidos quedan posesionados.", accion: "Escrutar" }).then((ok) => ok && accion.mutate({ id: e.id, que: "escrutar" }))}>Escrutar</Boton>}
        </div>
      ))}
      <AlertaError error={inscribir.error ?? accion.error} />
      {gestiona && !enCurso && (
        <div className="grid grid-cols-2 items-end gap-2 lg:grid-cols-4">
          <Campo etiqueta="Convocatoria"><Entrada type="date" value={f.fecha_convocatoria} onChange={(e) => setF({ ...f, fecha_convocatoria: e.target.value })} /></Campo>
          <Campo etiqueta="Votación desde"><Entrada type="date" value={f.votacion_desde} onChange={(e) => setF({ ...f, votacion_desde: e.target.value })} /></Campo>
          <Campo etiqueta="Hasta"><Entrada type="date" value={f.votacion_hasta} onChange={(e) => setF({ ...f, votacion_hasta: e.target.value })} /></Campo>
          <Boton variante="secundario" cargando={crear.isPending} onClick={() => crear.mutate(undefined)}>Convocar elección</Boton>
          <div className="col-span-full"><AlertaError error={crear.error} /></div>
        </div>
      )}
    </div>
  );
}

function NuevaReunion({ comite, alCerrar }: { comite: Comite; alCerrar: () => void }) {
  const activos = comite.miembros.filter((m) => !m.hasta);
  const [f, setF] = useState({ fecha: hoyISO(), extraordinaria: false, acta: "" });
  const [asistentes, setAsistentes] = useState<string[]>([]);
  const [compromisos, setCompromisos] = useState<{ descripcion: string; responsable_id: string; fecha_compromiso: string }[]>([]);
  const guardar = useAccion(
    () => api(`/comites/${comite.id}/reuniones`, { method: "POST", body: { ...f, asistentes, compromisos: compromisos.map((c) => ({ ...c, responsable_id: c.responsable_id || null })) } }),
    { exito: "Reunión registrada", invalidar: INVALIDAR },
  );
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <Campo etiqueta="Fecha"><Entrada type="date" value={f.fecha} max={hoyISO()} onChange={(e) => setF({ ...f, fecha: e.target.value })} /></Campo>
        <Casilla etiqueta="Extraordinaria" checked={f.extraordinaria} onChange={(e) => setF({ ...f, extraordinaria: e.target.checked })} />
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Asistentes</legend>
        <div className="grid gap-1 sm:grid-cols-2">{activos.map((m) => <Casilla key={m.id} etiqueta={`${m.colaborador_nombre} (${m.calidad})`} checked={asistentes.includes(m.id)} onChange={(e) => setAsistentes(e.target.checked ? [...asistentes, m.id] : asistentes.filter((x) => x !== m.id))} />)}</div>
      </fieldset>
      <Campo etiqueta="Acta" ayuda={comite.tipo === "convivencia" ? "Confidencial: se guarda cifrada y solo la ve el comité." : "Se guarda cifrada."}><AreaTexto className="min-h-32!" value={f.acta} onChange={(e) => setF({ ...f, acta: e.target.value })} /></Campo>
      <div className="space-y-2">
        {compromisos.map((c, i) => (
          <div key={i} className="grid gap-2 rounded-md border border-slate-200 p-2 md:grid-cols-[minmax(0,1fr)_12rem_10rem] md:border-0 md:p-0">
            <Entrada placeholder="Compromiso" value={c.descripcion} onChange={(e) => setCompromisos(compromisos.map((x, j) => (j === i ? { ...x, descripcion: e.target.value } : x)))} aria-label="Compromiso" />
            <SelectorColaborador value={c.responsable_id} onChange={(e) => setCompromisos(compromisos.map((x, j) => (j === i ? { ...x, responsable_id: e.target.value } : x)))} aria-label="Responsable" />
            <Entrada type="date" value={c.fecha_compromiso} onChange={(e) => setCompromisos(compromisos.map((x, j) => (j === i ? { ...x, fecha_compromiso: e.target.value } : x)))} aria-label="Fecha" />
          </div>
        ))}
        <Boton tamano="sm" variante="secundario" onClick={() => setCompromisos([...compromisos, { descripcion: "", responsable_id: "", fecha_compromiso: hoyISO() }])}><AddRegular className="size-4" /> Compromiso</Boton>
      </div>
      <AlertaError error={guardar.error} />
      <PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={f.acta.length < 10} cargando={guardar.isPending} onClick={() => guardar.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton></PieFormulario>
    </div>
  );
}

function Reuniones({ comite }: { comite: Comite }) {
  const [nueva, setNueva] = useState(false);
  const lista = useQuery({ queryKey: ["reuniones-comite", comite.id], queryFn: () => api<ReunionComite[]>(`/comites/${comite.id}/reuniones`) });
  const cumplir = useAccion(async (id: string) => {
    const datos = await pedir({ titulo: "Compromiso cumplido", campos: [{ nombre: "evidencia", etiqueta: "Evidencia del cumplimiento", tipo: "area", ayuda: "Acta, informe, fotografía o soporte que lo demuestre." }] });
    return datos ? api(`/comites/compromisos/${id}/cumplir`, { method: "POST", body: { cumplido_el: hoyISO(), evidencia: datos.evidencia } }) : null;
  }, { invalidar: INVALIDAR });
  return (
    <div className="space-y-3">
      <div><Boton tamano="sm" variante="secundario" onClick={() => setNueva(true)}><AddRegular className="size-4" /> Registrar reunión</Boton></div>
      <AlertaError error={cumplir.error} />
      {lista.data?.map((r) => (
        <details key={r.id} className="rounded-md border border-slate-200 p-3">
          <summary className="cursor-pointer py-1 text-sm">
            <b>{fecha(r.fecha)}</b>{r.extraordinaria && " · extraordinaria"} · {contar(r.asistentes.length, "asistente")} ·{" "}
            <span className={r.quorum ? "text-emerald-700" : "text-red-600"}>{r.quorum ? "con quórum" : "sin quórum"}</span>
          </summary>
          <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{r.acta}</p>
          {r.compromisos.length > 0 && (
            <ul className="mt-2 space-y-1 text-sm">
              {r.compromisos.map((c) => (
                <li key={c.id} className="flex items-center justify-between gap-2 rounded bg-slate-50 px-2 py-1.5">
                  <span>{c.descripcion} <span className="text-xs text-slate-500">· {c.responsable_nombre ?? "sin responsable"} · {fecha(c.fecha_compromiso)}</span></span>
                  {c.cumplido_el ? <Insignia tono="exito">Cumplido</Insignia> : <Boton tamano="sm" variante="secundario" onClick={() => cumplir.mutate(c.id)}>Cumplir</Boton>}
                </li>
              ))}
            </ul>
          )}
        </details>
      ))}
      {lista.data?.length === 0 && <p className="text-sm text-slate-500">Sin reuniones registradas.</p>}
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo={`Reunión — ${comite.nombre}`} ancho="3xl"><NuevaReunion comite={comite} alCerrar={() => setNueva(false)} /></Dialogo>
    </div>
  );
}

function TarjetaComite({ comite }: { comite: Comite }) {
  const { puede } = useSesion();
  const gestiona = puede("comites:gestionar", "empresa");
  const veActas = comite.tipo !== "convivencia" || puede("convivencia_caso:gestionar", "empresa");
  const [nuevo, setNuevo] = useState(false);
  const retirar = useAccion((id: string) => api(`/comites/miembros/${id}/retiro`, { method: "POST", body: { hasta: hoyISO() } }), { invalidar: INVALIDAR });
  const c = comite.conformacion;
  const miembros = (
    <>
      <Tabla
        filas={comite.miembros.filter((m) => !m.hasta)}
        clave={(m) => m.id}
        vacio="Sin miembros."
        columnas={[
          { titulo: "Miembro", celda: (m) => <><span className="font-medium">{m.colaborador_nombre}</span>{m.cargo_comite && <span className="text-xs text-slate-500"> · {etiqueta(m.cargo_comite)}</span>}</> },
          { titulo: "Representa a", celda: (m) => (m.representacion === "empleador" ? "Empleador" : "Trabajadores") },
          { titulo: "Calidad", celda: (m) => (m.calidad === "principal" ? "Principal" : "Suplente") },
          { titulo: "Desde", celda: (m) => fecha(m.desde) },
          { titulo: "", celda: (m) => gestiona && <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: `¿Retirar a ${m.colaborador_nombre} del comité?`, peligro: true }).then((ok) => ok && retirar.mutate(m.id))}>Retirar</Boton> },
        ]}
      />
      {gestiona && <Boton className="mt-2!" tamano="sm" variante="secundario" onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Agregar miembro</Boton>}
      <AlertaError error={retirar.error} />
    </>
  );
  const pestanas = [
    { id: "miembros", titulo: "Miembros", contenido: miembros },
    ...(comite.tipo === "copasst" || comite.tipo === "convivencia" ? [{ id: "elecciones", titulo: "Elecciones", contenido: <Elecciones comite={comite} gestiona={gestiona} /> }] : []),
    ...(veActas ? [{ id: "reuniones", titulo: "Reuniones y actas", contenido: <Reuniones comite={comite} /> }] : []),
  ];
  return (
    <Tarjeta>
      <div className="flex flex-wrap items-start gap-3 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="font-semibold">{comite.nombre}</h2>
          <p className="text-xs text-slate-500">Periodo {fecha(comite.periodo_desde)} – {fecha(comite.periodo_hasta)}{c?.por_parte && ` · ${contar(c.por_parte, "representante")} por parte con suplente (${contar(c.trabajadores, "trabajador", "trabajadores")})`}</p>
        </div>
        <div className="flex flex-wrap gap-1.5 lg:ml-auto">
          <Insignia tono={comite.vigente ? "exito" : "neutro"}>{comite.vigente ? "Vigente" : "Fuera de periodo"}</Insignia>
          {c && <Insignia tono={c.completo ? "exito" : "aviso"}>{c.completo ? "Conformación completa" : "Conformación incompleta"}</Insignia>}
          {comite.reunion_atrasada && <Insignia tono="peligro">Reunión atrasada</Insignia>}
        </div>
      </div>
      {c && !c.completo && <div className="px-3 pt-3"><Aviso>{c.faltantes.join(" · ")}</Aviso></div>}
      <div className="p-3">
        <Pestanas pestanas={pestanas} />
        {!veActas && <p className="mt-3 flex items-center gap-1 text-xs text-slate-500"><LockClosedRegular className="size-3.5 shrink-0" /> Las reuniones y actas de este comité son confidenciales: solo las ve el comité.</p>}
      </div>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo={`Miembro — ${comite.nombre}`} ancho="2xl"><NuevoMiembro comite={comite} alCerrar={() => setNuevo(false)} /></Dialogo>
    </Tarjeta>
  );
}

export function Comites() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const [nuevo, setNuevo] = useState(false);
  const lista = useQuery({ queryKey: ["comites", empresa?.id], queryFn: () => api<Comite[]>("/comites", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  return (
    <>
      <EncabezadoPagina
        titulo="Comités"
        descripcion="COPASST o vigía de SST, Comité de Convivencia Laboral, brigada y otros: conformación, elecciones, reuniones y compromisos."
        acciones={puede("comites:gestionar", "empresa") && <Boton onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Nuevo comité</Boton>}
      />
      <div className="space-y-4">
        {lista.data?.map((c) => <TarjetaComite key={c.id} comite={c} />)}
        {lista.data?.length === 0 && <Tarjeta className="p-5 text-sm text-slate-600">No hay comités registrados.</Tarjeta>}
      </div>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo comité" ancho="xl"><NuevoComite alCerrar={() => setNuevo(false)} /></Dialogo>
    </>
  );
}

function Opcion({ texto, elegida, alElegir }: { texto: string; elegida: boolean; alElegir: () => void }) {
  return (
    <label className={cn("flex min-h-11 cursor-pointer items-center gap-3 rounded-md border px-3 py-2 text-sm", elegida ? "border-marca-700 bg-marca-50 font-medium" : "border-slate-200 hover:bg-slate-50")}>
      <input type="radio" name="voto" className="size-4 accent-marca-700" checked={elegida} onChange={alElegir} />
      {texto}
    </label>
  );
}

export function Votaciones() {
  const [hecho, setHecho] = useState(false);
  const mias = useQuery({ queryKey: ["mis-votaciones"], queryFn: () => api<MiEleccion[]>("/comites/votaciones/mias") });
  const [eleccion, setEleccion] = useState<MiEleccion | null>(null);
  const [voto, setVoto] = useState<string>("");
  const votar = useAccion(() => api(`/comites/elecciones/${eleccion?.eleccion_id}/votar`, { method: "POST", body: { candidato_id: voto === "blanco" ? null : voto } }), { invalidar: [["mis-votaciones"]] });
  return (
    <>
      <EncabezadoPagina titulo="Votaciones" descripcion="Elección de los representantes de los trabajadores a los comités. El voto es secreto." />
      {hecho && <div className="mb-4" role="status"><Aviso tono="exito">Su voto quedó registrado.</Aviso></div>}
      <div className="grid gap-3 md:grid-cols-2">
        {mias.data?.map((e) => (
          <Tarjeta key={e.eleccion_id} className="p-4">
            <p className="font-medium">{e.comite_nombre}</p>
            <p className="text-sm text-slate-500">{contar(e.candidatos.length, "candidato")} · cierra el {fecha(e.votacion_hasta)}</p>
            {e.ya_voto ? <Insignia className="mt-3!" tono="exito">Ya votó</Insignia> : <Boton className="mt-3!" onClick={() => { setHecho(false); setVoto(""); setEleccion(e); }}><VoteRegular className="size-4" /> Votar</Boton>}
          </Tarjeta>
        ))}
      </div>
      {mias.data?.length === 0 && <Tarjeta className="p-5 text-sm text-slate-600">No hay votaciones abiertas.</Tarjeta>}
      <Dialogo abierto={!!eleccion} alCambiar={() => setEleccion(null)} titulo={eleccion?.comite_nombre ?? ""} descripcion="Su voto es secreto: el sistema registra que votó, nunca por quién. Una vez enviado no se puede cambiar.">
        <div className="space-y-1.5" role="radiogroup" aria-label="Candidatos">
          {eleccion?.candidatos.map((c) => <Opcion key={c.id} texto={c.colaborador_nombre} elegida={voto === c.id} alElegir={() => setVoto(c.id)} />)}
          <Opcion texto="Voto en blanco" elegida={voto === "blanco"} alElegir={() => setVoto("blanco")} />
        </div>
        <AlertaError error={votar.error} />
        <PieFormulario>
          <Boton variante="secundario" onClick={() => setEleccion(null)}>Cancelar</Boton>
          <Boton disabled={!voto} cargando={votar.isPending} onClick={() => votar.mutate(undefined, { onSuccess: () => { setEleccion(null); setHecho(true); } })}>Votar</Boton>
        </PieFormulario>
      </Dialogo>
    </>
  );
}
