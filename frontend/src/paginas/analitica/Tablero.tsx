import { useQuery } from "@tanstack/react-query";
import { LockClosedRegular, TableRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { BarraSegmentada, GraficoLinea, segmentos } from "@/components/graficos";
import { AlertaError, Ayuda, Boton, Cargando, EncabezadoPagina, Entrada, Seleccion, Tabla, Tarjeta, Vacio } from "@/components/ui";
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

/** Partes de la planta en una sola barra. */
function Partes({ titulo, datos, orden }: { titulo: string; datos: Record<string, number>; orden?: readonly string[] }) {
  return (
    <Tarjeta className="p-4 sm:p-5">
      <h2 className="mb-4 text-sm font-semibold">{titulo}</h2>
      <BarraSegmentada datos={segmentos(datos, orden)} />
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
      {filas.length === 0 ? <Vacio ilustracion="grafico" compacto>Sin datos</Vacio> : (
        <ul className="space-y-2">
          {filas.map(([etiqueta, valor]) => (
            <li key={etiqueta} className="group" title={`${etiqueta}: ${num(valor)}${unidad}`}>
              <div className="mb-0.5 flex justify-between text-xs"><span className="text-slate-700">{etiqueta}</span><span className="tabular-nums text-slate-600">{num(valor)}{unidad}</span></div>
              <div className="h-2 overflow-hidden rounded-full bg-gray-100">
                <div className="h-2 rounded-full bg-marca-600 transition-opacity group-hover:opacity-80" style={{ width: max ? `${(valor / max) * 100}%` : 0 }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

function Linea({ titulo, ayuda, puntos }: { titulo: string; ayuda: string; puntos: { etiqueta: string; valor: number | null }[] }) {
  return (
    <Tarjeta className="p-4 sm:p-5">
      <div className="mb-3 flex items-center gap-1"><h2 className="text-sm font-semibold">{titulo}</h2><Ayuda>{ayuda}</Ayuda></div>
      <GraficoLinea nombre={titulo} puntos={puntos} sufijo=" %" />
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
      <EncabezadoPagina titulo="Analítica de personas" />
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
            <Indicador titulo="Rotación (IR)" valor={num(d.rotacion.ir, " %")} detalle={`Voluntaria: ${num(d.rotacion.ir_voluntaria, " %")} · ${contar(d.rotacion.retiros, "retiro")}`} />
            <Indicador titulo="Ausentismo (IA)" valor={num(d.ausentismo.ia, " %")} detalle={`${num(d.ausentismo.horas_ausencia)} h de ${num(d.ausentismo.horas_programadas)} h programadas`} nota={`${contar(d.ausentismo.eventos, "evento")} · ${contar(d.ausentismo.dias_incapacidad, "día")} de incapacidad`} />
            <Indicador titulo="Formación al día" valor={num(d.formacion.cumplimiento, " %")} detalle={`${d.formacion.al_dia} de ${d.formacion.requisitos} requisitos · ${d.formacion.vencidos} vencidos o atrasados`} />
            {d.clima.aviso ? (
              <Tarjeta className="p-4"><p className="text-xs font-medium text-slate-500">Clima</p><p className="mt-2 flex items-start gap-1.5 text-sm text-slate-600"><LockClosedRegular className="mt-0.5 size-4 shrink-0" />{d.clima.aviso}</p></Tarjeta>
            ) : (
              <Indicador titulo="Clima favorable" valor={num(d.clima.favorable, " %")} detalle={`eNPS ${num(d.clima.enps)} · ${contar(Number(d.clima.respuestas), "respuesta")}`} nota={`${d.clima.encuesta} (hasta ${fecha(d.clima.hasta)})`} />
            )}
            <Indicador titulo="Horas extra aprobadas" valor={num(d.asistencia.horas_extra_aprobadas)} detalle={`${contar(d.asistencia.jornadas_aprobadas, "jornada aprobada", "jornadas aprobadas")}`} nota={`${contar(d.asistencia.marcas_manuales, "marca corregida", "marcas corregidas")} a mano`} />
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            <Linea titulo="Rotación mensual" ayuda="Retiros del mes ÷ planta promedio (%)" puntos={d.tendencia.map((m) => ({ etiqueta: m.etiqueta, valor: m.ir === null ? null : Number(m.ir) }))} />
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
            {!area && <Partes titulo="Planta por área" datos={d.planta.por_area} />}
            <Partes titulo="Por tipo de contrato" datos={d.planta.por_tipo_contrato} orden={["Indefinido", "Término fijo", "Obra o labor"]} />
            <Partes titulo="Por sexo" datos={d.planta.por_sexo} orden={["Mujeres", "Hombres"]} />
            <Barras titulo="Horas de ausencia por causa" datos={d.ausentismo.por_causa} unidad=" h" />
          </div>
        </div>
      )}
    </>
  );
}
