import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { fecha, hoyISO, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { RegistroHoras } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

export const CONCEPTOS: Record<string, string> = {
  HOD: "Ordinaria diurna",
  RN: "Recargo nocturno",
  RDD: "Dominical/festivo diurno",
  RDN: "Dominical/festivo nocturno",
  HED: "Extra diurna",
  HEN: "Extra nocturna",
  HEDD: "Extra dominical diurna",
  HEDN: "Extra dominical nocturna",
};

interface Form {
  colaborador_id: string;
  fecha: string;
  hora_inicio: string;
  hora_fin: string;
  es_extra: boolean;
  motivo: string;
}

function RegistrarHoras({ alCerrar }: { alCerrar: () => void }) {
  const { register, handleSubmit } = useForm<Form>({ defaultValues: { fecha: hoyISO(), hora_inicio: "18:00", hora_fin: "20:00", es_extra: true } });
  const registrar = useAccion((d: Form) => api("/tiempos/horas", { method: "POST", body: { ...d, motivo: d.motivo || null } }), {
    exito: "Horas registradas",
    invalidar: [["horas"]],
  });
  return (
    <form onSubmit={handleSubmit((d) => registrar.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <Campo etiqueta="Colaborador"><SelectorColaborador required {...register("colaborador_id")} /></Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Fecha"><Entrada type="date" required {...register("fecha")} /></Campo>
        <Campo etiqueta="Desde"><Entrada type="time" required {...register("hora_inicio")} /></Campo>
        <Campo etiqueta="Hasta" ayuda="Si es menor, termina al día siguiente."><Entrada type="time" required {...register("hora_fin")} /></Campo>
      </div>
      <Casilla etiqueta="Son horas extra (por encima de la jornada pactada)" {...register("es_extra")} />
      <Campo etiqueta="Motivo"><Entrada {...register("motivo")} /></Campo>
      <p className="text-xs text-slate-500">El sistema clasifica cada minuto en diurno o nocturno (desde la hora vigente en la fecha) y dominical/festivo, y bloquea más de 2 horas extra diarias o 12 semanales.</p>
      <AlertaError error={registrar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={registrar.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

export function Horas() {
  const { puede } = useSesion();
  const [nuevo, setNuevo] = useState(false);
  const [desde, setDesde] = useState(hoyISO().slice(0, 8) + "01");
  const registra = puede("horas:registrar", "equipo");
  const lista = useQuery({ queryKey: ["horas", desde], queryFn: () => api<RegistroHoras[]>("/tiempos/horas", { query: { desde } }) });
  const anular = useAccion((r: RegistroHoras) => api(`/tiempos/horas/${r.id}/anular`, { method: "POST" }), { exito: "Registro anulado", invalidar: [["horas"]] });

  return (
    <>
      <EncabezadoPagina
        titulo="Horas extra y recargos"
        descripcion="Los porcentajes salen de los parámetros legales vigentes en la fecha trabajada."
        acciones={registra && <Boton onClick={() => setNuevo(true)}><AddRegular /> Registrar horas</Boton>}
      />
      <Tarjeta>
        <div className="flex items-end gap-3 border-b border-slate-100 p-3">
          <Campo etiqueta="Desde"><Entrada type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></Campo>
        </div>
        <AlertaError error={anular.error} />
        <Tabla
          filas={lista.data}
          cargando={lista.isLoading}
          clave={(r) => r.id}
          vacio="Sin registros en el periodo."
          columnas={[
            { titulo: "Colaborador", celda: (r) => <span className={r.anulado ? "text-slate-400 line-through" : "font-medium"}>{r.colaborador_nombre}</span> },
            { titulo: "Fecha", celda: (r) => fecha(r.fecha) },
            { titulo: "Horario", celda: (r) => `${r.hora_inicio.slice(0, 5)} – ${r.hora_fin.slice(0, 5)}` },
            { titulo: "Tipo", celda: (r) => <Insignia tono={r.es_extra ? "aviso" : "neutro"}>{r.es_extra ? "Extra" : "Ordinaria"}</Insignia> },
            {
              titulo: "Clasificación",
              celda: (r) => (
                <ul className="text-xs">
                  {Object.entries(r.calculo.horas).map(([c, h]) => (
                    <li key={c}>
                      <span className="font-medium">{numero(h)} h</span> {CONCEPTOS[c]} <span className="text-slate-500">({c})</span>
                      {Number(r.calculo.porcentajes[c]) > 0 && <span className="text-slate-500"> +{(Number(r.calculo.porcentajes[c]) * 100).toFixed(0)} %</span>}
                    </li>
                  ))}
                </ul>
              ),
            },
            { titulo: "", className: "text-right", celda: (r) => registra && !r.anulado && <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Anular este registro?", peligro: true }).then((ok) => ok && anular.mutate(r))}>Anular</Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Registrar horas">
        <RegistrarHoras alCerrar={() => setNuevo(false)} />
      </Dialogo>
    </>
  );
}
