import { useQuery } from "@tanstack/react-query";
import { CheckmarkCircleRegular, DismissCircleRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { toast } from "sonner";
import { AlertaError, Boton, Cargando, Insignia, PieFormulario } from "@/components/ui";
import { abrirArchivo, api } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import type { CategoriaCurso, Certificado, CumplimientoItem, EvaluacionPublica, ResultadoEvaluacion } from "@/lib/tipos";

export const CATEGORIAS: Record<CategoriaCurso, string> = {
  induccion: "Inducción",
  reinduccion: "Reinducción",
  tecnica: "Técnica",
  blanda: "Habilidades blandas",
  sst: "SST",
  pesv: "Seguridad vial (PESV)",
  certificacion_critica: "Certificación crítica",
};

const SEMAFORO: Record<CumplimientoItem["estado"], { texto: string; tono: "exito" | "aviso" | "peligro" | "neutro" | "info" }> = {
  vigente: { texto: "Vigente", tono: "exito" },
  por_vencer: { texto: "Por vencer", tono: "aviso" },
  vencido: { texto: "Vencido", tono: "peligro" },
  atrasado: { texto: "Atrasado", tono: "peligro" },
  pendiente: { texto: "Pendiente", tono: "info" },
};

export function Semaforo({ estado }: { estado: CumplimientoItem["estado"] }) {
  const s = SEMAFORO[estado];
  return <Insignia tono={s.tono}>{s.texto}</Insignia>;
}

/** Fecha/hora de un datetime-local interpretado en Bogotá (UTC-5, sin horario de verano). */
export function aIsoBogota(local: string) {
  return `${local}:00-05:00`;
}

export function horaBogota(iso: string) {
  return new Date(iso).toLocaleString("es-CO", { timeZone: "America/Bogota", dateStyle: "medium", timeStyle: "short" });
}

export function abrirCertificado(c: Certificado) {
  abrirArchivo(`/formacion/certificados/${c.id}/pdf`).catch((e) => toast.error(mensajeError(e)));
}

/** Presenta el pre-test o el post-test de una sesión. */
export function Evaluacion({ sesionId, momento, alTerminar }: { sesionId: string; momento: "pre" | "post"; alTerminar: () => void }) {
  const ev = useQuery({
    queryKey: ["evaluacion", sesionId, momento],
    queryFn: () => api<EvaluacionPublica>(`/formacion/sesiones/${sesionId}/evaluacion`, { query: { momento } }),
    retry: false,
  });
  const [respuestas, setRespuestas] = useState<Record<number, number>>({});
  const [resultado, setResultado] = useState<ResultadoEvaluacion | null>(null);
  const enviar = useAccion(
    () => api<ResultadoEvaluacion>(`/formacion/sesiones/${sesionId}/evaluacion`, { method: "POST", body: { momento, respuestas: ev.data!.preguntas.map((_, i) => respuestas[i]) } }),
    { invalidar: [["mi-formacion"], ["evaluacion", sesionId]] },
  );

  if (ev.isLoading) return <Cargando />;
  if (ev.error) return <AlertaError error={ev.error} />;
  const datos = ev.data!;

  if (resultado) {
    return (
      <div className="space-y-4 text-center">
        {resultado.aprobado ? <CheckmarkCircleRegular className="mx-auto size-12 text-emerald-600" /> : <DismissCircleRegular className="mx-auto size-12 text-red-500" />}
        <p className="text-3xl font-semibold">{Number(resultado.puntaje)}/100</p>
        <p className="text-sm text-slate-600">
          {resultado.correctas} de {resultado.total} respuestas correctas.{" "}
          {momento === "pre" ? "Este resultado sirve para medir lo aprendido en la sesión." : resultado.aprobado ? "¡Aprobó!" : `El mínimo es ${datos.puntaje_minimo}.`}
        </p>
        {resultado.certificado && <p className="rounded-md bg-emerald-50 p-3 text-sm text-emerald-800">Su certificado fue emitido con el código <strong className="font-mono">{resultado.certificado}</strong>.</p>}
        <Boton onClick={alTerminar}>Cerrar</Boton>
      </div>
    );
  }
  if (datos.intentos_restantes === 0) return <p className="text-sm text-slate-600">Ya no tiene intentos disponibles para esta evaluación.</p>;

  const completas = datos.preguntas.every((_, i) => respuestas[i] !== undefined);
  return (
    <div className="space-y-5">
      <p className="text-xs text-slate-500">
        {momento === "pre" ? "Evaluación inicial (un intento)." : `Evaluación final: mínimo ${datos.puntaje_minimo} puntos · ${datos.intentos_restantes} intento(s) disponible(s).`}
      </p>
      {datos.preguntas.map((p, i) => (
        <fieldset key={i}>
          <legend className="mb-2 text-sm font-medium">{i + 1}. {p.texto}</legend>
          <div className="space-y-1">
            {p.opciones.map((o, j) => (
              <label key={j} className="flex cursor-pointer items-center gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50 has-[:checked]:border-marca-600 has-[:checked]:bg-marca-50">
                <input type="radio" name={`p${i}`} className="accent-marca-700" checked={respuestas[i] === j} onChange={() => setRespuestas({ ...respuestas, [i]: j })} />
                {o}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <AlertaError error={enviar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alTerminar}>Cancelar</Boton>
        <Boton disabled={!completas} cargando={enviar.isPending} onClick={() => enviar.mutate(undefined, { onSuccess: setResultado })}>Enviar respuestas</Boton>
      </PieFormulario>
    </div>
  );
}
