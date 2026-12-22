import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowLeftRegular, DeleteRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, Casilla, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { BrechaDesempeno, Curso, Decision, EvaluacionDetalle, SesionFormacion } from "@/lib/tipos";
import { ESTADO_EVALUACION, Puntaje } from "./Desempeno";
import { pedir } from "@/components/Dialogos";
import { hoyISO } from "@/lib/formato";
import { FeedbackDelPeriodo } from "./Continuo";

const RELACIONES: Record<string, string> = { jefe: "Jefe", auto: "Auto", par: "Pares", colaborador: "Colaboradores", otros: "Pares y colaboradores" };
const INVALIDAR = [["evaluacion"], ["evaluaciones-ciclo"], ["ciclos"], ["periodos-prueba"], ["a-cargo"]];

function Objetivos({ e }: { e: EvaluacionDetalle }) {
  const editable = e.puede_gestionar && e.estado === "en_curso";
  const [lista, setLista] = useState(e.objetivos.map(({ descripcion, indicador, meta, peso }) => ({ descripcion, indicador, meta, peso: Number(peso) })));
  const [editando, setEditando] = useState(false);
  const total = lista.reduce((a, o) => a + (o.peso || 0), 0);
  const guardar = useAccion(() => api(`/desempeno/evaluaciones/${e.id}/objetivos`, { method: "PUT", body: { objetivos: lista } }), { exito: "Objetivos guardados", invalidar: INVALIDAR });
  const medir = useAccion(({ id, resultado, pct }: { id: string; resultado: string; pct: string }) => api(`/desempeno/objetivos/${id}`, { method: "PATCH", body: { resultado, cumplimiento_pct: pct } }), { invalidar: INVALIDAR });
  return (
    <Tarjeta>
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <h2 className="text-sm font-semibold">Objetivos <span className="font-normal text-slate-500">· {e.pesos.objetivos} % del puntaje</span></h2>
        {editable && !editando && <Boton tamano="sm" variante="secundario" onClick={() => setEditando(true)}>Definir objetivos</Boton>}
      </div>
      {editando ? (
        <div className="space-y-2 p-3">
          {lista.map((o, i) => (
            <div key={i} className="grid grid-cols-2 gap-2 sm:grid-cols-[1fr_10rem_7rem_4.5rem_auto]">
              <Entrada placeholder="Objetivo" value={o.descripcion} onChange={(x) => setLista(lista.map((y, j) => (j === i ? { ...y, descripcion: x.target.value } : y)))} aria-label="Objetivo" />
              <Entrada placeholder="Indicador" value={o.indicador} onChange={(x) => setLista(lista.map((y, j) => (j === i ? { ...y, indicador: x.target.value } : y)))} aria-label="Indicador" />
              <Entrada placeholder="Meta" value={o.meta} onChange={(x) => setLista(lista.map((y, j) => (j === i ? { ...y, meta: x.target.value } : y)))} aria-label="Meta" />
              <Entrada type="number" min={1} max={100} value={o.peso} onChange={(x) => setLista(lista.map((y, j) => (j === i ? { ...y, peso: Number(x.target.value) } : y)))} aria-label="Peso" />
              <button className="rounded p-1 text-slate-400 hover:text-red-600" onClick={() => setLista(lista.filter((_, j) => j !== i))} aria-label="Quitar"><DeleteRegular className="size-4" /></button>
            </div>
          ))}
          <div className="flex items-center gap-2">
            <Boton tamano="sm" variante="secundario" onClick={() => setLista([...lista, { descripcion: "", indicador: "", meta: "", peso: 0 }])}><AddRegular className="size-4" /> Objetivo</Boton>
            <span className={`text-xs ${total === 100 ? "text-emerald-700" : "text-amber-700"}`}>Pesos: {total} % (deben sumar 100)</span>
            <Boton tamano="sm" className="ml-auto!" variante="secundario" onClick={() => setEditando(false)}>Cancelar</Boton>
            <Boton tamano="sm" disabled={lista.length > 0 && total !== 100} cargando={guardar.isPending} onClick={() => guardar.mutate(undefined, { onSuccess: () => setEditando(false) })}>Guardar</Boton>
          </div>
          <AlertaError error={guardar.error} />
        </div>
      ) : (
        <Tabla
          filas={e.objetivos}
          clave={(o) => o.id}
          vacio={e.pesos.objetivos ? "Sin objetivos: el puntaje será solo de competencias." : "Este ciclo solo evalúa competencias."}
          columnas={[
            { titulo: "Objetivo", celda: (o) => <><p>{o.descripcion}</p><p className="text-xs text-slate-500">{o.indicador} · meta {o.meta}</p></> },
            { titulo: "Peso", celda: (o) => `${Number(o.peso)} %` },
            {
              titulo: "Cumplimiento",
              celda: (o) => o.cumplimiento_pct !== null
                ? <span className="text-sm">{Number(o.cumplimiento_pct)} %<span className="block text-xs text-slate-500">{o.resultado}</span></span>
                : editable && <Boton tamano="sm" variante="secundario" onClick={async () => {
                    const datos = await pedir({
                      titulo: o.descripcion,
                      mensaje: `Meta: ${o.meta}`,
                      campos: [
                        { nombre: "resultado", etiqueta: "Resultado obtenido" },
                        { nombre: "pct", etiqueta: "Cumplimiento (%)", tipo: "numero", min: 0, max: 200, ayuda: "Por encima de 100 % se cuenta como 100 % en el puntaje." },
                      ],
                    });
                    if (datos) medir.mutate({ id: o.id, resultado: datos.resultado, pct: datos.pct });
                  }}>Registrar</Boton>,
            },
          ]}
        />
      )}
      <AlertaError error={medir.error} />
    </Tarjeta>
  );
}

function Consolidar({ e, alCerrar }: { e: EvaluacionDetalle; alCerrar: () => void }) {
  const { puede } = useSesion();
  const [retro, setRetro] = useState("");
  const [decision, setDecision] = useState<Decision | "">("");
  const [forzar, setForzar] = useState(false);
  const pendientes = e.evaluadores.filter((x) => !x.completada).length;
  const consolidar = useAccion(() => api(`/desempeno/evaluaciones/${e.id}/consolidar`, { method: "POST", body: { retroalimentacion: retro || null, decision: decision || null, forzar } }), { exito: "Evaluación consolidada", invalidar: INVALIDAR });
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">Se calcula el puntaje con lo calificado y se registran las brechas frente al nivel esperado del cargo.</p>
      {pendientes > 0 && (
        <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-900">
          Faltan {pendientes} evaluadores.{" "}
          {puede("desempeno:gestionar", "empresa") ? <Casilla etiqueta="Consolidar sin ellos" checked={forzar} onChange={(x) => setForzar(x.target.checked)} /> : "Espere a que califiquen."}
        </p>
      )}
      {e.tipo === "periodo_prueba" && (
        <Campo etiqueta="¿Continúa después del periodo de prueba?">
          <Seleccion value={decision} onChange={(x) => setDecision(x.target.value as Decision)}>
            <option value="">Seleccione…</option>
            <option value="continuar">Sí, continúa</option>
            <option value="no_continuar">No continúa</option>
          </Seleccion>
        </Campo>
      )}
      <Campo etiqueta="Retroalimentación para el colaborador"><AreaTexto value={retro} onChange={(x) => setRetro(x.target.value)} /></Campo>
      {decision === "no_continuar" && <p className="text-xs text-slate-600">La terminación por periodo de prueba se registra en el contrato, antes de que el periodo termine.</p>}
      <AlertaError error={consolidar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={e.tipo === "periodo_prueba" && !decision} cargando={consolidar.isPending} onClick={() => consolidar.mutate(undefined, { onSuccess: alCerrar })}>Consolidar</Boton>
      </PieFormulario>
    </div>
  );
}

function Brecha({ b }: { b: BrechaDesempeno }) {
  const { empresa } = useEmpresa();
  const [curso, setCurso] = useState(b.curso_sugerido_id ?? "");
  const [sesion, setSesion] = useState("");
  const cursos = useQuery({ queryKey: ["cursos", empresa?.id], queryFn: () => api<Curso[]>("/formacion/cursos", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const sesiones = useQuery({
    queryKey: ["sesiones-formacion", empresa?.id],
    queryFn: () => api<SesionFormacion[]>("/formacion/sesiones", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa && !!b.curso_sugerido_id,
  });
  const programadas = sesiones.data?.filter((s) => s.curso_id === b.curso_sugerido_id && s.estado === "programada") ?? [];
  const asignar = useAccion(() => api(`/desempeno/brechas/${b.id}`, { method: "PATCH", body: { curso_sugerido_id: curso || null, plan_accion: b.plan_accion } }), { exito: "Curso asignado", invalidar: INVALIDAR });
  const convocar = useAccion(() => api(`/desempeno/brechas/${b.id}/convocar`, { method: "POST", body: { sesion_id: sesion } }), { exito: "Convocado a la sesión", invalidar: INVALIDAR });
  return (
    <li className="space-y-2 px-4 py-3">
      <p className="text-sm"><b>{b.competencia_nombre}</b> · obtenido {Number(b.nivel_obtenido).toLocaleString("es-CO")} de {b.nivel_esperado} esperado</p>
      {b.convocatoria_id ? (
        <Insignia tono="exito">Convocado a {b.curso_nombre}</Insignia>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <Seleccion className="w-64!" value={curso} onChange={(x) => setCurso(x.target.value)} aria-label="Curso sugerido"><option value="">Curso sugerido…</option>{cursos.data?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion>
          {curso !== (b.curso_sugerido_id ?? "") && <Boton tamano="sm" variante="secundario" cargando={asignar.isPending} onClick={() => asignar.mutate(undefined)}>Asignar curso</Boton>}
          {b.curso_sugerido_id && curso === b.curso_sugerido_id && (
            programadas.length ? (
              <>
                <Seleccion className="w-56!" value={sesion} onChange={(x) => setSesion(x.target.value)} aria-label="Sesión"><option value="">Sesión…</option>{programadas.map((s) => <option key={s.id} value={s.id}>{fecha(s.inicio.slice(0, 10))} · {s.lugar}</option>)}</Seleccion>
                <Boton tamano="sm" disabled={!sesion} cargando={convocar.isPending} onClick={() => convocar.mutate(undefined)}>Convocar</Boton>
              </>
            ) : <span className="text-xs text-slate-500">No hay sesiones programadas de este curso: prográmela en Formación.</span>
          )}
        </div>
      )}
      <AlertaError error={asignar.error ?? convocar.error} />
    </li>
  );
}

function haceUnAnio() {
  const d = new Date();
  d.setFullYear(d.getFullYear() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function DetalleEvaluacion() {
  const { id = "" } = useParams();
  const { puede } = useSesion();
  const gestiona = puede("desempeno:gestionar", "empresa");
  const [consolidando, setConsolidando] = useState(false);
  const evaluacion = useQuery({ queryKey: ["evaluacion", id], queryFn: () => api<EvaluacionDetalle>(`/desempeno/evaluaciones/${id}`) });
  const calibrar = useAccion(async () => {
    const datos = await pedir({
      titulo: "Calibrar puntaje",
      mensaje: "El puntaje calculado se conserva; la calibración queda con su justificación.",
      campos: [
        { nombre: "valor", etiqueta: "Puntaje final (0 a 100)", tipo: "numero", min: 0, max: 100 },
        { nombre: "comentario", etiqueta: "Justificación", tipo: "area" },
      ],
    });
    if (!datos) return null;
    return api(`/desempeno/evaluaciones/${id}/calibrar`, { method: "POST", body: { puntaje_final: datos.valor, comentario: datos.comentario } });
  }, { invalidar: INVALIDAR });
  if (evaluacion.isLoading) return <Cargando />;
  if (!evaluacion.data) return <AlertaError error={evaluacion.error} />;
  const e = evaluacion.data;
  const relaciones = [...new Set(e.competencias.flatMap((c) => Object.keys(c.por_relacion)))];
  return (
    <>
      <Link to={gestiona ? "/desempeno" : "/mis-evaluaciones"} className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> {gestiona ? "Desempeño" : "Mis evaluaciones"}</Link>
      <EncabezadoPagina
        titulo={e.evaluado_nombre}
        descripcion={`${e.ciclo_nombre} · ${e.cargo_nombre ?? ""} · jefe ${e.jefe_nombre ?? "—"} · ${e.metodologia}°`}
        acciones={
          <>
            <Insignia tono={ESTADO_EVALUACION[e.estado].tono}>{ESTADO_EVALUACION[e.estado].texto}</Insignia>
            {e.puede_gestionar && e.estado === "en_curso" && <Boton onClick={() => setConsolidando(true)}>Consolidar</Boton>}
            {gestiona && e.estado !== "en_curso" && <Boton variante="secundario" cargando={calibrar.isPending} onClick={() => calibrar.mutate(undefined)}>Calibrar</Boton>}
          </>
        }
      />
      <AlertaError error={calibrar.error} />
      <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Tarjeta className="p-4"><Dato titulo="Puntaje final"><span className="text-2xl"><Puntaje valor={e.puntaje_final ?? e.puntaje_calculado} /></span>{e.estado === "en_curso" && <span className="block text-xs text-slate-500">parcial, con lo calificado hasta hoy</span>}</Dato></Tarjeta>
        <Tarjeta className="p-4"><Dato titulo="Competencias"><Puntaje valor={e.puntaje_competencias} /></Dato></Tarjeta>
        <Tarjeta className="p-4"><Dato titulo="Objetivos"><Puntaje valor={e.puntaje_objetivos} /></Dato></Tarjeta>
        <Tarjeta className="p-4"><Dato titulo="Evaluadores">{e.evaluadores.filter((x) => x.completada).length} de {e.evaluadores.length} calificaron</Dato></Tarjeta>
      </div>
      {e.decision && <p className="mb-4 rounded-md bg-slate-50 p-3 text-sm">Periodo de prueba: <b>{e.decision === "continuar" ? "continúa" : "no continúa"}</b>.</p>}
      {e.puede_gestionar && (
        <div className="mb-4">
          <FeedbackDelPeriodo colaboradorId={e.evaluado_id} desde={haceUnAnio()} hasta={hoyISO()} />
        </div>
      )}
      {e.comentario_calibracion && <p className="mb-4 rounded-md border border-marca-100 bg-marca-50 p-3 text-sm">Calibrada de {Number(e.puntaje_calculado)} a {Number(e.puntaje_final)}: {e.comentario_calibracion}</p>}

      <div className="grid gap-4 xl:grid-cols-[1fr_20rem]">
        <div className="space-y-4">
          <Tarjeta>
            <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Competencias <span className="font-normal text-slate-500">· escala 1 a {e.escala_max}</span></h2>
            <Tabla
              filas={e.competencias}
              clave={(c) => c.competencia_id}
              vacio="Aún no hay calificaciones."
              columnas={[
                { titulo: "Competencia", celda: (c) => c.nombre },
                ...relaciones.map((r) => ({ titulo: RELACIONES[r] ?? r, celda: (c: EvaluacionDetalle["competencias"][number]) => c.por_relacion[r] ? Number(c.por_relacion[r]).toLocaleString("es-CO") : "—" })),
                { titulo: "Ponderado", celda: (c) => <b>{Number(c.nivel).toLocaleString("es-CO")}</b> },
                { titulo: "Esperado", celda: (c) => c.nivel_esperado ?? "—" },
                { titulo: "", celda: (c) => c.brecha && <Insignia tono="aviso">Brecha</Insignia> },
              ]}
            />
          </Tarjeta>
          <Objetivos key={e.objetivos.map((o) => o.id).join()} e={e} />
          {e.brechas.length > 0 && (
            <Tarjeta>
              <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Brechas y plan de formación</h2>
              <ul className="divide-y divide-slate-100">{e.brechas.map((b) => gestiona ? <Brecha key={b.id} b={b} /> : <li key={b.id} className="px-4 py-3 text-sm">{b.competencia_nombre}{b.curso_nombre && ` · curso: ${b.curso_nombre}`}</li>)}</ul>
            </Tarjeta>
          )}
        </div>
        <div className="space-y-4">
          <Tarjeta>
            <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Evaluadores</h2>
            <ul className="divide-y divide-slate-100 text-sm">
              {e.evaluadores.map((x) => (
                <li key={x.id} className="flex items-center justify-between px-4 py-2">
                  <span>{RELACIONES[x.relacion]}{x.evaluador_nombre ? ` · ${x.evaluador_nombre}` : ""}</span>
                  <Insignia tono={x.completada ? "exito" : "neutro"}>{x.completada ? "Calificó" : "Pendiente"}</Insignia>
                </li>
              ))}
            </ul>
            <p className="px-4 pb-3 text-xs text-slate-500">Los pares y colaboradores no se identifican.</p>
          </Tarjeta>
          {e.retroalimentacion && <Tarjeta className="p-4"><Dato titulo="Retroalimentación"><span className="whitespace-pre-wrap">{e.retroalimentacion}</span></Dato></Tarjeta>}
        </div>
      </div>
      <Dialogo abierto={consolidando} alCambiar={setConsolidando} titulo="Consolidar evaluación" ancho="xl"><Consolidar e={e} alCerrar={() => setConsolidando(false)} /></Dialogo>
    </>
  );
}
