import { useQuery } from "@tanstack/react-query";
import { CheckmarkCircleRegular, LockClosedRegular, PersonRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { AlertaError, AreaTexto, Boton, Cargando, Dialogo, EncabezadoPagina, PieFormulario, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { cn, fecha } from "@/lib/formato";
import type { EncuestaPendiente, PreguntaEncuesta } from "@/lib/tipos";

type Valor = number | string | string[];

function Escala({ desde, hasta, valor, alCambiar, extremos }: { desde: number; hasta: number; valor?: number; alCambiar: (v: number) => void; extremos: [string, string] }) {
  return (
    <div>
      <div className="flex flex-wrap gap-1">
        {Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i).map((n) => (
          <button
            key={n}
            type="button"
            onClick={() => alCambiar(n)}
            className={cn("size-9 rounded-md border text-sm font-medium", valor === n ? "border-marca-700 bg-marca-700 text-white" : "border-slate-300 bg-white hover:bg-slate-50")}
          >
            {n}
          </button>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-slate-500"><span>{extremos[0]}</span><span>{extremos[1]}</span></div>
    </div>
  );
}

function Campo({ p, valor, alCambiar }: { p: PreguntaEncuesta; valor?: Valor; alCambiar: (v: Valor) => void }) {
  switch (p.tipo) {
    case "likert5":
      return <Escala desde={1} hasta={5} valor={valor as number} alCambiar={alCambiar} extremos={["Totalmente en desacuerdo", "Totalmente de acuerdo"]} />;
    case "enps":
      return <Escala desde={0} hasta={10} valor={valor as number} alCambiar={alCambiar} extremos={["Nada probable", "Muy probable"]} />;
    case "seleccion_unica":
      return (
        <div className="space-y-1">
          {p.opciones?.map((o) => (
            <label key={o} className="flex items-center gap-2 text-sm"><input type="radio" className="accent-marca-700" checked={valor === o} onChange={() => alCambiar(o)} />{o}</label>
          ))}
        </div>
      );
    case "seleccion_multiple": {
      const lista = (valor as string[]) ?? [];
      return (
        <div className="space-y-1">
          {p.opciones?.map((o) => (
            <label key={o} className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-marca-700" checked={lista.includes(o)} onChange={(e) => alCambiar(e.target.checked ? [...lista, o] : lista.filter((x) => x !== o))} />{o}</label>
          ))}
        </div>
      );
    }
    default:
      return <AreaTexto value={(valor as string) ?? ""} onChange={(e) => alCambiar(e.target.value)} maxLength={2000} />;
  }
}

function Responder({ encuesta, alCerrar }: { encuesta: EncuestaPendiente; alCerrar: (enviada: boolean) => void }) {
  const [respuestas, setRespuestas] = useState<Record<string, Valor>>({});
  const enviar = useAccion(() => api(`/encuestas/aplicaciones/${encuesta.aplicacion_id}/responder`, { method: "POST", body: { respuestas } }), { invalidar: [["mis-encuestas"]] });
  const faltan = encuesta.preguntas.filter((p) => p.tipo !== "abierta" && p.obligatoria !== false && (respuestas[p.id] === undefined || (Array.isArray(respuestas[p.id]) && !(respuestas[p.id] as string[]).length)));
  return (
    <div className="space-y-5">
      <p className={cn("flex items-start gap-2 rounded-md p-3 text-sm", encuesta.anonima ? "bg-marca-50 text-marca-900" : "bg-slate-50 text-slate-700")}>
        {encuesta.anonima ? <LockClosedRegular className="mt-0.5 size-4 shrink-0" /> : <PersonRegular className="mt-0.5 size-4 shrink-0" />}
        {encuesta.anonima
          ? "Encuesta anónima: su respuesta se guarda separada de su nombre y se publica mezclada con las de otras personas. Nadie puede saber qué respondió usted."
          : "Encuesta identificada: Talento Humano verá sus respuestas con su nombre."}
      </p>
      {encuesta.preguntas.map((p, i) => (
        <div key={p.id}>
          <p className="mb-2 text-sm font-medium">{i + 1}. {p.texto}{p.tipo !== "abierta" && p.obligatoria !== false && <span className="text-red-500"> *</span>}</p>
          <Campo p={p} valor={respuestas[p.id]} alCambiar={(v) => setRespuestas({ ...respuestas, [p.id]: v })} />
        </div>
      ))}
      <AlertaError error={enviar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={() => alCerrar(false)}>Cancelar</Boton>
        <Boton disabled={faltan.length > 0} cargando={enviar.isPending} onClick={() => enviar.mutate(undefined, { onSuccess: () => alCerrar(true) })}>Enviar respuestas</Boton>
      </PieFormulario>
    </div>
  );
}

export function MisEncuestas() {
  const [abierta, setAbierta] = useState<EncuestaPendiente | null>(null);
  const [gracias, setGracias] = useState(false);
  const pendientes = useQuery({ queryKey: ["mis-encuestas"], queryFn: () => api<EncuestaPendiente[]>("/encuestas/mias") });
  return (
    <>
      <EncabezadoPagina titulo="Mis encuestas" descripcion="Su opinión ayuda a mejorar el lugar de trabajo." />
      {gracias && <p className="mb-4 flex items-center gap-2 rounded-md bg-emerald-50 p-3 text-sm text-emerald-800"><CheckmarkCircleRegular className="size-4" /> ¡Gracias! Su respuesta quedó registrada.</p>}
      {pendientes.isLoading ? (
        <Cargando />
      ) : pendientes.data?.length ? (
        <div className="grid gap-3 md:grid-cols-2">
          {pendientes.data.map((e) => (
            <Tarjeta key={e.aplicacion_id} className="p-4">
              <p className="font-medium">{e.nombre}</p>
              <p className="text-sm text-slate-500">{e.preguntas.length} preguntas · cierra el {fecha(e.hasta)}</p>
              {e.anonima && <p className="mt-1 flex items-center gap-1 text-xs text-marca-800"><LockClosedRegular className="size-3" /> Anónima</p>}
              <Boton className="mt-3!" onClick={() => { setGracias(false); setAbierta(e); }}>Responder</Boton>
            </Tarjeta>
          ))}
        </div>
      ) : (
        <Tarjeta className="p-5 text-sm text-slate-600">No tiene encuestas pendientes.</Tarjeta>
      )}
      <Dialogo abierto={!!abierta} alCambiar={() => setAbierta(null)} titulo={abierta?.nombre ?? ""} descripcion={abierta?.descripcion ?? undefined} ancho="2xl">
        {abierta && <Responder encuesta={abierta} alCerrar={(enviada) => { setAbierta(null); setGracias(enviada); }} />}
      </Dialogo>
    </>
  );
}
