import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useEntidades } from "@/lib/consultas";
import { cop, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Incapacidad } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

const PAGADOR: Record<string, string> = { empleador: "Empleador", eps: "EPS", afp: "AFP", arl: "ARL" };
const COBRO: Record<Incapacidad["estado_cobro"], string> = { pendiente: "Pendiente", radicada: "Radicada", pagada: "Pagada", rechazada: "Rechazada", no_aplica: "No aplica" };

export function TramosIncapacidad({ i }: { i: Incapacidad }) {
  return (
    <ul className="space-y-0.5 text-xs">
      {i.tramos.map((t) => (
        <li key={t.dia_desde}>
          <Insignia tono={t.pagador === "empleador" ? "aviso" : "info"}>{PAGADOR[t.pagador]}</Insignia>{" "}
          días {t.dia_desde}–{t.dia_hasta} ({t.dias}) · {(Number(t.porcentaje) * 100).toFixed(2)} %
          {t.valor_estimado && <span className="text-slate-500"> · ≈ {cop(t.valor_estimado)}</span>}
        </li>
      ))}
    </ul>
  );
}

interface Form {
  colaborador_id: string;
  origen: "comun" | "laboral";
  tipo: string;
  fecha_inicio: string;
  fecha_fin: string;
  diagnostico_cie10: string;
  entidad_id: string;
  numero_radicado: string;
  prorroga_de_id: string;
}

function RegistrarIncapacidad({ previas, alCerrar }: { previas: Incapacidad[]; alCerrar: () => void }) {
  const entidades = useEntidades();
  const { register, handleSubmit, watch } = useForm<Form>({ defaultValues: { origen: "comun", tipo: "enfermedad_general", fecha_inicio: hoyISO(), fecha_fin: hoyISO() } });
  const origen = watch("origen");
  const colaborador = watch("colaborador_id");
  const candidatas = previas.filter((p) => p.colaborador_id === colaborador && p.origen === origen && !p.anulada);
  const registrar = useAccion(
    (d: Form) =>
      api("/tiempos/incapacidades", {
        method: "POST",
        body: { ...d, diagnostico_cie10: d.diagnostico_cie10 || null, entidad_id: d.entidad_id || null, numero_radicado: d.numero_radicado || null, prorroga_de_id: d.prorroga_de_id || null },
      }),
    { exito: "Incapacidad registrada", invalidar: [["incapacidades"]] },
  );

  return (
    <form onSubmit={handleSubmit((d) => registrar.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <Campo etiqueta="Colaborador"><SelectorColaborador required {...register("colaborador_id")} /></Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Origen">
          <Seleccion {...register("origen")}><option value="comun">Común (EPS)</option><option value="laboral">Laboral (ARL)</option></Seleccion>
        </Campo>
        <Campo etiqueta="Tipo">
          <Seleccion {...register("tipo")}>
            {origen === "comun" ? <option value="enfermedad_general">Enfermedad general</option> : (<><option value="accidente_trabajo">Accidente de trabajo</option><option value="enfermedad_laboral">Enfermedad laboral</option></>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Desde"><Entrada type="date" required {...register("fecha_inicio")} /></Campo>
        <Campo etiqueta="Hasta"><Entrada type="date" required {...register("fecha_fin")} /></Campo>
        <Campo etiqueta={origen === "comun" ? "EPS" : "ARL"}>
          <Seleccion {...register("entidad_id")}>
            <option value="">—</option>
            {entidades.filter((e) => e.tipo === (origen === "comun" ? "EPS" : "ARL")).map((e) => <option key={e.id} value={e.id}>{e.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Diagnóstico (CIE-10)" ayuda="Dato de salud: se guarda cifrado.">
          <Entrada placeholder="J06.9" {...register("diagnostico_cie10")} />
        </Campo>
        <Campo etiqueta="Número de radicado"><Entrada {...register("numero_radicado")} /></Campo>
        <Campo etiqueta="Prórroga de" ayuda="Continúa el conteo de días de la incapacidad inicial.">
          <Seleccion {...register("prorroga_de_id")}>
            <option value="">No es prórroga</option>
            {candidatas.map((p) => <option key={p.id} value={p.id}>{fecha(p.fecha_inicio)} – {fecha(p.fecha_fin)}</option>)}
          </Seleccion>
        </Campo>
      </div>
      <AlertaError error={registrar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={registrar.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

export function Incapacidades() {
  const { puede } = useSesion();
  const gestiona = puede("incapacidades:gestionar", "equipo");
  const [nueva, setNueva] = useState(false);
  const lista = useQuery({ queryKey: ["incapacidades"], queryFn: () => api<Incapacidad[]>("/tiempos/incapacidades") });
  const gestionar = useAccion(
    ({ i, estado_cobro }: { i: Incapacidad; estado_cobro: string }) => api(`/tiempos/incapacidades/${i.id}`, { method: "PATCH", body: { estado_cobro } }),
    { exito: "Estado de cobro actualizado", invalidar: [["incapacidades"]] },
  );
  const anular = useAccion((i: Incapacidad) => api(`/tiempos/incapacidades/${i.id}/anular`, { method: "POST" }), { exito: "Incapacidad anulada", invalidar: [["incapacidades"]] });

  return (
    <>
      <EncabezadoPagina
        titulo="Incapacidades"
        descripcion="Origen común: días 1–2 empleador, luego EPS; AFP del día 181 al 540. Origen laboral: ARL. Las prórrogas continúan el conteo."
        acciones={gestiona && <Boton onClick={() => setNueva(true)}><AddRegular /> Registrar incapacidad</Boton>}
      />
      <Tarjeta>
        <AlertaError error={gestionar.error ?? anular.error} />
        <Tabla
          filas={lista.data}
          cargando={lista.isLoading}
          clave={(i) => i.id}
          vacio="No hay incapacidades registradas."
          columnas={[
            { titulo: "Colaborador", celda: (i) => <span className={i.anulada ? "text-slate-400 line-through" : "font-medium"}>{i.colaborador_nombre}</span> },
            { titulo: "Periodo", celda: (i) => (<><p>{fecha(i.fecha_inicio)} – {fecha(i.fecha_fin)}</p><p className="text-xs text-slate-500">{i.dias} días{i.prorroga_de_id ? ` · prórroga (acumula ${i.dias_previos + i.dias})` : ""}</p></>) },
            { titulo: "Origen", celda: (i) => (<><Insignia tono={i.origen === "laboral" ? "peligro" : "neutro"}>{i.origen === "laboral" ? "Laboral" : "Común"}</Insignia>{i.diagnostico_cie10 && <p className="mt-1 font-mono text-xs text-slate-500">{i.diagnostico_cie10}</p>}</>) },
            { titulo: "Quién paga", celda: (i) => <TramosIncapacidad i={i} /> },
            {
              titulo: "Cobro",
              celda: (i) =>
                gestiona && !i.anulada ? (
                  <Seleccion className="h-8! w-32! text-xs!" value={i.estado_cobro} onChange={(e) => gestionar.mutate({ i, estado_cobro: e.target.value })} aria-label="Estado de cobro">
                    {Object.entries(COBRO).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                  </Seleccion>
                ) : (
                  COBRO[i.estado_cobro]
                ),
            },
            { titulo: "", className: "text-right", celda: (i) => gestiona && !i.anulada && <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Anular esta incapacidad?", peligro: true }).then((ok) => ok && anular.mutate(i))}>Anular</Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Registrar incapacidad" ancho="2xl">
        <RegistrarIncapacidad previas={lista.data ?? []} alCerrar={() => setNueva(false)} />
      </Dialogo>
    </>
  );
}
