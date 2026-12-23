import { useQuery } from "@tanstack/react-query";
import { ChevronLeftRegular, ChevronRightRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { AlertaError, Boton, EncabezadoPagina, Insignia, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, contar, fecha } from "@/lib/formato";
import type { Ausencia, FestivoCalendario } from "@/lib/tipos";

const MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
const DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

export const COLORES: Record<Ausencia["clase"], string> = {
  vacaciones: "bg-emerald-500",
  licencia: "bg-sky-500",
  permiso: "bg-amber-400",
  no_disponible: "bg-slate-400",
};
/** Cintas: fondo suave con texto oscuro y el color de la clase en el borde. */
const CINTAS: Record<Ausencia["clase"], string> = {
  vacaciones: "bg-emerald-100 text-emerald-900 border-emerald-500",
  licencia: "bg-sky-100 text-sky-900 border-sky-500",
  permiso: "bg-amber-100 text-amber-900 border-amber-500",
  no_disponible: "bg-slate-200 text-slate-800 border-slate-500",
};
const LEYENDA: Record<Ausencia["clase"], string> = {
  vacaciones: "Vacaciones",
  licencia: "Licencia",
  permiso: "Permiso",
  no_disponible: "No disponible (motivo reservado)",
};

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export function useAusencias(desde: string, hasta: string) {
  const { empresa } = useEmpresa();
  return useQuery({
    queryKey: ["ausencias", empresa?.id, desde, hasta],
    queryFn: () => api<Ausencia[]>("/tiempos/ausencias", { query: { empresa_id: empresa?.id, desde, hasta } }),
    enabled: !!empresa,
  });
}

/** En el celular las cintas no caben en cada día: el mes muestra puntos y debajo va la lista, en orden de fecha. */
function Agenda({ ausencias, festivos, hoy }: { ausencias: Ausencia[]; festivos: FestivoCalendario[]; hoy: string }) {
  const orden = [...ausencias].sort((a, b) => a.desde.localeCompare(b.desde) || a.colaborador_nombre.localeCompare(b.colaborador_nombre));
  if (!orden.length && !festivos.length) return null;
  return (
    <ul className="divide-y divide-slate-100 border-t border-slate-200 md:hidden">
      {festivos.map((f) => (
        <li key={f.fecha} className="flex gap-3 px-4 py-3 text-sm">
          <span className="mt-1 size-3 shrink-0 rounded-sm border border-slate-400 bg-slate-100" />
          <div><p className="font-medium">{f.nombre}</p><p className="text-xs text-slate-500">Festivo · {fecha(f.fecha)}</p></div>
        </li>
      ))}
      {orden.map((a) => (
        <li key={`${a.colaborador_id}-${a.desde}-${a.nombre}`} className="flex gap-3 px-4 py-3 text-sm">
          <span className={cn("mt-1 size-3 shrink-0 rounded-sm", COLORES[a.clase], a.pendiente && "opacity-40")} />
          <div className="min-w-0 flex-1">
            <p className="font-medium">{a.colaborador_nombre}</p>
            <p className="text-xs text-slate-500">{a.nombre} · {a.desde === a.hasta ? fecha(a.desde) : `${fecha(a.desde)} – ${fecha(a.hasta)}`}</p>
          </div>
          {a.pendiente ? <Insignia tono="aviso" className="self-start!">Por aprobar</Insignia> : a.desde <= hoy && a.hasta >= hoy && <Insignia tono="info" className="self-start!">Hoy</Insignia>}
        </li>
      ))}
    </ul>
  );
}

type Cinta = { a: Ausencia; inicio: number; largo: number; fila: number };

/** Cintas de una semana: cada ausencia toma la primera fila libre. `inicio` va de 0 (lunes) a 6. */
function cintasDe(semana: (string | null)[], ausencias: Ausencia[]): Cinta[] {
  const libreDesde: number[] = [];
  return ausencias
    .map((a) => {
      const dias = semana.flatMap((d, i) => (d && a.desde <= d && a.hasta >= d ? [i] : []));
      return { a, inicio: dias[0] ?? -1, largo: dias.length };
    })
    .filter((c) => c.largo > 0)
    .sort((x, y) => x.inicio - y.inicio || y.largo - x.largo || x.a.colaborador_nombre.localeCompare(y.a.colaborador_nombre))
    .map((c) => {
      let fila = libreDesde.findIndex((l) => l <= c.inicio);
      if (fila < 0) fila = libreDesde.length;
      libreDesde[fila] = c.inicio + c.largo;
      return { ...c, fila };
    });
}

/** Calendario del equipo: quién no está cada día del mes, dentro del alcance del usuario. El mes se ve siempre, haya o no ausencias. */
export function Calendario() {
  const hoy = new Date();
  const [mes, setMes] = useState(new Date(hoy.getFullYear(), hoy.getMonth(), 1));
  const ultimo = new Date(mes.getFullYear(), mes.getMonth() + 1, 0);
  const desde = iso(mes);
  const hasta = iso(ultimo);
  const ausencias = useAusencias(desde, hasta);
  const festivos = useQuery({ queryKey: ["festivos-calendario", desde], queryFn: () => api<FestivoCalendario[]>("/tiempos/festivos", { query: { desde, hasta } }), staleTime: Infinity });
  const lista = ausencias.data ?? [];
  const hoyIso = iso(hoy);
  const esteMes = hoyIso >= desde && hoyIso <= hasta;
  const mover = (n: number) => setMes(new Date(mes.getFullYear(), mes.getMonth() + n, 1));

  const vacios = (mes.getDay() + 6) % 7; // la semana empieza el lunes
  const celdas: (string | null)[] = [...Array<null>(vacios).fill(null), ...Array.from({ length: ultimo.getDate() }, (_, i) => iso(new Date(mes.getFullYear(), mes.getMonth(), i + 1)))];
  while (celdas.length % 7) celdas.push(null);
  const semanas = Array.from({ length: celdas.length / 7 }, (_, i) => celdas.slice(i * 7, i * 7 + 7));

  return (
    <>
      <EncabezadoPagina
        titulo="Calendario del equipo"
        descripcion={ausencias.data && (lista.length ? contar(lista.length, "ausencia") : "Sin ausencias")}
        ayuda="Las incapacidades y suspensiones aparecen como «No disponible»."
        acciones={
          <div className="flex items-center gap-1">
            <Boton variante="secundario" tamano="icono" onClick={() => mover(-1)} aria-label="Mes anterior"><ChevronLeftRegular className="size-4" /></Boton>
            <span aria-live="polite" className="w-36 text-center text-sm font-medium">{MESES[mes.getMonth()]} {mes.getFullYear()}</span>
            <Boton variante="secundario" tamano="icono" onClick={() => mover(1)} aria-label="Mes siguiente"><ChevronRightRegular className="size-4" /></Boton>
            <Boton variante="secundario" className="ml-1!" disabled={esteMes} onClick={() => setMes(new Date(hoy.getFullYear(), hoy.getMonth(), 1))}>Hoy</Boton>
          </div>
        }
      />
      <AlertaError error={ausencias.error ?? festivos.error} />
      <div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-600">
        {Object.entries(LEYENDA).map(([k, v]) => <span key={k} className="flex items-center gap-1.5"><span className={cn("size-3 rounded-sm", COLORES[k as Ausencia["clase"]])} />{v}</span>)}
        <span className="flex items-center gap-1.5"><span className="size-3 rounded-sm border border-dashed border-slate-500" />Por aprobar</span>
      </div>
      <Tarjeta className="overflow-hidden">
        <div aria-hidden className="grid grid-cols-7 text-xs font-medium text-slate-500">
          {DIAS.map((d) => <span key={d} className="px-2 py-2 max-md:text-center">{d}</span>)}
        </div>
        {semanas.map((semana, n) => {
          const cintas = cintasDe(semana, lista);
          const filas = Math.max(2, ...cintas.map((c) => c.fila + 1));
          return (
            <div key={n} className="grid grid-cols-7 border-t border-slate-100 max-md:auto-rows-[52px] md:grid-rows-(--filas)" style={{ "--filas": `32px repeat(${filas}, 26px) 6px` } as React.CSSProperties}>
              {semana.map((dia, i) => {
                const festivo = festivos.data?.find((f) => f.fecha === dia);
                const suyas = dia ? lista.filter((a) => a.desde <= dia && a.hasta >= dia) : [];
                return (
                  <div key={i} style={{ gridColumn: i + 1 }} className={cn("row-start-1 min-w-0 border-l border-slate-100 p-1.5 text-xs text-slate-600 first:border-l-0 max-md:text-center md:row-end-[-1]", (i > 4 || festivo || !dia) && "bg-slate-50")}>
                    {dia && (
                      <p className="flex items-center gap-1.5 max-md:justify-center">
                        <time dateTime={dia} aria-current={dia === hoyIso ? "date" : undefined} className={cn("grid size-5 shrink-0 place-items-center rounded-full font-semibold tabular-nums", dia === hoyIso && "bg-marca-700 text-white", festivo && dia !== hoyIso && "bg-slate-200 text-slate-800")}>{Number(dia.slice(8))}</time>
                        {festivo && <span title={festivo.nombre} className="truncate max-md:sr-only">{festivo.nombre}</span>}
                      </p>
                    )}
                    <span aria-hidden className="mt-1 flex justify-center gap-0.5 md:hidden">{suyas.slice(0, 3).map((a) => <span key={`${a.colaborador_id}-${a.desde}`} className={cn("size-1.5 rounded-full", COLORES[a.clase])} />)}</span>
                  </div>
                );
              })}
              {cintas.map(({ a, inicio, largo, fila }) => {
                const detalle = `${a.nombre} · ${fecha(a.desde)} – ${fecha(a.hasta)}${a.pendiente ? " · por aprobar" : ""}`;
                return (
                  <div
                    key={`${a.colaborador_id}-${a.desde}-${a.nombre}`}
                    title={`${a.colaborador_nombre} · ${detalle}`}
                    style={{ gridColumn: `${inicio + 1} / span ${largo}`, gridRow: fila + 2 }}
                    className={cn("mx-1 my-0.5 truncate rounded-md border-l-3 px-2 text-xs leading-[22px] font-medium max-md:hidden", CINTAS[a.clase], a.pendiente && "border border-l-3 border-dashed bg-white leading-5")}
                  >
                    {a.colaborador_nombre}<span className="sr-only"> · {detalle}</span>
                  </div>
                );
              })}
            </div>
          );
        })}
        <Agenda ausencias={lista} festivos={festivos.data ?? []} hoy={hoyIso} />
      </Tarjeta>
    </>
  );
}
