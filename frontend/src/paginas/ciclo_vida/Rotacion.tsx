import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { AlertaError, Cargando, EncabezadoPagina, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { contar, etiqueta, numero } from "@/lib/formato";
import type { Rotacion as RotacionDatos } from "@/lib/tipos";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const pct = (v: string | null) => (v === null ? "—" : `${Number(v).toLocaleString("es-CO", { maximumFractionDigits: 2 })} %`);

function Indicador({ titulo, valor, detalle }: { titulo: string; valor: string; detalle?: string }) {
  return (
    <Tarjeta className="p-3 sm:p-4">
      <p className="text-xs font-medium text-slate-600">{titulo}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{valor}</p>
      {detalle && <p className="text-xs text-slate-500">{detalle}</p>}
    </Tarjeta>
  );
}

function Conteo({ titulo, datos, etiquetar = (k: string) => k, vacio }: { titulo: string; datos: Record<string, number>; etiquetar?: (k: string) => string; vacio: string }) {
  const filas = Object.entries(datos).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...filas.map(([, v]) => v));
  return (
    <Tarjeta className="p-4">
      <h2 className="mb-3 text-sm font-semibold">{titulo}</h2>
      {filas.length ? (
        <ul className="space-y-2">
          {filas.map(([k, v]) => (
            <li key={k}>
              <div className="mb-0.5 flex justify-between gap-2 text-xs"><span className="text-slate-700">{etiquetar(k)}</span><span className="tabular-nums text-slate-600">{v}</span></div>
              <div className="h-2 rounded-r bg-slate-100"><div className="h-2 rounded-r bg-marca-600" style={{ width: `${(v * 100) / max}%` }} /></div>
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-slate-500">{vacio}</p>}
    </Tarjeta>
  );
}

function Mensual({ datos }: { datos: RotacionDatos }) {
  const max = Math.max(1, ...datos.meses.map((m) => Number(m.ir ?? 0)));
  return (
    <Tarjeta className="p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Índice de rotación mensual (%)</h2>
        <p className="flex flex-wrap gap-x-3 text-xs text-slate-600">
          <span className="flex items-center gap-1"><span className="size-2.5 rounded-sm bg-marca-600" /> Voluntaria</span>
          <span className="flex items-center gap-1"><span className="size-2.5 rounded-sm bg-slate-400" /> Involuntaria y otras</span>
        </p>
      </div>
      <div className="flex h-44 items-end gap-1 sm:gap-1.5" role="img" aria-label={`Rotación mensual: ${datos.meses.map((m) => `${MESES[Number(m.etiqueta.slice(5)) - 1]} ${pct(m.ir)}`).join(", ")}`}>
        {datos.meses.map((m) => {
          const total = Number(m.ir ?? 0);
          const vol = Number(m.ir_voluntaria ?? 0);
          return (
            <div key={m.etiqueta} className="flex h-full min-w-0 flex-1 flex-col items-center gap-1" title={`${m.etiqueta}: ${pct(m.ir)} · ${contar(m.retiros, "retiro")} · planta ${m.planta_inicio}→${m.planta_fin}`}>
              {/* La barra más alta ocupa el 85 %: el resto es para su cifra, y así las alturas quedan proporcionales. */}
              <div className="flex min-h-0 w-full flex-1 flex-col items-center justify-end">
                <span className="text-[11px] tabular-nums text-slate-600">{m.retiros ? numero(total.toFixed(1)) : ""}</span>
                <div className="flex w-full max-w-10 shrink-0 flex-col justify-end overflow-hidden rounded-t" style={{ height: `${(total * 85) / max}%` }}>
                  <div className="bg-slate-400" style={{ height: `${total ? ((total - vol) * 100) / total : 0}%` }} />
                  <div className="bg-marca-600" style={{ height: `${total ? (vol * 100) / total : 0}%` }} />
                </div>
              </div>
              <span className="text-[11px] text-slate-500">{MESES[Number(m.etiqueta.slice(5)) - 1]}</span>
            </div>
          );
        })}
      </div>
      <p className="mt-3 text-xs text-slate-500">IR = retiros del mes ÷ planta promedio ((inicio + fin) ÷ 2) × 100. Un retiro seguido de un nuevo contrato al día siguiente no se cuenta.</p>
    </Tarjeta>
  );
}

export function Rotacion() {
  const { empresa } = useEmpresa();
  const actual = new Date().getFullYear();
  const [anio, setAnio] = useState(actual);
  const datos = useQuery({
    queryKey: ["rotacion", empresa?.id, anio],
    queryFn: () => api<RotacionDatos>("/analitica/rotacion", { query: { empresa_id: empresa?.id, anio } }),
    enabled: !!empresa,
  });
  const r = datos.data;
  return (
    <>
      <EncabezadoPagina
        titulo="Rotación y retención"
        descripcion="Retiros voluntarios e involuntarios, causas y motivos declarados en la entrevista de retiro."
        acciones={
          <Seleccion className="w-28!" value={anio} onChange={(e) => setAnio(Number(e.target.value))} aria-label="Año">
            {[actual, actual - 1, actual - 2, actual - 3].map((a) => <option key={a} value={a}>{a}</option>)}
          </Seleccion>
        }
      />
      <AlertaError error={datos.error} />
      {datos.isLoading || !r ? (
        <Cargando />
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Indicador titulo="Rotación del año" valor={pct(r.anual.ir)} detalle={`${contar(r.anual.retiros, "retiro")} · planta ${r.anual.planta_inicio} → ${r.anual.planta_fin}`} />
            <Indicador titulo="Rotación voluntaria" valor={pct(r.anual.ir_voluntaria)} detalle={`${contar(r.anual.voluntarios, "renuncia o mutuo acuerdo", "renuncias o mutuos acuerdos")}`} />
            <Indicador titulo="Retiro temprano" valor={pct(r.retiro_temprano_pct)} detalle="Se retiraron antes de cumplir un año" />
            <Indicador titulo="Entrevistas de retiro" valor={`${r.entrevistas_respondidas} / ${r.entrevistas_enviadas}`} detalle="Respondidas / enviadas" />
          </div>
          <Mensual datos={r} />
          <div className="grid gap-4 lg:grid-cols-3">
            <Conteo titulo="Motivo principal (entrevista de retiro)" datos={r.motivos_entrevista} vacio="Aún no hay entrevistas respondidas." />
            <Conteo titulo="Causal de terminación" datos={r.por_causal} etiquetar={etiqueta} vacio="Sin retiros en el año." />
            <Conteo titulo="Antigüedad al retirarse" datos={r.por_antiguedad} vacio="Sin retiros en el año." />
          </div>
          <Tarjeta>
            <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Por área</h2>
            <Tabla
              filas={r.por_area}
              clave={(a) => a.etiqueta}
              vacio="Sin datos."
              columnas={[
                { titulo: "Área", celda: (a) => a.etiqueta },
                { titulo: "Planta inicio → fin", celda: (a) => <span className="tabular-nums">{a.planta_inicio} → {a.planta_fin}</span> },
                { titulo: "Retiros", celda: (a) => <span className="tabular-nums">{a.retiros}{a.voluntarios > 0 && ` (${contar(a.voluntarios, "voluntario")})`}</span> },
                { titulo: "Rotación", celda: (a) => <span className="tabular-nums">{pct(a.ir)}</span> },
                { titulo: "Voluntaria", celda: (a) => <span className="tabular-nums">{pct(a.ir_voluntaria)}</span> },
              ]}
            />
          </Tarjeta>
        </div>
      )}
    </>
  );
}
