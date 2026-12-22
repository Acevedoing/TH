import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRegular, EyeOffRegular, LockClosedRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertaError, Aviso, Boton, Cargando, EncabezadoPagina, Insignia, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { fecha, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AgregadoPregunta, RespuestaIdentificada, ResultadosEncuesta } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

function Barra({ etiqueta, valor, total, color = "bg-marca-600" }: { etiqueta: string; valor: number; total: number; color?: string }) {
  const pct = total ? Math.round((valor * 100) / total) : 0;
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-40 shrink-0 truncate text-slate-600" title={etiqueta}>{etiqueta}</span>
      <div className="h-3 flex-1 overflow-hidden rounded bg-slate-100"><div className={`h-full ${color}`} style={{ width: `${pct}%` }} /></div>
      <span className="w-16 text-right tabular-nums text-slate-600">{valor} · {pct} %</span>
    </div>
  );
}

function Pregunta({ p }: { p: AgregadoPregunta }) {
  const total = p.n;
  return (
    <Tarjeta className="p-4">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          {p.dimension && <p className="text-xs uppercase tracking-wide text-slate-400">{p.dimension}</p>}
          <p className="text-sm font-medium">{p.texto}</p>
        </div>
        <div className="shrink-0 whitespace-nowrap text-right">
          {p.tipo === "likert5" && p.favorable !== null && <p className="text-xl font-semibold text-marca-800">{numero(p.favorable)} %<span className="block text-xs font-normal text-slate-500">favorable · prom. {numero(p.promedio ?? 0)}</span></p>}
          {p.tipo === "enps" && p.enps !== null && <p className={`text-2xl font-semibold ${Number(p.enps) >= 0 ? "text-emerald-700" : "text-red-600"}`}>{Number(p.enps) > 0 ? "+" : ""}{numero(p.enps)}<span className="block text-xs font-normal text-slate-500">eNPS</span></p>}
        </div>
      </div>
      {p.tipo === "likert5" && p.distribucion && [5, 4, 3, 2, 1].map((v) => (
        <Barra key={v} etiqueta={["", "Totalmente en desacuerdo", "En desacuerdo", "Neutral", "De acuerdo", "Totalmente de acuerdo"][v]} valor={p.distribucion![String(v)] ?? 0} total={total} color={v >= 4 ? "bg-emerald-500" : v === 3 ? "bg-slate-400" : "bg-red-400"} />
      ))}
      {p.tipo === "enps" && p.distribucion && (
        <div className="space-y-1">
          <Barra etiqueta="Promotores (9-10)" valor={Object.entries(p.distribucion).filter(([k]) => Number(k) >= 9).reduce((a, [, v]) => a + v, 0)} total={total} color="bg-emerald-500" />
          <Barra etiqueta="Pasivos (7-8)" valor={Object.entries(p.distribucion).filter(([k]) => Number(k) >= 7 && Number(k) <= 8).reduce((a, [, v]) => a + v, 0)} total={total} color="bg-slate-400" />
          <Barra etiqueta="Detractores (0-6)" valor={Object.entries(p.distribucion).filter(([k]) => Number(k) <= 6).reduce((a, [, v]) => a + v, 0)} total={total} color="bg-red-400" />
        </div>
      )}
      {p.tipo.startsWith("seleccion") && !Object.keys(p.distribucion ?? {}).length && <p className="text-xs text-slate-500">Sin respuestas.</p>}
      {p.tipo.startsWith("seleccion") && p.distribucion && Object.entries(p.distribucion).sort((a, b) => b[1] - a[1]).map(([k, v]) => <Barra key={k} etiqueta={k} valor={v} total={total} />)}
      {p.tipo === "abierta" && (p.textos ? (
        p.textos.length ? <ul className="max-h-60 space-y-1 overflow-y-auto text-sm">{p.textos.map((t, i) => <li key={i} className="rounded bg-slate-50 px-3 py-1.5">“{t}”</li>)}</ul> : <p className="text-xs text-slate-500">Sin comentarios.</p>
      ) : (
        <p className="flex items-center gap-1.5 text-xs text-slate-500"><EyeOffRegular className="size-3" /> Los comentarios solo se muestran en el total, nunca por segmento.</p>
      ))}
    </Tarjeta>
  );
}

export function ResultadosEncuesta() {
  const { id = "" } = useParams();
  const { puede } = useSesion();
  const [segmento, setSegmento] = useState("");
  const res = useQuery({
    queryKey: ["resultados-encuesta", id, segmento],
    queryFn: () => api<ResultadosEncuesta>(`/encuestas/aplicaciones/${id}/resultados`, { query: { segmentar_por: segmento } }),
  });
  const identificadas = useQuery({
    queryKey: ["respuestas-identificadas", id],
    queryFn: () => api<RespuestaIdentificada[]>(`/encuestas/aplicaciones/${id}/respuestas`),
    enabled: res.data?.aplicacion.anonima === false,
  });
  const cerrar = useAccion(() => api(`/encuestas/aplicaciones/${id}/cerrar`, { method: "POST" }), { exito: "Encuesta cerrada", invalidar: [["resultados-encuesta"], ["aplicaciones"]] });

  if (res.isLoading) return <Cargando />;
  if (!res.data) return <AlertaError error={res.error} />;
  const r = res.data;
  const a = r.aplicacion;
  const textos = Object.fromEntries(r.grupos.flatMap((g) => g.preguntas ?? []).map((p) => [p.pregunta_id, p.texto]));

  return (
    <>
      <Link to="/encuestas" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Encuestas</Link>
      <EncabezadoPagina
        titulo={a.encuesta_nombre ?? "Resultados"}
        descripcion={`${fecha(a.desde)} – ${fecha(a.hasta)} · ${a.respondieron} de ${a.invitados} respondieron (${numero(r.tasa_respuesta ?? 0)}\u00a0%)`}
        acciones={a.estado === "abierta" && puede("encuestas:gestionar", "empresa") && <Boton variante="secundario" cargando={cerrar.isPending} onClick={() => void confirmar({ titulo: "Al cerrar se publican las respuestas en espera y nadie más podrá responder. ¿Cerrar?" }).then((ok) => ok && cerrar.mutate(undefined))}>Cerrar encuesta</Boton>}
      />
      <AlertaError error={cerrar.error} />
      {a.anonima && (
        <div className="mb-4 flex flex-wrap items-center gap-3 rounded-md border border-marca-100 bg-marca-50 p-3 text-sm text-marca-900">
          <span className="min-w-0 flex-1 basis-60"><LockClosedRegular className="mr-1.5 inline size-4 align-text-bottom" />Anónima · {r.publicadas} respuestas publicadas{r.en_espera > 0 && `, ${r.en_espera} en espera de completar un lote de 5`} · grupos con menos de {a.umbral_minimo_reporte} respuestas no se muestran.</span>
          <Seleccion className="ml-auto! w-48! bg-white!" value={segmento} onChange={(e) => setSegmento(e.target.value)} aria-label="Segmentar por">
            <option value="">Total</option>
            <option value="area">Por área</option>
            <option value="sede">Por sede</option>
            <option value="antiguedad">Por antigüedad</option>
          </Seleccion>
        </div>
      )}
      {r.aviso && <div className="mb-4"><Aviso>{r.aviso}</Aviso></div>}
      {r.grupos.map((g) => (
        <section key={g.segmento} className="mb-6">
          {r.segmentado_por && <h2 className="mb-2 text-sm font-semibold">{g.segmento} <span className="font-normal text-slate-500">· {g.suprimido ? "menos de " + a.umbral_minimo_reporte : g.n} respuestas</span></h2>}
          {g.suprimido ? (
            <p className="flex items-center gap-1.5 rounded-md bg-slate-100 p-3 text-sm text-slate-600"><EyeOffRegular className="size-4" /> Resultados ocultos para proteger el anonimato de este grupo.</p>
          ) : (
            <div className="grid gap-3 lg:grid-cols-2">{g.preguntas.map((p) => <Pregunta key={p.pregunta_id} p={p} />)}</div>
          )}
        </section>
      ))}
      {!a.anonima && (
        <Tarjeta>
          <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Respuestas individuales <Insignia className="ml-1!">Identificada</Insignia></h2>
          <Tabla
            filas={identificadas.data}
            cargando={identificadas.isLoading}
            clave={(x) => x.colaborador_id}
            vacio="Sin respuestas."
            columnas={[
              { titulo: "Colaborador", celda: (x) => <span className="font-medium">{x.colaborador_nombre}</span> },
              { titulo: "Fecha", celda: (x) => fecha(x.fecha) },
              { titulo: "Respuestas", celda: (x) => <dl className="space-y-1.5 text-sm">{Object.entries(x.respuestas).map(([k, v]) => <div key={k}><dt className="text-xs text-slate-500">{textos[k] ?? k}</dt><dd>{Array.isArray(v) ? v.join(", ") : String(v)}</dd></div>)}</dl> },
            ]}
          />
        </Tarjeta>
      )}
    </>
  );
}
