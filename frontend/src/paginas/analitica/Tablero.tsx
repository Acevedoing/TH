import { useQuery } from "@tanstack/react-query";
import { LockClosedRegular, TableRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { AlertaError, Boton, Cargando, EncabezadoPagina, Entrada, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { contar, fecha, hoyISO } from "@/lib/formato";
import type { TableroAnalitica } from "@/lib/tipos";

const num = (v: string | number | null | undefined, sufijo = "") => (v === null || v === undefined ? "—" : `${Number(v).toLocaleString("es-CO", { maximumFractionDigits: 2 })}${sufijo}`);

function iso(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const PERIODOS: Record<string, () => [string, string]> = {
  "Este año": () => [`${new Date().getFullYear()}-01-01`, hoyISO()],
  "Últimos 90 días": () => { const d = new Date(); d.setDate(d.getDate() - 89); return [iso(d), hoyISO()]; },
  "Últimos 12 meses": () => { const d = new Date(); d.setFullYear(d.getFullYear() - 1); d.setDate(d.getDate() + 1); return [iso(d), hoyISO()]; },
};

function Indicador({ titulo, valor, detalle, nota }: { titulo: string; valor: string; detalle?: string; nota?: string }) {
  return (
    <Tarjeta className="p-3 sm:p-4">
      <p className="text-xs font-medium text-slate-600">{titulo}</p>
      <p className="mt-1 text-2xl sm:text-3xl font-semibold tabular-nums text-slate-900">{valor}</p>
      {detalle && <p className="mt-1 text-xs text-slate-600">{detalle}</p>}
      {nota && <p className="mt-1 text-xs text-slate-500">{nota}</p>}
    </Tarjeta>
  );
}

/** Barras horizontales de un solo tono: es magnitud, no identidad. */
function Barras({ titulo, datos, unidad = "" }: { titulo: string; datos: Record<string, number | string>; unidad?: string }) {
  const filas = Object.entries(datos).map(([k, v]) => [k, Number(v)] as const);
  const max = Math.max(...filas.map(([, v]) => v), 0);
  return (
    <Tarjeta className="p-4">
      <h2 className="mb-3 text-sm font-semibold">{titulo}</h2>
      {filas.length === 0 ? <p className="text-sm text-slate-500">Sin datos en el periodo.</p> : (
        <ul className="space-y-2">
          {filas.map(([etiqueta, valor]) => (
            <li key={etiqueta} className="group" title={`${etiqueta}: ${num(valor)}${unidad}`}>
              <div className="mb-0.5 flex justify-between text-xs"><span className="text-slate-700">{etiqueta}</span><span className="tabular-nums text-slate-600">{num(valor)}{unidad}</span></div>
              <div className="h-2 rounded-r bg-slate-100">
                <div className="h-2 rounded-r bg-marca-600 transition-opacity group-hover:opacity-80" style={{ width: max ? `${(valor / max) * 100}%` : 0 }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

/** Línea de una sola serie con eje propio (nunca doble eje) y tooltip al pasar el cursor. */
function Linea({ titulo, ayuda, puntos }: { titulo: string; ayuda: string; puntos: { etiqueta: string; valor: number | null }[] }) {
  const [activo, setActivo] = useState<number | null>(null);
  const W = 320, H = 150, M = { t: 10, r: 20, b: 22, l: 46 };
  const valores = puntos.map((p) => p.valor).filter((v): v is number => v !== null);
  const max = Math.max(1, ...valores) * 1.15;
  const x = (i: number) => M.l + (i * (W - M.l - M.r)) / Math.max(1, puntos.length - 1);
  const y = (v: number) => H - M.b - (v / max) * (H - M.t - M.b);
  const marcas = [0, max / 2, max].map((v) => Math.round(v * 10) / 10);
  let d = "";
  puntos.forEach((p, i) => {
    if (p.valor === null) return;
    d += `${d && puntos[i - 1]?.valor !== null ? "L" : "M"}${x(i)},${y(p.valor)} `;
  });
  const sel = activo !== null ? puntos[activo] : null;
  return (
    <Tarjeta className="p-4">
      <h2 className="text-sm font-semibold">{titulo}</h2>
      <p className="mb-2 text-xs text-slate-500">{ayuda}</p>
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${titulo}: ${puntos.map((p) => `${p.etiqueta} ${num(p.valor, " %")}`).join(", ")}`} onMouseLeave={() => setActivo(null)}>
          {marcas.map((v) => (
            <g key={v}>
              <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} className="stroke-slate-200" strokeWidth={1} />
              <text x={M.l - 6} y={y(v) + 3} textAnchor="end" className="fill-slate-600 text-[11px] lg:text-[8px]">{v.toLocaleString("es-CO")} %</text>
            </g>
          ))}
          {puntos.map((p, i) => i % 2 === (puntos.length - 1) % 2 && (
            <text key={p.etiqueta} x={x(i)} y={H - 8} textAnchor="middle" className="fill-slate-600 text-[11px] lg:text-[8px]">{p.etiqueta}</text>
          ))}
          {activo !== null && <line x1={x(activo)} x2={x(activo)} y1={M.t} y2={H - M.b} className="stroke-slate-300" strokeWidth={1} />}
          <path d={d} fill="none" className="stroke-marca-600" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          {puntos.map((p, i) => p.valor !== null && (
            <circle key={i} cx={x(i)} cy={y(p.valor)} r={activo === i ? 5 : 3.5} className="fill-marca-600 stroke-white" strokeWidth={2} />
          ))}
          {/* Zonas de captura más anchas que la marca */}
          {puntos.map((_, i) => (
            <rect key={`h${i}`} x={x(i) - (W - M.l - M.r) / (2 * Math.max(1, puntos.length - 1))} y={M.t} width={(W - M.l - M.r) / Math.max(1, puntos.length - 1)} height={H - M.t - M.b} fill="transparent" onMouseEnter={() => setActivo(i)} />
          ))}
        </svg>
        {sel && activo !== null && (
          <div className="pointer-events-none absolute -translate-x-1/2 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs shadow-md" style={{ left: `${(x(activo) / W) * 100}%`, top: 0 }}>
            <span className="text-slate-500">{sel.etiqueta}</span> <span className="font-semibold tabular-nums">{num(sel.valor, " %")}</span>
          </div>
        )}
      </div>
    </Tarjeta>
  );
}

export function TableroAnaliticaPagina() {
  const { empresa } = useEmpresa();
  const { areas } = useCatalogoOrganizacion(empresa?.id);
  const [periodo, setPeriodo] = useState<[string, string]>(PERIODOS["Este año"]());
  const [area, setArea] = useState("");
  const [tabla, setTabla] = useState(false);
  const t = useQuery({
    queryKey: ["tablero", empresa?.id, periodo, area],
    queryFn: () => api<TableroAnalitica>("/analitica/tablero", { query: { empresa_id: empresa!.id, desde: periodo[0], hasta: periodo[1], area_id: area || undefined } }),
    enabled: !!empresa,
  });
  const d = t.data;
  return (
    <>
      <EncabezadoPagina titulo="Analítica de personas" descripcion="Planta, rotación, ausentismo, formación, clima y asistencia en un solo lugar." />
      <div className="mb-4 grid grid-cols-2 items-center gap-2 md:flex md:flex-wrap">
        <div className="col-span-2 flex flex-wrap gap-1" role="group" aria-label="Periodo">
          {Object.entries(PERIODOS).map(([nombre, f]) => {
            const [a, b] = f();
            const activo = periodo[0] === a && periodo[1] === b;
            return <Boton key={nombre} type="button" tamano="sm" variante={activo ? "primario" : "secundario"} aria-pressed={activo} onClick={() => setPeriodo([a, b])}>{nombre}</Boton>;
          })}
        </div>
        <Entrada type="date" className="md:w-40!" aria-label="Desde" value={periodo[0]} max={periodo[1]} onChange={(e) => setPeriodo([e.target.value, periodo[1]])} />
        <Entrada type="date" className="md:w-40!" aria-label="Hasta" value={periodo[1]} min={periodo[0]} onChange={(e) => setPeriodo([periodo[0], e.target.value])} />
        <div className="col-span-2 md:w-52"><Seleccion aria-label="Área" value={area} onChange={(e) => setArea(e.target.value)}>
          <option value="">Todas las áreas</option>
          {areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}
        </Seleccion></div>
      </div>
      {t.isLoading ? <Cargando /> : t.error ? <AlertaError error={t.error} /> : d && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
            <Indicador titulo="Planta activa" valor={num(d.planta.activos)} detalle={`${contar(d.planta.ingresos, "ingreso")} y ${contar(d.planta.retiros, "retiro")} en el periodo`} nota={d.planta.antiguedad_promedio_anios ? `Antigüedad promedio: ${num(d.planta.antiguedad_promedio_anios)} años` : undefined} />
            <Indicador titulo="Rotación (IR)" valor={num(d.rotacion.ir, " %")} detalle={`Voluntaria: ${num(d.rotacion.ir_voluntaria, " %")} · ${contar(d.rotacion.retiros, "retiro")}`} nota="Retiros ÷ planta promedio del periodo" />
            <Indicador titulo="Ausentismo (IA)" valor={num(d.ausentismo.ia, " %")} detalle={`${num(d.ausentismo.horas_ausencia)} h de ${num(d.ausentismo.horas_programadas)} h programadas`} nota={`${contar(d.ausentismo.eventos, "evento")} · ${contar(d.ausentismo.dias_incapacidad, "día")} de incapacidad`} />
            <Indicador titulo="Formación obligatoria al día" valor={num(d.formacion.cumplimiento, " %")} detalle={`${d.formacion.al_dia} de ${d.formacion.requisitos} requisitos · ${d.formacion.vencidos} vencidos o atrasados`} />
            {d.clima.aviso ? (
              <Tarjeta className="p-4"><p className="text-xs font-medium text-slate-500">Clima</p><p className="mt-2 flex items-start gap-1.5 text-sm text-slate-600"><LockClosedRegular className="mt-0.5 size-4 shrink-0" />{d.clima.aviso}</p></Tarjeta>
            ) : (
              <Indicador titulo="Clima: respuestas favorables" valor={num(d.clima.favorable, " %")} detalle={`eNPS ${num(d.clima.enps)} · ${contar(Number(d.clima.respuestas), "respuesta")}`} nota={`${d.clima.encuesta} (hasta ${fecha(d.clima.hasta)})`} />
            )}
            <Indicador titulo="Horas extra aprobadas" valor={num(d.asistencia.horas_extra_aprobadas)} detalle={`${contar(d.asistencia.jornadas_aprobadas, "jornada aprobada", "jornadas aprobadas")}`} nota={`${contar(d.asistencia.marcas_manuales, "marca corregida", "marcas corregidas")} a mano`} />
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            <Linea titulo="Rotación mensual" ayuda="Índice de rotación de cada mes (%)" puntos={d.tendencia.map((m) => ({ etiqueta: m.etiqueta, valor: m.ir === null ? null : Number(m.ir) }))} />
            <Linea titulo="Ausentismo mensual" ayuda="Horas de ausencia ÷ horas programadas de cada mes (%)" puntos={d.tendencia.map((m) => ({ etiqueta: m.etiqueta, valor: m.ia === null ? null : Number(m.ia) }))} />
          </div>
          <div>
            <Boton type="button" tamano="sm" variante="secundario" aria-expanded={tabla} onClick={() => setTabla(!tabla)}><TableRegular /> {tabla ? "Ocultar" : "Ver"} la tendencia en tabla</Boton>
            {tabla && (
              <Tarjeta className="mt-2">
                <Tabla
                  filas={d.tendencia}
                  clave={(m) => m.etiqueta}
                  columnas={[
                    { titulo: "Mes", celda: (m) => <span className="font-medium">{m.etiqueta}</span> },
                    { titulo: "Planta al cierre", className: "text-right", celda: (m) => m.planta },
                    { titulo: "Retiros", className: "text-right", celda: (m) => m.retiros },
                    { titulo: "Rotación", className: "text-right", celda: (m) => num(m.ir, " %") },
                    { titulo: "Ausentismo", className: "text-right", celda: (m) => num(m.ia, " %") },
                  ]}
                />
              </Tarjeta>
            )}
          </div>

          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {!area && <Barras titulo="Planta por área" datos={d.planta.por_area} />}
            <Barras titulo="Por tipo de contrato" datos={d.planta.por_tipo_contrato} />
            <Barras titulo="Por sexo (según documento)" datos={d.planta.por_sexo} />
            <Barras titulo="Horas de ausencia por causa" datos={d.ausentismo.por_causa} unidad=" h" />
          </div>
          <p className="text-xs text-slate-500">Indicadores agregados del periodo {fecha(d.desde)} – {fecha(d.hasta)}{d.area ? ` · área ${d.area}` : ""}. El ausentismo incluye incapacidades, licencias no remuneradas, ausencias y suspensiones (fórmula del SG-SST).</p>
        </div>
      )}
    </>
  );
}
