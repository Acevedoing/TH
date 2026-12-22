import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { AlertaError, Aviso, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { cop, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Festivo, Parametro, Smlmv } from "@/lib/tipos";

const UNIDADES: Record<string, string> = { anios: "años", anio: "año", dias: "días", dias_habiles: "días hábiles" };

function valorParametro(p: Parametro) {
  if (p.valor_texto) return p.valor_texto;
  const n = Number(p.valor);
  return p.unidad === "fraccion" ? `${(n * 100).toLocaleString("es-CO", { maximumFractionDigits: 2 })} %` : `${n.toLocaleString("es-CO")} ${UNIDADES[p.unidad] ?? p.unidad.replace(/_/g, " ")}`;
}

interface FormVigencia {
  codigo: string;
  valor: string;
  valor_texto: string;
  unidad: string;
  vigente_desde: string;
  norma_fuente: string;
  observacion: string;
}

function NuevaVigencia({ codigo, alCerrar }: { codigo: string; alCerrar: () => void }) {
  const { register, handleSubmit } = useForm<FormVigencia>({ defaultValues: { codigo } });
  const crear = useAccion(
    (d: FormVigencia) =>
      api("/parametros", {
        method: "POST",
        body: { ...d, valor: d.valor || null, valor_texto: d.valor_texto || null, observacion: d.observacion || null },
      }),
    { exito: "Vigencia registrada; la anterior quedó cerrada.", invalidar: [["parametros"]] },
  );
  return (
    <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <Aviso>
        Los valores legales nunca se editan: se registra una vigencia nueva desde la fecha en que rige la norma. Los hechos anteriores se siguen calculando con el valor anterior.
      </Aviso>
      <Campo etiqueta="Código">
        <Entrada required pattern="[A-Z0-9_]+" {...register("codigo")} />
      </Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Valor numérico" ayuda="Porcentajes en fracción: 0.90">
          <Entrada inputMode="decimal" {...register("valor")} />
        </Campo>
        <Campo etiqueta="o valor texto" ayuda="Ej. 19:00">
          <Entrada {...register("valor_texto")} />
        </Campo>
        <Campo etiqueta="Unidad">
          <Entrada required {...register("unidad")} />
        </Campo>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Vigente desde">
          <Entrada type="date" required {...register("vigente_desde")} />
        </Campo>
        <Campo etiqueta="Norma fuente">
          <Entrada required placeholder="Ley, decreto o resolución" {...register("norma_fuente")} />
        </Campo>
      </div>
      <Campo etiqueta="Observación (opcional)">
        <Entrada {...register("observacion")} />
      </Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Registrar vigencia</Boton>
      </PieFormulario>
    </form>
  );
}

function NuevoSmlmv({ alCerrar }: { alCerrar: () => void }) {
  const { register, handleSubmit } = useForm<Smlmv>({ defaultValues: { anio: new Date().getFullYear() } });
  const crear = useAccion((d: Smlmv) => api("/parametros/smlmv", { method: "POST", body: d }), { exito: "SMLMV registrado", invalidar: [["smlmv"]] });
  return (
    <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Año"><Entrada type="number" required {...register("anio", { valueAsNumber: true })} /></Campo>
        <Campo etiqueta="Salario mínimo"><Entrada required inputMode="numeric" {...register("valor")} /></Campo>
        <Campo etiqueta="Auxilio de transporte"><Entrada required inputMode="numeric" {...register("auxilio_transporte")} /></Campo>
      </div>
      <Campo etiqueta="Decreto"><Entrada required {...register("decreto")} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

export function Parametros() {
  const { puede } = useSesion();
  const gestiona = puede("parametros:gestionar", "empresa");
  const [fechaConsulta, setFechaConsulta] = useState(hoyISO());
  const [anio, setAnio] = useState(new Date().getFullYear());
  const [nuevaVigencia, setNuevaVigencia] = useState<string | null>(null);
  const [nuevoSmlmv, setNuevoSmlmv] = useState(false);

  const vigentes = useQuery({
    queryKey: ["parametros", fechaConsulta],
    queryFn: () => api<Parametro[]>("/parametros", { query: { fecha: fechaConsulta } }),
    enabled: !!fechaConsulta,
  });
  const historico = useQuery({ queryKey: ["parametros", "todos"], queryFn: () => api<Parametro[]>("/parametros") });
  const festivos = useQuery({ queryKey: ["festivos", anio], queryFn: () => api<Festivo[]>("/parametros/festivos", { query: { anio } }) });
  const smlmv = useQuery({ queryKey: ["smlmv"], queryFn: () => api<Smlmv[]>("/parametros/smlmv") });
  const generar = useAccion(() => api("/parametros/festivos/generar", { method: "POST", query: { anio } }), {
    exito: "Festivos generados",
    invalidar: [["festivos", anio]],
  });

  const anioActual = new Date().getFullYear();
  const faltaSmlmv = smlmv.data && !smlmv.data.some((s) => s.anio === anioActual);

  return (
    <>
      <EncabezadoPagina titulo="Parámetros legales" descripcion="Valores normativos con vigencia. Cada cálculo usa el valor vigente en la fecha del hecho." />
      {faltaSmlmv && (
        <div className="mb-4">
          <Aviso>No está registrado el SMLMV de {anioActual}: no se pueden crear contratos de ese año hasta registrarlo.</Aviso>
        </div>
      )}
      <Pestanas
        parametro="ver"
        pestanas={[
          {
            id: "vigentes",
            titulo: "Vigentes a una fecha",
            contenido: (
              <Tarjeta>
                <div className="flex flex-wrap items-end gap-3 border-b border-slate-100 p-3">
                  <Campo etiqueta="Fecha de consulta">
                    <Entrada type="date" value={fechaConsulta} onChange={(e) => setFechaConsulta(e.target.value)} />
                  </Campo>
                </div>
                <Tabla
                  filas={vigentes.data}
                  cargando={vigentes.isLoading}
                  clave={(p) => p.id}
                  vacio="Ningún parámetro tiene vigencia en esa fecha."
                  columnas={[
                    { titulo: "Código", celda: (p) => <span className="break-all font-mono text-xs md:whitespace-nowrap">{p.codigo}</span> },
                    { titulo: "Valor", celda: (p) => <span className="font-semibold">{valorParametro(p)}</span> },
                    { titulo: "Vigencia", celda: (p) => p.vigente_hasta ? `${fecha(p.vigente_desde)} a ${fecha(p.vigente_hasta)}` : `Desde ${fecha(p.vigente_desde)}` },
                    { titulo: "Norma", celda: (p) => p.norma_fuente },
                    ...(gestiona ? [{ titulo: "", className: "text-right", celda: (p: Parametro) => <Boton tamano="sm" variante="fantasma" aria-label={`Nueva vigencia de ${p.codigo}`} onClick={() => setNuevaVigencia(p.codigo)}>Nueva vigencia</Boton> }] : []),
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "historico",
            titulo: "Histórico",
            contenido: (
              <Tarjeta>
                {gestiona && (
                  <div className="flex justify-end border-b border-slate-100 p-3">
                    <Boton tamano="sm" onClick={() => setNuevaVigencia("")}><AddRegular /> Nuevo parámetro</Boton>
                  </div>
                )}
                <Tabla
                  filas={historico.data}
                  cargando={historico.isLoading}
                  clave={(p) => p.id}
                  columnas={[
                    { titulo: "Código", celda: (p) => <span className="break-all font-mono text-xs md:whitespace-nowrap">{p.codigo}</span> },
                    { titulo: "Valor", celda: valorParametro },
                    { titulo: "Desde", celda: (p) => fecha(p.vigente_desde) },
                    { titulo: "Hasta", celda: (p) => (p.vigente_hasta ? fecha(p.vigente_hasta) : <Insignia tono="exito">Abierta</Insignia>) },
                    { titulo: "Norma", celda: (p) => p.norma_fuente },
                    { titulo: "Observación", celda: (p) => <span className="text-xs text-slate-500">{p.observacion ?? ""}</span> },
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "smlmv",
            titulo: "SMLMV",
            contenido: (
              <Tarjeta>
                {gestiona && (
                  <div className="flex justify-end border-b border-slate-100 p-3">
                    <Boton tamano="sm" onClick={() => setNuevoSmlmv(true)}><AddRegular /> Registrar año</Boton>
                  </div>
                )}
                <Tabla
                  filas={smlmv.data}
                  cargando={smlmv.isLoading}
                  clave={(s) => String(s.anio)}
                  columnas={[
                    { titulo: "Año", celda: (s) => <span className="font-semibold">{s.anio}</span> },
                    { titulo: "Salario mínimo", celda: (s) => cop(s.valor) },
                    { titulo: "Auxilio de transporte", celda: (s) => cop(s.auxilio_transporte) },
                    { titulo: "Decreto", celda: (s) => s.decreto },
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "festivos",
            titulo: "Festivos",
            contenido: (
              <Tarjeta>
                <div className="flex flex-wrap items-end gap-3 border-b border-slate-100 p-3">
                  <Campo etiqueta="Año">
                    <Entrada type="number" className="w-28!" value={anio} onChange={(e) => setAnio(Number(e.target.value))} />
                  </Campo>
                  {gestiona && <Boton tamano="sm" variante="secundario" cargando={generar.isPending} onClick={() => generar.mutate(undefined)}>Generar festivos del año</Boton>}
                </div>
                <AlertaError error={generar.error} />
                <Tabla
                  filas={festivos.data}
                  cargando={festivos.isLoading}
                  clave={(f) => f.fecha}
                  vacio="Sin festivos registrados para ese año."
                  columnas={[
                    { titulo: "Festivo", celda: (f) => <span className="font-medium">{f.nombre}</span> },
                    { titulo: "Fecha", celda: (f) => fecha(f.fecha) },
                    { titulo: "Día", celda: (f) => new Date(`${f.fecha}T12:00:00`).toLocaleDateString("es-CO", { weekday: "long" }) },
                    { titulo: "Tipo", celda: (f) => <Insignia>{f.tipo === "emiliani" ? "Trasladable (Ley 51/1983)" : f.tipo === "pascua" ? "Según Pascua" : "Fijo"}</Insignia> },
                  ]}
                />
              </Tarjeta>
            ),
          },
        ]}
      />
      <Dialogo abierto={nuevaVigencia !== null} alCambiar={() => setNuevaVigencia(null)} titulo="Nueva vigencia" ancho="xl">
        {nuevaVigencia !== null && <NuevaVigencia codigo={nuevaVigencia} alCerrar={() => setNuevaVigencia(null)} />}
      </Dialogo>
      <Dialogo abierto={nuevoSmlmv} alCambiar={setNuevoSmlmv} titulo="Registrar SMLMV">
        <NuevoSmlmv alCerrar={() => setNuevoSmlmv(false)} />
      </Dialogo>
    </>
  );
}
