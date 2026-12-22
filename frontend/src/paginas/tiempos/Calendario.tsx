import { useQuery } from "@tanstack/react-query";
import { ChevronLeftRegular, ChevronRightRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { Boton, Cargando, EncabezadoPagina, Insignia, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha } from "@/lib/formato";
import type { Ausencia } from "@/lib/tipos";

const MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
const DIAS = ["D", "L", "M", "M", "J", "V", "S"];

export const COLORES: Record<Ausencia["clase"], string> = {
  vacaciones: "bg-emerald-500",
  licencia: "bg-sky-500",
  permiso: "bg-amber-400",
  no_disponible: "bg-slate-400",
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

/** En el celular el mes no cabe en columnas: se muestra como lista, en orden de fecha. */
function Agenda({ ausencias, hoy }: { ausencias: Ausencia[]; hoy: string }) {
  const orden = [...ausencias].sort((a, b) => a.desde.localeCompare(b.desde) || a.colaborador_nombre.localeCompare(b.colaborador_nombre));
  return (
    <ul className="divide-y divide-slate-100 md:hidden">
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

/** Calendario del equipo: quién no está cada día del mes, dentro del alcance del usuario. */
export function Calendario() {
  const hoy = new Date();
  const [mes, setMes] = useState(new Date(hoy.getFullYear(), hoy.getMonth(), 1));
  const ultimo = new Date(mes.getFullYear(), mes.getMonth() + 1, 0);
  const dias = Array.from({ length: ultimo.getDate() }, (_, i) => new Date(mes.getFullYear(), mes.getMonth(), i + 1));
  const ausencias = useAusencias(iso(mes), iso(ultimo));
  const personas = [...new Map((ausencias.data ?? []).map((a) => [a.colaborador_id, a.colaborador_nombre])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
  const hoyIso = iso(hoy);
  const mover = (n: number) => setMes(new Date(mes.getFullYear(), mes.getMonth() + n, 1));

  return (
    <>
      <EncabezadoPagina
        titulo="Calendario del equipo"
        descripcion="Vacaciones, licencias y permisos de las personas a su cargo. Las incapacidades y suspensiones aparecen como «No disponible», sin el motivo."
        acciones={
          <div className="flex items-center gap-1">
            <Boton variante="secundario" tamano="icono" onClick={() => mover(-1)} aria-label="Mes anterior"><ChevronLeftRegular className="size-4" /></Boton>
            <span className="w-36 text-center text-sm font-medium">{MESES[mes.getMonth()]} {mes.getFullYear()}</span>
            <Boton variante="secundario" tamano="icono" onClick={() => mover(1)} aria-label="Mes siguiente"><ChevronRightRegular className="size-4" /></Boton>
          </div>
        }
      />
      <div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-600">
        {Object.entries(LEYENDA).map(([k, v]) => <span key={k} className="flex items-center gap-1.5"><span className={cn("size-3 rounded-sm", COLORES[k as Ausencia["clase"]])} />{v}</span>)}
        <span className="flex items-center gap-1.5"><span className="size-3 rounded-sm bg-emerald-500 opacity-40" />Por aprobar</span>
      </div>
      <Tarjeta className="overflow-hidden">
        {ausencias.isLoading ? <Cargando /> : personas.length === 0 ? (
          <p className="p-6 text-center text-sm text-slate-500">Nadie de su equipo tiene ausencias registradas en {MESES[mes.getMonth()].toLowerCase()}.</p>
        ) : (
          <>
          <Agenda ausencias={ausencias.data ?? []} hoy={hoyIso} />
          <div className="overflow-x-auto max-md:hidden">
          <table className="w-full min-w-[720px] border-collapse text-xs">
            <thead>
              <tr>
                <th className="sticky left-0 z-10 w-48 bg-white px-3 py-2 text-left font-semibold text-slate-500">Persona</th>
                {dias.map((d) => (
                  <th key={d.getDate()} className={cn("w-7 py-1 text-center font-normal", (d.getDay() === 0 || d.getDay() === 6) && "bg-slate-50 text-slate-500", iso(d) === hoyIso && "text-marca-700")}>
                    <span className="block">{DIAS[d.getDay()]}</span>
                    <span className={cn("block font-semibold", iso(d) === hoyIso && "mx-auto grid size-5 place-items-center rounded-full bg-marca-700 text-white")}>{d.getDate()}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {personas.map(([id, nombre]) => {
                const suyas = (ausencias.data ?? []).filter((a) => a.colaborador_id === id);
                return (
                  <tr key={id} className="border-t border-slate-100">
                    <td className="sticky left-0 z-10 truncate bg-white px-3 py-1.5 text-sm">{nombre}</td>
                    {dias.map((d) => {
                      const dia = iso(d);
                      const a = suyas.find((x) => x.desde <= dia && x.hasta >= dia);
                      return (
                        <td key={dia} className={cn("p-0.5", (d.getDay() === 0 || d.getDay() === 6) && "bg-slate-50")}>
                          {a && <div title={`${a.nombre} · ${fecha(a.desde)} – ${fecha(a.hasta)}${a.pendiente ? " · por aprobar" : ""}`} className={cn("h-5 rounded-sm", COLORES[a.clase], a.pendiente && "opacity-40")}><span className="sr-only">{a.nombre}</span></div>}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
          </div>
          </>
        )}
      </Tarjeta>
    </>
  );
}
