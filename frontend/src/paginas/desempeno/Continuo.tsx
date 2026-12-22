import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, ArrowTrendingRegular, CheckboxCheckedRegular, CheckboxUncheckedRegular, CommentAddRegular, LockClosedRegular, SendRegular, ThumbLikeRegular } from "@fluentui/react-icons";
import { useEffect, useMemo, useState } from "react";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { etiqueta, cn, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { ReunionUnoAUno, Retroalimentacion as Feedback, SolicitudRetroalimentacion } from "@/lib/tipos";
import { Iniciales } from "@/components/Iniciales";
import { useDirectorio } from "../personas/Personas";

// ---------- 1:1 ----------

function DetalleReunion({ r }: { r: ReunionUnoAUno }) {
  const [temas, setTemas] = useState(r.temas ?? "");
  const [compartidas, setCompartidas] = useState(r.notas_compartidas ?? "");
  const [privadas, setPrivadas] = useState(r.notas_privadas ?? "");
  useEffect(() => {
    setTemas(r.temas ?? "");
    setCompartidas(r.notas_compartidas ?? "");
    setPrivadas(r.notas_privadas ?? "");
  }, [r.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const guardar = useAccion(
    () => api(`/desempeno/uno-a-uno/${r.id}`, { method: "PATCH", body: r.soy_jefe ? { temas, notas_compartidas: compartidas, notas_privadas: privadas } : { temas } }),
    { exito: "Guardado", invalidar: [["uno-a-uno"]] },
  );
  const cumplir = useAccion((id: string) => api(`/desempeno/acuerdos/${id}/cumplir`, { method: "POST" }), { invalidar: [["uno-a-uno"], ["pendientes"]] });
  const [agregando, setAgregando] = useState(false);
  const nombres: Record<string, string> = { [r.jefe_id]: r.jefe_nombre, [r.colaborador_id]: r.colaborador_nombre };
  return (
    <Tarjeta className="space-y-4 p-5">
      <div>
        <h2 className="font-semibold">1:1 de {r.jefe_nombre} con {r.colaborador_nombre}</h2>
        <p className="text-xs text-slate-500">{fecha(r.fecha)}</p>
      </div>
      <Campo etiqueta="Temas de la agenda" ayuda="Ambos pueden proponer temas antes de la reunión.">
        <AreaTexto rows={3} value={temas} onChange={(e) => setTemas(e.target.value)} />
      </Campo>
      {r.soy_jefe ? (
        <Campo etiqueta="Notas compartidas" ayuda="Las ve el colaborador.">
          <AreaTexto rows={4} value={compartidas} onChange={(e) => setCompartidas(e.target.value)} />
        </Campo>
      ) : (
        <div>
          <p className="text-sm font-medium text-slate-700">Notas de la reunión</p>
          <p className="mt-1 whitespace-pre-line rounded-md bg-slate-50 p-3 text-sm text-slate-700">{r.notas_compartidas || "Aún sin notas."}</p>
        </div>
      )}
      {r.soy_jefe && (
        <Campo etiqueta="Notas privadas" ayuda="Solo usted las ve. Se guardan cifradas.">
          <div className="relative">
            <LockClosedRegular className="absolute right-2 top-2 size-3.5 text-slate-400" />
            <AreaTexto rows={3} value={privadas} onChange={(e) => setPrivadas(e.target.value)} />
          </div>
        </Campo>
      )}
      <AlertaError error={guardar.error} />
      <div className="flex justify-end"><Boton tamano="sm" cargando={guardar.isPending} onClick={() => guardar.mutate(undefined)}>Guardar</Boton></div>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-semibold">Acuerdos</h3>
          <Boton tamano="sm" variante="secundario" onClick={() => setAgregando(true)}><AddRegular className="size-4" /> Acuerdo</Boton>
        </div>
        {r.acuerdos.length === 0 ? <p className="text-sm text-slate-500">Sin acuerdos.</p> : (
          <ul className="space-y-1.5">
            {r.acuerdos.map((a) => {
              const vencido = !a.cumplido_el && a.fecha_limite && a.fecha_limite < hoyISO();
              return (
                <li key={a.id} className="flex items-start gap-3 py-1 text-sm">
                  <button onClick={() => cumplir.mutate(a.id)} aria-label={a.cumplido_el ? "Marcar como pendiente" : "Marcar como cumplido"} className="-m-2 p-2 text-marca-700">
                    {a.cumplido_el ? <CheckboxCheckedRegular className="size-5" /> : <CheckboxUncheckedRegular className="size-5" />}
                  </button>
                  <span className="flex-1">
                    <span className={cn(a.cumplido_el && "text-slate-400 line-through")}>{a.descripcion}</span>
                    <span className="block text-xs text-slate-500">
                      {nombres[a.responsable_id]}{a.fecha_limite && ` · hasta ${fecha(a.fecha_limite)}`}
                      {vencido && <Insignia tono="peligro" className="ml-1!">Vencido</Insignia>}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <Dialogo abierto={agregando} alCambiar={setAgregando} titulo="Nuevo acuerdo">
        {agregando && <NuevoAcuerdo r={r} alCerrar={() => setAgregando(false)} />}
      </Dialogo>
    </Tarjeta>
  );
}

function NuevoAcuerdo({ r, alCerrar }: { r: ReunionUnoAUno; alCerrar: () => void }) {
  const [descripcion, setDescripcion] = useState("");
  const [responsable, setResponsable] = useState<"jefe" | "colaborador">("colaborador");
  const [limite, setLimite] = useState("");
  const crear = useAccion(
    () => api(`/desempeno/uno-a-uno/${r.id}/acuerdos`, { method: "POST", body: { descripcion, responsable, fecha_limite: limite || null } }),
    { invalidar: [["uno-a-uno"]] },
  );
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); crear.mutate(undefined, { onSuccess: alCerrar }); }}>
      <Campo etiqueta="Acuerdo"><AreaTexto required minLength={3} rows={2} value={descripcion} onChange={(e) => setDescripcion(e.target.value)} /></Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Responsable">
          <Seleccion value={responsable} onChange={(e) => setResponsable(e.target.value as "jefe" | "colaborador")}>
            <option value="colaborador">{r.colaborador_nombre}</option>
            <option value="jefe">{r.jefe_nombre}</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Fecha límite (opcional)"><Entrada type="date" value={limite} onChange={(e) => setLimite(e.target.value)} /></Campo>
      </div>
      <AlertaError error={crear.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={crear.isPending}>Agregar</Boton></PieFormulario>
    </form>
  );
}

export function UnoAUno() {
  const { me } = useSesion();
  const reuniones = useQuery({ queryKey: ["uno-a-uno"], queryFn: () => api<ReunionUnoAUno[]>("/desempeno/uno-a-uno") });
  const directorio = useDirectorio();
  const equipo = (directorio.data ?? []).filter((p) => p.jefe_id && p.jefe_id === me?.colaborador_id);
  const [sel, setSel] = useState<string | null>(null);
  const [nueva, setNueva] = useState(false);
  const [persona, setPersona] = useState("");
  const [dia, setDia] = useState(hoyISO());
  const agendar = useAccion(
    () => api<ReunionUnoAUno>("/desempeno/uno-a-uno", { method: "POST", body: { colaborador_id: persona, fecha: dia } }),
    { exito: "1:1 agendado", invalidar: [["uno-a-uno"]] },
  );
  const lista = reuniones.data ?? [];
  const actual = lista.find((r) => r.id === sel) ?? lista[0];
  return (
    <>
      <EncabezadoPagina
        titulo="Conversaciones 1:1"
        descripcion="Encuentros periódicos con su jefe o su equipo: agenda compartida, notas y acuerdos."
        acciones={equipo.length > 0 && <Boton onClick={() => setNueva(true)}><AddRegular className="size-4" /> Agendar 1:1</Boton>}
      />
      {reuniones.isLoading ? <Cargando /> : reuniones.error ? <AlertaError error={reuniones.error} /> : lista.length === 0 ? (
        <Tarjeta className="p-6 text-center text-sm text-slate-500">{equipo.length ? "Agende su primer 1:1 con una persona de su equipo." : "Cuando su jefe agende un 1:1 con usted, aparecerá aquí."}</Tarjeta>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
          <Tarjeta className="divide-y divide-slate-100 self-start">
            {lista.map((r) => {
              const otro = r.soy_jefe ? r.colaborador_nombre : r.jefe_nombre;
              const abiertos = r.acuerdos.filter((a) => !a.cumplido_el).length;
              return (
                <button key={r.id} type="button" aria-current={actual?.id === r.id} onClick={() => setSel(r.id)} className={cn("flex w-full items-center gap-2 px-3 py-2.5 text-left hover:bg-slate-50", actual?.id === r.id && "bg-marca-50")}>
                  <Iniciales nombre={otro} tamano={32} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{otro}</span>
                    <span className="text-xs text-slate-500">{fecha(r.fecha)}{abiertos ? ` · ${abiertos} ${abiertos === 1 ? "acuerdo abierto" : "acuerdos abiertos"}` : ""}</span>
                  </span>
                </button>
              );
            })}
          </Tarjeta>
          {actual && <DetalleReunion key={actual.id} r={actual} />}
        </div>
      )}
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Agendar 1:1">
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); agendar.mutate(undefined, { onSuccess: (r) => { setNueva(false); setSel(r.id); } }); }}>
          <Campo etiqueta="Con"><Seleccion required value={persona} onChange={(e) => setPersona(e.target.value)}><option value="">Seleccione…</option>{equipo.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}</Seleccion></Campo>
          <Campo etiqueta="Fecha"><Entrada type="date" required value={dia} onChange={(e) => setDia(e.target.value)} /></Campo>
          <AlertaError error={agendar.error} />
          <PieFormulario><Boton type="button" variante="secundario" onClick={() => setNueva(false)}>Cancelar</Boton><Boton type="submit" cargando={agendar.isPending}>Agendar</Boton></PieFormulario>
        </form>
      </Dialogo>
    </>
  );
}

// ---------- retroalimentación ----------

function TarjetaFeedback({ f, recibido }: { f: Feedback; recibido: boolean }) {
  return (
    <Tarjeta className="p-4">
      <div className="flex items-start gap-3">
        <span className={cn("grid size-8 shrink-0 place-items-center rounded-full", f.tipo === "reconocer" ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700")}>
          {f.tipo === "reconocer" ? <ThumbLikeRegular className="size-4" /> : <ArrowTrendingRegular className="size-4" />}
        </span>
        <div className="min-w-0 flex-1 text-sm">
          <p><span className="font-medium">{recibido ? f.de_nombre : `Para ${f.para_nombre}`}</span> <span className="text-xs text-slate-500">· {fecha(f.fecha)} · {f.tipo === "reconocer" ? "Fortaleza" : "Oportunidad de mejora"}</span></p>
          {f.pregunta && <p className="mt-1 text-xs italic text-slate-500">«{f.pregunta}»</p>}
          <p className="mt-1 whitespace-pre-line text-slate-700">{f.mensaje}</p>
          {f.compartir_con_jefe && <p className="mt-1 text-xs text-slate-400">Compartida con el jefe inmediato</p>}
        </div>
      </div>
    </Tarjeta>
  );
}

function Dar({ para: inicial, solicitud, alTerminar }: { para?: string; solicitud?: SolicitudRetroalimentacion; alTerminar?: () => void }) {
  const { me } = useSesion();
  const personas = useDirectorio();
  const [para, setPara] = useState(inicial ?? "");
  const [tipo, setTipo] = useState<"reconocer" | "mejorar">("reconocer");
  const [mensaje, setMensaje] = useState("");
  const [compartir, setCompartir] = useState(false);
  const enviar = useAccion(
    () => api("/desempeno/feedback", { method: "POST", body: { para_id: para, tipo, mensaje, compartir_con_jefe: compartir, solicitud_id: solicitud?.id ?? null } }),
    { exito: "Retroalimentación enviada", invalidar: [["feedback"], ["pendientes"]] },
  );
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); enviar.mutate(undefined, { onSuccess: () => { setMensaje(""); alTerminar?.(); } }); }}>
      {solicitud ? <p className="rounded-md bg-slate-50 p-3 text-sm"><span className="font-medium">{solicitud.solicitante_nombre}</span> pregunta: «{solicitud.pregunta}»</p> : (
        <Campo etiqueta="Para">
          <Seleccion required value={para} onChange={(e) => setPara(e.target.value)}>
            <option value="">Seleccione…</option>
            {(personas.data ?? []).filter((p) => p.id !== me?.colaborador_id).map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
          </Seleccion>
        </Campo>
      )}
      <div className="flex gap-2" role="radiogroup" aria-label="Tipo">
        {(["reconocer", "mejorar"] as const).map((t) => (
          <button key={t} type="button" role="radio" aria-checked={tipo === t} onClick={() => setTipo(t)} className={cn("flex-1 rounded-md border px-3 py-2 text-sm", tipo === t ? "border-marca-600 bg-marca-50 font-medium text-marca-800" : "border-slate-200 text-slate-600")}>
            {t === "reconocer" ? "Una fortaleza" : "Una oportunidad de mejora"}
          </button>
        ))}
      </div>
      <Campo etiqueta="Mensaje" ayuda="Sea específico: qué observó, en qué situación y qué efecto tuvo.">
        <AreaTexto required minLength={10} maxLength={3000} rows={4} value={mensaje} onChange={(e) => setMensaje(e.target.value)} />
      </Campo>
      <Casilla etiqueta="Compartirla también con su jefe inmediato (puede tenerse en cuenta en su evaluación)" checked={compartir} onChange={(e) => setCompartir(e.target.checked)} />
      <AlertaError error={enviar.error} />
      <div className="flex justify-end"><Boton type="submit" cargando={enviar.isPending}><SendRegular className="size-4" /> Enviar</Boton></div>
    </form>
  );
}

function Solicitudes() {
  const cliente = useQueryClient();
  const lista = useQuery({ queryKey: ["feedback", "solicitudes"], queryFn: () => api<SolicitudRetroalimentacion[]>("/desempeno/feedback/solicitudes", { query: { para_mi: true } }) });
  const [respondiendo, setRespondiendo] = useState<SolicitudRetroalimentacion | null>(null);
  const declinar = async (id: string) => {
    await api(`/desempeno/feedback/solicitudes/${id}/declinar`, { method: "POST" });
    await Promise.all([cliente.invalidateQueries({ queryKey: ["feedback"] }), cliente.invalidateQueries({ queryKey: ["pendientes"] })]);
  };
  if (lista.isLoading) return <Cargando />;
  return (
    <>
      {!lista.data?.length ? <Tarjeta className="p-6 text-center text-sm text-slate-500">Nadie le ha pedido retroalimentación por ahora.</Tarjeta> : (
        <div className="space-y-2">
          {lista.data.map((x) => (
            <Tarjeta key={x.id} className="flex flex-wrap items-center gap-3 p-4">
              <Iniciales nombre={x.solicitante_nombre} />
              <div className="min-w-0 flex-1 text-sm"><p className="font-medium">{x.solicitante_nombre}</p><p className="text-slate-600">«{x.pregunta}»</p><p className="text-xs text-slate-400">{fecha(x.fecha)}</p></div>
              <Boton tamano="sm" variante="fantasma" onClick={() => void declinar(x.id)}>Declinar</Boton>
              <Boton tamano="sm" onClick={() => setRespondiendo(x)}>Responder</Boton>
            </Tarjeta>
          ))}
        </div>
      )}
      <Dialogo abierto={!!respondiendo} alCambiar={(a) => !a && setRespondiendo(null)} titulo="Responder solicitud" ancho="xl">
        {respondiendo && <Dar para={respondiendo.solicitante_id} solicitud={respondiendo} alTerminar={() => setRespondiendo(null)} />}
      </Dialogo>
    </>
  );
}

function Pedir() {
  const { me } = useSesion();
  const personas = useDirectorio();
  const [elegidos, setElegidos] = useState<string[]>([]);
  const [pregunta, setPregunta] = useState("");
  const [texto, setTexto] = useState("");
  const enviadas = useQuery({ queryKey: ["feedback", "pedidas"], queryFn: () => api<SolicitudRetroalimentacion[]>("/desempeno/feedback/solicitudes", { query: { para_mi: false } }) });
  const pedirla = useAccion(
    () => api("/desempeno/feedback/solicitudes", { method: "POST", body: { evaluador_ids: elegidos, pregunta } }),
    { exito: "Solicitud enviada", invalidar: [["feedback"]] },
  );
  const candidatos = useMemo(() => (personas.data ?? []).filter((p) => p.id !== me?.colaborador_id && (!texto || p.nombre.toLowerCase().includes(texto.toLowerCase()))), [personas.data, me, texto]);
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Tarjeta className="p-5">
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); pedirla.mutate(undefined, { onSuccess: () => { setElegidos([]); setPregunta(""); } }); }}>
          <Campo etiqueta="¿Sobre qué quiere retroalimentación?"><AreaTexto required minLength={10} rows={2} value={pregunta} onChange={(e) => setPregunta(e.target.value)} placeholder="Ej.: ¿Cómo me fue en la presentación del proyecto?" /></Campo>
          <Campo etiqueta={`¿A quién? (${elegidos.length} de 10)`}>
            <Entrada placeholder="Buscar" value={texto} onChange={(e) => setTexto(e.target.value)} />
          </Campo>
          <div className="max-h-56 space-y-1 overflow-y-auto rounded-md border border-slate-200 p-2">
            {candidatos.map((p) => (
              <Casilla
                key={p.id}
                etiqueta={p.cargo ? `${p.nombre} — ${p.cargo}` : p.nombre}
                checked={elegidos.includes(p.id)} 
                disabled={!elegidos.includes(p.id) && elegidos.length >= 10}
                onChange={(e) => setElegidos(e.target.checked ? [...elegidos, p.id] : elegidos.filter((x) => x !== p.id))}
              />
            ))}
          </div>
          <AlertaError error={pedirla.error} />
          <div className="flex justify-end"><Boton type="submit" disabled={!elegidos.length} cargando={pedirla.isPending}><CommentAddRegular className="size-4" /> Pedir</Boton></div>
        </form>
      </Tarjeta>
      <Tarjeta className="p-5">
        <h2 className="mb-2 text-sm font-semibold">Solicitudes enviadas</h2>
        <ul className="divide-y divide-slate-100 text-sm">
          {enviadas.data?.map((x) => (
            <li key={x.id} className="flex items-center justify-between gap-2 py-2">
              <span className="min-w-0"><span className="block truncate">{x.evaluador_nombre}</span><span className="block truncate text-xs text-slate-500">{x.pregunta}</span></span>
              <Insignia tono={x.estado === "respondida" ? "exito" : x.estado === "declinada" ? "neutro" : "aviso"}>{etiqueta(x.estado)}</Insignia>
            </li>
          ))}
          {enviadas.data?.length === 0 && <li className="py-2 text-slate-500">Aún no ha pedido retroalimentación.</li>}
        </ul>
      </Tarjeta>
    </div>
  );
}

function Lista({ recibido }: { recibido: boolean }) {
  const lista = useQuery({ queryKey: ["feedback", recibido ? "recibido" : "enviado"], queryFn: () => api<Feedback[]>(`/desempeno/feedback/${recibido ? "recibido" : "enviado"}`) });
  if (lista.isLoading) return <Cargando />;
  if (!lista.data?.length) return <Tarjeta className="p-6 text-center text-sm text-slate-500">{recibido ? "Aún no ha recibido retroalimentación." : "Aún no ha dado retroalimentación."}</Tarjeta>;
  return <div className="space-y-2">{lista.data.map((f) => <TarjetaFeedback key={f.id} f={f} recibido={recibido} />)}</div>;
}

export function Retroalimentacion() {
  const solicitudes = useQuery({ queryKey: ["feedback", "solicitudes"], queryFn: () => api<SolicitudRetroalimentacion[]>("/desempeno/feedback/solicitudes", { query: { para_mi: true } }) });
  const n = solicitudes.data?.length ?? 0;
  return (
    <>
      <EncabezadoPagina titulo="Retroalimentación" descripcion="Dé, pida y reciba retroalimentación en cualquier momento, no solo en la evaluación anual." />
      <Pestanas
        parametro="ver"
        pestanas={[
          { id: "recibida", titulo: "Recibida", contenido: <Lista recibido /> },
          { id: "dar", titulo: "Dar", contenido: <Tarjeta className="max-w-2xl p-5"><Dar /></Tarjeta> },
          { id: "solicitudes", titulo: n ? `Me la piden (${n})` : "Me la piden", contenido: <Solicitudes /> },
          { id: "pedir", titulo: "Pedir", contenido: <Pedir /> },
          { id: "enviada", titulo: "Enviada", contenido: <Lista recibido={false} /> },
        ]}
      />
    </>
  );
}

/** Para el jefe en la evaluación: retroalimentación que se autorizó compartirle en el periodo del ciclo. */
export function FeedbackDelPeriodo({ colaboradorId, desde, hasta }: { colaboradorId: string; desde: string; hasta: string }) {
  const lista = useQuery({
    queryKey: ["feedback", "equipo", colaboradorId, desde, hasta],
    queryFn: () => api<Feedback[]>(`/desempeno/feedback/equipo/${colaboradorId}`, { query: { desde, hasta } }),
    retry: false,
  });
  if (lista.error || !lista.data?.length) return null;
  return (
    <Tarjeta className="p-5">
      <h2 className="mb-1 text-sm font-semibold">Retroalimentación del periodo</h2>
      <p className="mb-3 text-xs text-slate-500">Compartida con usted por sus compañeros entre el {fecha(desde)} y el {fecha(hasta)}.</p>
      <div className="space-y-2">{lista.data.map((f) => <TarjetaFeedback key={f.id} f={f} recibido />)}</div>
    </Tarjeta>
  );
}
