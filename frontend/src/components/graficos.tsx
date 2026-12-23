import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import type { SeccionMenu } from "@/components/menu";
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
      <div className="crece flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden>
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

/** Cuenta desde cero la primera vez que llega el número; después cambia de una vez. */
function Cifra({ valor }: { valor: number }) {
  const [visto, setVisto] = useState(() => (matchMedia("(prefers-reduced-motion: reduce)").matches ? valor : 0));
  const contado = useRef(false);
  useEffect(() => {
    if (contado.current || valor < 2 || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setVisto(valor);
      return;
    }
    let cuadro = 0;
    let inicio: number | undefined;
    const paso = (t: number) => {
      inicio ??= t;
      const avance = Math.min(1, (t - inicio) / 500);
      setVisto(Math.round(valor * (1 - (1 - avance) ** 3)));
      if (avance < 1) cuadro = requestAnimationFrame(paso);
      else contado.current = true;
    };
    cuadro = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(cuadro);
  }, [valor]);
  return <>{visto.toLocaleString("es-CO")}</>;
}

/** Tarjeta de resumen: título, enlace, cifra grande y, abajo, su distribución. */
export function TarjetaResumen({ titulo, seccion, className, ayuda, valor, unidad, enlace, children }: { titulo: string; /** Categoría del menú de la que toma ícono y color. */ seccion?: SeccionMenu; className?: string; ayuda?: string; valor: ReactNode; unidad?: string; enlace?: { a: string; texto?: string }; children?: ReactNode }) {
  return (
    <Tarjeta className={cn("flex flex-col p-4 sm:p-5", className)}>
      <div className="flex min-h-10 items-start justify-between gap-2 sm:min-h-7 sm:items-center">
        <div className="flex min-w-0 items-center gap-1">
          {seccion?.icono && <span className="mr-1 grid size-7 shrink-0 place-items-center rounded-lg max-sm:hidden" style={{ backgroundColor: seccion.fondo, color: seccion.color }}><seccion.icono className="size-4" /></span>}
          <h2 className="text-sm font-medium text-slate-600">{titulo}</h2>
          {ayuda && <Ayuda>{ayuda}</Ayuda>}
        </div>
        {enlace && <EnlaceTarjeta a={enlace.a} de={titulo}>{enlace.texto}</EnlaceTarjeta>}
      </div>
      <p className="my-3 text-3xl font-semibold tabular-nums text-slate-900">
        {typeof valor === "number" ? <Cifra valor={valor} /> : valor}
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

function useMedida() {
  const ref = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(0);
  const [alto, setAlto] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const o = new ResizeObserver(([r]) => {
      setAncho(Math.round(r.contentRect.width));
      setAlto(Math.round(r.contentRect.height));
    });
    o.observe(ref.current);
    return () => o.disconnect();
  }, []);
  return [ref, ancho, alto] as const;
}

function Globo({ x, ancho, children }: { x: number; ancho: number; children: ReactNode }) {
  const lado = x < 80 ? "" : x > ancho - 80 ? "-translate-x-full" : "-translate-x-1/2";
  return <div className={cn("pointer-events-none absolute top-0 z-10 rounded-md bg-[#1b1b1b] px-2.5 py-1.5 text-xs whitespace-nowrap text-white", lado)} style={{ left: x }}>{children}</div>;
}

interface Punto {
  etiqueta: string;
  valor: number | null;
}

/** Una serie en el tiempo; ocupa el alto libre de su tarjeta (mínimo 200 px). El valor aparece al pasar el cursor o al tocar. */
export function GraficoLinea({ nombre, puntos, sufijo = "", enteros = false }: { nombre: string; puntos: Punto[]; sufijo?: string; enteros?: boolean }) {
  const [ref, W, alto] = useMedida();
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
  // Relleno suave bajo la línea; solo si no hay meses sin dato.
  const completa = puntos.length > 1 && puntos.every((p) => p.valor !== null);
  const relleno = useId();
  puntos.forEach((p, i) => {
    if (p.valor !== null) d += `${i > 0 && puntos[i - 1].valor !== null ? "L" : "M"}${x(i)},${y(p.valor)} `;
  });
  const sel = activo === null ? null : puntos[activo];
  const ubicar = (e: React.PointerEvent<SVGSVGElement>) => {
    const i = Math.round((e.clientX - e.currentTarget.getBoundingClientRect().left - M.l) / paso);
    setActivo(Math.min(puntos.length - 1, Math.max(0, i)));
  };
  return (
    <div ref={ref} className="relative min-h-[200px] flex-1">
      {W > 0 && (
        <svg width={W} height={alto} className="absolute inset-0 touch-pan-y" role="img" aria-label={`${nombre}: ${puntos.map((p) => `${p.etiqueta} ${texto(p.valor)}`).join(", ")}`} onPointerMove={ubicar} onPointerDown={ubicar} onPointerLeave={() => setActivo(null)}>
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
          {completa && (
            <>
              <defs><linearGradient id={relleno} x1="0" x2="0" y1="0" y2="1"><stop stopColor="#1e56a3" stopOpacity={0.18} /><stop offset="1" stopColor="#1e56a3" stopOpacity={0} /></linearGradient></defs>
              <path key={`r-${nombre}`} d={`${d}L${x(puntos.length - 1)},${alto - M.b} L${x(0)},${alto - M.b} Z`} fill={`url(#${relleno})`} className="relleno" />
            </>
          )}
          <path key={nombre} d={d} pathLength={completa ? 1 : undefined} fill="none" className={cn("stroke-marca-600", completa && "trazo")} strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
          {activo !== null && sel?.valor != null && <circle cx={x(activo)} cy={y(sel.valor)} r={5} className="fill-marca-600 stroke-white" strokeWidth={2} />}
        </svg>
      )}
      {sel && activo !== null && <Globo x={x(activo)} ancho={W}>{sel.etiqueta} · <strong className="font-semibold tabular-nums">{texto(sel.valor)}</strong></Globo>}
    </div>
  );
}

/** Barras verticales delgadas; con varias partes se apilan de abajo hacia arriba. */
export function GraficoBarras({ nombre, barras, alto = 200 }: { nombre: string; barras: { etiqueta: string; partes: { valor: number; color: string }[]; cifra: string; detalle: string }[]; alto?: number }) {
  const [ref, W] = useMedida();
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
