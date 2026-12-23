import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Ayuda, Tarjeta } from "@/components/ui";
import { cn } from "@/lib/formato";

/** Orden fijo para categorías (validado para daltonismo). Verde, ámbar y rojo quedan reservados para estados. */
const CATEGORIAS = ["#1e56a3", "#17a2a2", "#d9822b", "#8a63d2"];
const OTRAS = "#94a3b8";
export const ESTADO = { bien: "#2e9e5b", aviso: "#d99a1c", mal: "#c4314b", neutro: OTRAS } as const;

export interface Segmento {
  etiqueta: string;
  valor: number;
  color: string;
}

/** Conteos por categoría a segmentos: cuatro y el resto en «Otras». Con `orden`, cada categoría conserva su color aunque el filtro cambie. */
export function segmentos(datos: Record<string, number>, orden?: readonly string[]): Segmento[] {
  const claves = orden ?? Object.entries(datos).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k]) => k);
  const visibles = claves.slice(0, CATEGORIAS.length).map((etiqueta, i) => ({ etiqueta, valor: datos[etiqueta] ?? 0, color: CATEGORIAS[i] })).filter((d) => d.valor > 0);
  const resto = Object.values(datos).reduce((s, v) => s + v, 0) - visibles.reduce((s, d) => s + d.valor, 0);
  return resto ? [...visibles, { etiqueta: "Otras", valor: resto, color: OTRAS }] : visibles;
}

/** Partes de un total: segmentos separados por 2 px y leyenda con su cantidad. */
export function BarraSegmentada({ datos, className }: { datos: Segmento[]; className?: string }) {
  const visibles = datos.filter((d) => d.valor > 0);
  return (
    <div className={className}>
      <div className="flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden>
        {visibles.length ? visibles.map((d) => (
          <span key={d.etiqueta} className="min-w-1.5 rounded-xs" style={{ flexGrow: d.valor, flexBasis: 0, backgroundColor: d.color }} title={`${d.etiqueta}: ${d.valor.toLocaleString("es-CO")}`} />
        )) : <span className="flex-1 bg-slate-100" />}
      </div>
      <ul className="mt-2.5 flex min-h-4 flex-wrap gap-x-3 gap-y-1 text-xs text-slate-600">
        {visibles.map((d) => (
          <li key={d.etiqueta} className="flex min-w-0 items-center gap-1.5">
            <span className="size-2 shrink-0 rounded-full" style={{ backgroundColor: d.color }} />
            <span className="truncate">{d.etiqueta}</span>
            <span className="font-medium tabular-nums text-slate-900">{d.valor.toLocaleString("es-CO")}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Enlace discreto de una tarjeta. `de` completa el nombre para lectores de pantalla. */
export function EnlaceTarjeta({ a, de, children = "Ver" }: { a: string; de: string; children?: string }) {
  return (
    <Link to={a} aria-label={`${children}: ${de}`} className="shrink-0 rounded-md bg-gray-100 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-gray-200 max-lg:py-2">
      {children}
    </Link>
  );
}

/** Tarjeta de resumen: título, enlace, cifra grande y, abajo, su distribución. */
export function TarjetaResumen({ titulo, ayuda, valor, unidad, enlace, children }: { titulo: string; ayuda?: string; valor: ReactNode; unidad?: string; enlace?: { a: string; texto?: string }; children?: ReactNode }) {
  return (
    <Tarjeta className="flex flex-col p-4 sm:p-5">
      <div className="flex min-h-10 items-start justify-between gap-2 sm:min-h-7 sm:items-center">
        <div className="flex min-w-0 items-center gap-1">
          <h2 className="text-sm font-medium text-slate-600">{titulo}</h2>
          {ayuda && <Ayuda>{ayuda}</Ayuda>}
        </div>
        {enlace && <EnlaceTarjeta a={enlace.a} de={titulo}>{enlace.texto}</EnlaceTarjeta>}
      </div>
      <p className="my-3 text-3xl font-semibold tabular-nums text-slate-900">
        {valor}
        {unidad && <span className="ml-1.5 text-sm font-normal text-slate-500">{unidad}</span>}
      </p>
      {children && <div className="mt-auto">{children}</div>}
    </Tarjeta>
  );
}

/** Escala desde cero con máximo tres divisiones «redondas». */
function escala(max: number, enteros: boolean) {
  const bruto = Math.max(max, enteros ? 3 : 1) / 3;
  const base = 10 ** Math.floor(Math.log10(bruto));
  let paso = [1, 2, 5, 10].map((m) => m * base).find((p) => p >= bruto) ?? bruto;
  if (enteros) paso = Math.max(1, Math.round(paso));
  const marcas = [0];
  while (marcas[marcas.length - 1] < max || marcas.length < 2) marcas.push(+(paso * marcas.length).toFixed(4));
  return { marcas, tope: marcas[marcas.length - 1] };
}

function useAncho() {
  const ref = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const o = new ResizeObserver(([r]) => setAncho(Math.round(r.contentRect.width)));
    o.observe(ref.current);
    return () => o.disconnect();
  }, []);
  return [ref, ancho] as const;
}

function Globo({ x, ancho, children }: { x: number; ancho: number; children: ReactNode }) {
  const lado = x < 80 ? "" : x > ancho - 80 ? "-translate-x-full" : "-translate-x-1/2";
  return <div className={cn("pointer-events-none absolute top-0 z-10 rounded-md bg-[#1b1b1b] px-2.5 py-1.5 text-xs whitespace-nowrap text-white", lado)} style={{ left: x }}>{children}</div>;
}

interface Punto {
  etiqueta: string;
  valor: number | null;
}

/** Una serie en el tiempo. El valor aparece al pasar el cursor o al tocar. */
export function GraficoLinea({ nombre, puntos, sufijo = "", enteros = false, alto = 200 }: { nombre: string; puntos: Punto[]; sufijo?: string; enteros?: boolean; alto?: number }) {
  const [ref, W] = useAncho();
  const [activo, setActivo] = useState<number | null>(null);
  const M = { t: 12, r: 12, b: 24, l: 44 };
  const texto = (v: number | null) => (v === null ? "—" : `${v.toLocaleString("es-CO", { maximumFractionDigits: 2 })}${sufijo}`);
  const { marcas, tope } = escala(Math.max(0, ...puntos.map((p) => p.valor ?? 0)), enteros);
  const util = Math.max(1, W - M.l - M.r);
  const paso = util / Math.max(1, puntos.length - 1);
  const x = (i: number) => M.l + i * paso;
  const y = (v: number) => alto - M.b - (v / tope) * (alto - M.t - M.b);
  const cada = Math.max(1, Math.ceil(52 / paso));
  let d = "";
  puntos.forEach((p, i) => {
    if (p.valor !== null) d += `${i > 0 && puntos[i - 1].valor !== null ? "L" : "M"}${x(i)},${y(p.valor)} `;
  });
  const sel = activo === null ? null : puntos[activo];
  const ubicar = (e: React.PointerEvent<SVGSVGElement>) => {
    const i = Math.round((e.clientX - e.currentTarget.getBoundingClientRect().left - M.l) / paso);
    setActivo(Math.min(puntos.length - 1, Math.max(0, i)));
  };
  return (
    <div ref={ref} className="relative" style={{ height: alto }}>
      {W > 0 && (
        <svg width={W} height={alto} className="block touch-pan-y" role="img" aria-label={`${nombre}: ${puntos.map((p) => `${p.etiqueta} ${texto(p.valor)}`).join(", ")}`} onPointerMove={ubicar} onPointerDown={ubicar} onPointerLeave={() => setActivo(null)}>
          {marcas.map((v) => (
            <g key={v}>
              <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} className="stroke-gray-100" />
              <text x={M.l - 10} y={y(v) + 4} textAnchor="end" className="fill-slate-500 text-[11px] tabular-nums">{texto(v)}</text>
            </g>
          ))}
          {puntos.map((p, i) => (puntos.length - 1 - i) % cada === 0 && (
            <text key={p.etiqueta} x={x(i)} y={alto - 6} textAnchor={i === puntos.length - 1 ? "end" : "middle"} className="fill-slate-500 text-[11px]">{p.etiqueta}</text>
          ))}
          {activo !== null && <line x1={x(activo)} x2={x(activo)} y1={M.t} y2={alto - M.b} className="stroke-slate-400" strokeDasharray="3 3" />}
          <path d={d} fill="none" className="stroke-marca-600" strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
          {activo !== null && sel?.valor != null && <circle cx={x(activo)} cy={y(sel.valor)} r={5} className="fill-marca-600 stroke-white" strokeWidth={2} />}
        </svg>
      )}
      {sel && activo !== null && <Globo x={x(activo)} ancho={W}>{sel.etiqueta} · <strong className="font-semibold tabular-nums">{texto(sel.valor)}</strong></Globo>}
    </div>
  );
}

/** Barras verticales delgadas; con varias partes se apilan de abajo hacia arriba. */
export function GraficoBarras({ nombre, barras, alto = 200 }: { nombre: string; barras: { etiqueta: string; partes: { valor: number; color: string }[]; cifra: string; detalle: string }[]; alto?: number }) {
  const [ref, W] = useAncho();
  const [activo, setActivo] = useState<number | null>(null);
  const totales = barras.map((b) => b.partes.reduce((s, p) => s + p.valor, 0));
  const max = Math.max(1, ...totales);
  const paso = W / Math.max(1, barras.length);
  return (
    <div ref={ref} className="relative" style={{ height: alto }} onPointerLeave={() => setActivo(null)}>
      <div className="flex h-full" role="img" aria-label={`${nombre}: ${barras.map((b) => `${b.etiqueta} ${b.cifra}`).join(", ")}`}>
        {barras.map((b, i) => (
          <div key={b.etiqueta} className="flex h-full min-w-0 flex-1 flex-col items-center pt-9" onPointerEnter={() => setActivo(i)} onPointerDown={() => setActivo(i)}>
            <div className="relative flex min-h-0 w-full flex-1 items-end justify-center border-b border-gray-200">
              {totales[i] > 0 && activo === null && <span className="absolute text-[11px] tabular-nums text-slate-600" style={{ bottom: `calc(${(totales[i] * 100) / max}% + 4px)` }}>{b.cifra.replace(" %", "")}</span>}
              <div className={cn("flex w-3.5 max-w-[70%] flex-col-reverse gap-0.5 overflow-hidden rounded-t-[4px] transition-opacity sm:w-5", activo !== null && activo !== i && "opacity-50")} style={{ height: `${(totales[i] * 100) / max}%` }}>
                {b.partes.filter((p) => p.valor > 0).map((p) => <span key={p.color} style={{ flexGrow: p.valor, flexBasis: 0, backgroundColor: p.color }} />)}
              </div>
            </div>
            <span className="mt-1.5 text-[11px] text-slate-500">{b.etiqueta}</span>
          </div>
        ))}
      </div>
      {activo !== null && <Globo x={paso * (activo + 0.5)} ancho={W}>{barras[activo].detalle}</Globo>}
    </div>
  );
}
