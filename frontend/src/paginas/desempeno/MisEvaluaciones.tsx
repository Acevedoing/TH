import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertaError, AreaTexto, Aviso, Boton, Cargando, Dialogo, EncabezadoPagina, Escala, Insignia, PieFormulario, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { fecha } from "@/lib/formato";
import type { EvaluacionResumen, MiEvaluacion } from "@/lib/tipos";
import { ESTADO_EVALUACION, Puntaje } from "./Desempeno";

const RELACION: Record<string, string> = { jefe: "Como jefe inmediato", auto: "Autoevaluación", par: "Como par (anónimo)", colaborador: "Como colaborador (anónimo)" };

function Formulario({ m, alCerrar }: { m: MiEvaluacion; alCerrar: (enviado: boolean) => void }) {
  const [notas, setNotas] = useState<Record<string, { puntaje?: number; comentario: string }>>({});
  const faltan = m.competencias.filter((c) => !notas[c.id]?.puntaje).length;
  const enviar = useAccion(
    () => api(`/desempeno/calificar/${m.fila_id}`, {
      method: "POST",
      body: { calificaciones: m.competencias.map((c) => ({ competencia_id: c.id, puntaje: notas[c.id]?.puntaje, comentario: notas[c.id]?.comentario || null })) },
    }),
    { invalidar: [["mis-evaluaciones"], ["a-cargo"]] },
  );
  return (
    <div className="space-y-5">
      {(m.relacion === "par" || m.relacion === "colaborador") && <Aviso tono="info">Su calificación es anónima: el evaluado ve el promedio, nunca su nombre.</Aviso>}
      {m.competencias.map((c) => (
        <div key={c.id}>
          <p className="text-sm font-medium">{c.nombre} <span className="text-xs font-normal text-slate-500">· nivel esperado {c.nivel_esperado}</span></p>
          {c.descripcion && <p className="mb-1 text-xs text-slate-500">{c.descripcion}</p>}
          <div className="mt-1">
            <Escala etiqueta={c.nombre} hasta={m.escala_max} valor={notas[c.id]?.puntaje} alCambiar={(n) => setNotas({ ...notas, [c.id]: { comentario: notas[c.id]?.comentario ?? "", puntaje: n } })} />
          </div>
          <AreaTexto className="mt-2! min-h-12!" aria-label={`Comentario sobre ${c.nombre}`} placeholder="Comentario (opcional)" value={notas[c.id]?.comentario ?? ""} onChange={(e) => setNotas({ ...notas, [c.id]: { ...notas[c.id], comentario: e.target.value } })} />
        </div>
      ))}
      <AlertaError error={enviar.error} />
      <PieFormulario>
        {faltan > 0 && <span className="mr-auto self-center text-xs text-slate-500">{faltan === 1 ? "Falta 1 competencia" : `Faltan ${faltan} competencias`}</span>}
        <Boton variante="secundario" onClick={() => alCerrar(false)}>Cancelar</Boton>
        <Boton disabled={faltan > 0} cargando={enviar.isPending} onClick={() => enviar.mutate(undefined, { onSuccess: () => alCerrar(true) })}>Enviar calificación</Boton>
      </PieFormulario>
    </div>
  );
}

export function MisEvaluaciones() {
  const navegar = useNavigate();
  const [abierta, setAbierta] = useState<MiEvaluacion | null>(null);
  const [gracias, setGracias] = useState(false);
  const mias = useQuery({ queryKey: ["mis-evaluaciones"], queryFn: () => api<MiEvaluacion[]>("/desempeno/mis-evaluaciones") });
  const aCargo = useQuery({ queryKey: ["a-cargo"], queryFn: () => api<EvaluacionResumen[]>("/desempeno/a-cargo") });
  const resultados = useQuery({ queryKey: ["mis-resultados"], queryFn: () => api<EvaluacionResumen[]>("/desempeno/mis-resultados") });
  const pendientes = mias.data?.filter((m) => !m.completada) ?? [];
  return (
    <>
      <EncabezadoPagina titulo="Mis evaluaciones" descripcion="Evaluaciones de desempeño que debe diligenciar y sus resultados." />
      {gracias && <div className="mb-4"><Aviso tono="exito">Calificación enviada.</Aviso></div>}
      <h2 className="mb-2 text-sm font-semibold">Por diligenciar</h2>
      {mias.isLoading ? <Cargando /> : pendientes.length ? (
        <div className="mb-6 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {pendientes.map((m) => (
            <Tarjeta key={m.fila_id} className="p-4">
              <p className="font-medium">{m.relacion === "auto" ? "Mi autoevaluación" : m.evaluado_nombre}</p>
              <p className="text-sm text-slate-500">{RELACION[m.relacion]} · {m.competencias.length} competencias</p>
              <p className="text-xs text-slate-500">{m.ciclo_nombre} · hasta {fecha(m.hasta)}</p>
              <Boton className="mt-3!" onClick={() => { setGracias(false); setAbierta(m); }}>Calificar</Boton>
            </Tarjeta>
          ))}
        </div>
      ) : <Tarjeta className="mb-6 p-5 text-sm text-slate-600">No tiene evaluaciones pendientes.</Tarjeta>}

      {(aCargo.data?.length ?? 0) > 0 && (
        <>
          <h2 className="mb-2 text-sm font-semibold">De mi equipo <span className="font-normal text-slate-500">· defina objetivos y consolide</span></h2>
          <Tarjeta className="mb-6">
            <Tabla
              filas={aCargo.data}
              clave={(e) => e.id}
              alSeleccionar={(e) => navegar(`/desempeno/evaluaciones/${e.id}`)}
              columnas={[
                { titulo: "Colaborador", celda: (e) => <span className="font-medium">{e.evaluado_nombre}</span> },
                { titulo: "Ciclo", celda: (e) => e.ciclo_nombre },
                { titulo: "Evaluadores", celda: (e) => `${e.evaluadores_completos}/${e.evaluadores_total}` },
                { titulo: "Estado", celda: (e) => <Insignia tono={ESTADO_EVALUACION[e.estado].tono}>{ESTADO_EVALUACION[e.estado].texto}</Insignia> },
              ]}
            />
          </Tarjeta>
        </>
      )}

      <h2 className="mb-2 text-sm font-semibold">Mis resultados</h2>
      <Tarjeta>
        <Tabla
          filas={resultados.data}
          cargando={resultados.isLoading}
          clave={(e) => e.id}
          vacio="Aún no tiene evaluaciones consolidadas."
          alSeleccionar={(e) => navegar(`/desempeno/evaluaciones/${e.id}`)}
          columnas={[
            { titulo: "Ciclo", celda: (e) => e.ciclo_nombre },
            { titulo: "Puntaje", celda: (e) => <Puntaje valor={e.puntaje_final} /> },
            { titulo: "Estado", celda: (e) => <Insignia tono={ESTADO_EVALUACION[e.estado].tono}>{ESTADO_EVALUACION[e.estado].texto}</Insignia> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={!!abierta} alCambiar={() => setAbierta(null)} titulo={abierta ? (abierta.relacion === "auto" ? "Mi autoevaluación" : `Evaluar a ${abierta.evaluado_nombre}`) : ""} descripcion={abierta ? `${abierta.ciclo_nombre} · escala 1 a ${abierta.escala_max}` : undefined} ancho="2xl">
        {abierta && <Formulario m={abierta} alCerrar={(ok) => { setAbierta(null); setGracias(ok); }} />}
      </Dialogo>
    </>
  );
}
