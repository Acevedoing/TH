import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, Briefcase, CalendarClock, ChevronDown, ChevronRight, FileText, GraduationCap, Mail, Search, Target, UserRound } from "lucide-react";
import { useEffect, useMemo, useState, type ComponentType } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertaError, Cargando, EncabezadoPagina, Entrada, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, cop, fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { EventoLinea, Persona, ResumenColaborador } from "@/lib/tipos";

export function Iniciales({ nombre, className }: { nombre: string; className?: string }) {
  const partes = nombre.split(" ").filter(Boolean);
  return (
    <div className={cn("grid size-10 shrink-0 place-items-center rounded-full bg-marca-100 text-sm font-semibold text-marca-800", className)} aria-hidden>
      {(partes[0]?.[0] ?? "") + (partes[2]?.[0] ?? partes[1]?.[0] ?? "")}
    </div>
  );
}

function antiguedad(meses: number | null) {
  if (meses === null) return "—";
  const anios = Math.floor(meses / 12);
  const resto = meses % 12;
  const partes = [anios && `${anios} ${anios === 1 ? "año" : "años"}`, resto && `${resto} ${resto === 1 ? "mes" : "meses"}`].filter(Boolean);
  return partes.length ? partes.join(" y ") : "Menos de un mes";
}

// ---------- ficha: resumen y línea de tiempo ----------

export function ResumenFicha({ colaboradorId }: { colaboradorId: string }) {
  const r = useQuery({ queryKey: ["resumen", colaboradorId], queryFn: () => api<ResumenColaborador>(`/personas/${colaboradorId}/resumen`) });
  if (!r.data) return null;
  const d = r.data;
  const datos: { titulo: string; valor: React.ReactNode }[] = [
    { titulo: "Cargo", valor: d.cargo ?? "Sin contrato" },
    { titulo: "Área y sede", valor: [d.area, d.sede].filter(Boolean).join(" · ") || "—" },
    { titulo: "Jefe inmediato", valor: d.jefe ? <Link className="text-marca-700 hover:underline" to={`/directorio?persona=${d.jefe_id}`}>{d.jefe}</Link> : "—" },
    { titulo: "Antigüedad", valor: antiguedad(d.antiguedad_meses) },
    { titulo: "Contrato", valor: d.tipo_contrato ? `${d.tipo_contrato}${d.fin_contrato ? ` hasta ${fecha(d.fin_contrato)}` : ""}` : "—" },
    ...(d.salario ? [{ titulo: "Salario", valor: cop(d.salario) }] : []),
  ];
  return (
    <Tarjeta className="mb-5 grid grid-cols-2 gap-x-6 gap-y-3 p-4 sm:grid-cols-3 2xl:grid-cols-6">
      {datos.map((x) => (
        <div key={x.titulo} className="min-w-0">
          <p className="text-xs text-slate-500">{x.titulo}</p>
          <p className="text-sm font-medium break-words">{x.valor}</p>
        </div>
      ))}
      {(d.firmas_pendientes > 0 || d.certificados_formacion > 0) && (
        <div className="flex flex-wrap gap-3 text-xs text-slate-600 col-span-2 sm:col-span-3 2xl:col-span-6">
          {d.firmas_pendientes > 0 && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-800">{d.firmas_pendientes} documentos por firmar</span>}
          {d.certificados_formacion > 0 && <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-800">{d.certificados_formacion} certificados de formación</span>}
        </div>
      )}
    </Tarjeta>
  );
}

const ICONOS: Record<EventoLinea["categoria"], ComponentType<{ className?: string }>> = {
  contrato: Briefcase,
  tiempo: CalendarClock,
  formacion: GraduationCap,
  desempeno: Target,
  documento: FileText,
};
const TONOS: Record<EventoLinea["categoria"], string> = {
  contrato: "bg-marca-100 text-marca-800",
  tiempo: "bg-amber-100 text-amber-800",
  formacion: "bg-emerald-100 text-emerald-800",
  desempeno: "bg-violet-100 text-violet-800",
  documento: "bg-sky-100 text-sky-800",
};
const CATEGORIAS: Record<EventoLinea["categoria"], string> = {
  contrato: "Contrato",
  tiempo: "Tiempo",
  formacion: "Formación",
  desempeno: "Desempeño",
  documento: "Documentos",
};

export function LineaTiempo({ colaboradorId }: { colaboradorId: string }) {
  const eventos = useQuery({ queryKey: ["linea-tiempo", colaboradorId], queryFn: () => api<EventoLinea[]>(`/personas/${colaboradorId}/linea-tiempo`) });
  const [filtro, setFiltro] = useState<EventoLinea["categoria"] | "">("");
  if (eventos.isLoading) return <Cargando />;
  if (eventos.error) return <AlertaError error={eventos.error} />;
  const lista = (eventos.data ?? []).filter((e) => !filtro || e.categoria === filtro);
  const presentes = [...new Set((eventos.data ?? []).map((e) => e.categoria))];
  return (
    <Tarjeta className="p-5">
      {presentes.length > 1 && (
        <div className="mb-4 flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por tipo">
          {(["", ...presentes] as const).map((c) => (
            <button
              key={c || "todos"}
              onClick={() => setFiltro(c)}
              aria-pressed={filtro === c}
              className={cn("rounded-full border px-3 py-1 text-xs", filtro === c ? "border-marca-600 bg-marca-50 text-marca-800" : "border-slate-200 text-slate-600 hover:bg-slate-50")}
            >
              {c ? CATEGORIAS[c] : "Todo"}
            </button>
          ))}
        </div>
      )}
      {lista.length === 0 ? (
        <p className="text-sm text-slate-500">Aún no hay hechos registrados.</p>
      ) : (
        <ol className="relative space-y-4 border-l border-slate-200 pl-6">
          {lista.map((e, i) => {
            const Icono = ICONOS[e.categoria];
            const contenido = (
              <>
                <p className="text-sm font-medium">{e.titulo}</p>
                {e.detalle && <p className="text-xs text-slate-500">{e.detalle}</p>}
              </>
            );
            return (
              <li key={i} className="relative">
                <span className={cn("absolute -left-[2.15rem] grid size-7 place-items-center rounded-full ring-4 ring-white", TONOS[e.categoria])}>
                  <Icono className="size-3.5" />
                </span>
                <p className="text-xs text-slate-400">{fecha(e.fecha)}</p>
                {e.enlace ? <Link to={e.enlace} className="block hover:text-marca-700">{contenido}</Link> : contenido}
              </li>
            );
          })}
        </ol>
      )}
    </Tarjeta>
  );
}

// ---------- directorio ----------

export function useDirectorio() {
  const { empresa } = useEmpresa();
  return useQuery({
    queryKey: ["directorio", empresa?.id],
    queryFn: () => api<Persona[]>("/personas/directorio", { query: { empresa_id: empresa?.id } }),
    staleTime: 5 * 60_000,
  });
}

function TarjetaPersona({ p, jefe, resaltada }: { p: Persona; jefe?: Persona; resaltada?: boolean }) {
  const { puede, me } = useSesion();
  const verFicha = me?.colaborador_id === p.id || puede("colaboradores:leer", "equipo");
  return (
    <Tarjeta id={`persona-${p.id}`} className={cn("flex gap-3 p-4", resaltada && "ring-2 ring-marca-500")}>
      <Iniciales nombre={p.nombre} />
      <div className="min-w-0 text-sm">
        <p className="truncate font-medium">{verFicha ? <Link to={`/colaboradores/${p.id}`} className="hover:text-marca-700">{p.nombre}</Link> : p.nombre}</p>
        <p className="truncate text-slate-600">{p.cargo}</p>
        <p className="truncate text-xs text-slate-500">{[p.area, p.sede].filter(Boolean).join(" · ")}</p>
        {jefe && <p className="truncate text-xs text-slate-500">Reporta a {jefe.nombre}</p>}
        {p.email_corporativo && (
          <a href={`mailto:${p.email_corporativo}`} className="mt-1 inline-flex max-w-full items-center gap-1 truncate text-xs text-marca-700 hover:underline">
            <Mail className="size-3 shrink-0" /> {p.email_corporativo}
          </a>
        )}
      </div>
    </Tarjeta>
  );
}

export function Directorio() {
  const personas = useDirectorio();
  const [parametros] = useSearchParams();
  const resaltada = parametros.get("persona");
  const [texto, setTexto] = useState("");
  const [area, setArea] = useState("");
  const porId = useMemo(() => new Map((personas.data ?? []).map((p) => [p.id, p])), [personas.data]);
  const areas = useMemo(() => [...new Map((personas.data ?? []).filter((p) => p.area_id).map((p) => [p.area_id!, p.area!])).entries()].sort((a, b) => a[1].localeCompare(b[1])), [personas.data]);
  useEffect(() => {
    if (resaltada && personas.data) document.getElementById(`persona-${resaltada}`)?.scrollIntoView({ block: "center" });
  }, [resaltada, personas.data]);
  const t = texto.trim().toLowerCase();
  const lista = (personas.data ?? []).filter(
    (p) => (!area || p.area_id === area) && (!t || [p.nombre, p.cargo, p.area, p.sede].some((x) => x?.toLowerCase().includes(t))),
  );
  return (
    <>
      <EncabezadoPagina
        titulo="Directorio"
        descripcion="Quién es quién en la empresa: cargo, área y correo corporativo."
        acciones={<Link to="/organigrama" className="text-sm font-medium text-marca-700 hover:underline">Ver organigrama</Link>}
      />
      <div className="mb-4 flex flex-wrap gap-2">
        <div className="relative min-w-60 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-slate-400" />
          <Entrada className="pl-8" placeholder="Buscar por nombre, cargo, área o sede" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar en el directorio" />
        </div>
        <Seleccion className="w-56" value={area} onChange={(e) => setArea(e.target.value)} aria-label="Área">
          <option value="">Todas las áreas</option>
          {areas.map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
        </Seleccion>
      </div>
      {personas.isLoading ? <Cargando /> : personas.error ? <AlertaError error={personas.error} /> : (
        <>
          <p className="mb-2 text-xs text-slate-500">{lista.length} {lista.length === 1 ? "persona" : "personas"}</p>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {lista.map((p) => <TarjetaPersona key={p.id} p={p} jefe={p.jefe_id ? porId.get(p.jefe_id) : undefined} resaltada={p.id === resaltada} />)}
          </div>
        </>
      )}
    </>
  );
}

// ---------- organigrama ----------

function Nodo({ p, hijos, nivel, abiertos, alternar }: { p: Persona; hijos: Map<string | null, Persona[]>; nivel: number; abiertos: Set<string>; alternar: (id: string) => void }) {
  const propios = hijos.get(p.id) ?? [];
  const abierto = abiertos.has(p.id);
  return (
    <li>
      <div className="flex items-center gap-2 py-1">
        {propios.length ? (
          <button onClick={() => alternar(p.id)} className="rounded p-0.5 text-slate-500 hover:bg-slate-100" aria-expanded={abierto} aria-label={`${abierto ? "Ocultar" : "Mostrar"} el equipo de ${p.nombre}`}>
            {abierto ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
          </button>
        ) : <span className="w-5" />}
        <Link to={`/directorio?persona=${p.id}`} className="flex min-w-0 items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 hover:border-marca-400">
          <Iniciales nombre={p.nombre} className="size-7 text-xs" />
          <span className="min-w-0">
            <span className="block truncate text-sm font-medium">{p.nombre}</span>
            <span className="block truncate text-xs text-slate-500">{p.cargo}{p.area ? ` · ${p.area}` : ""}</span>
          </span>
          {propios.length > 0 && <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-xs text-slate-600" title="Personas a cargo">{propios.length}</span>}
        </Link>
      </div>
      {abierto && propios.length > 0 && (
        <ul className="ml-3 border-l border-slate-200 pl-4">
          {propios.map((h) => <Nodo key={h.id} p={h} hijos={hijos} nivel={nivel + 1} abiertos={abiertos} alternar={alternar} />)}
        </ul>
      )}
    </li>
  );
}

export function Organigrama() {
  const personas = useDirectorio();
  const { hijos, raices } = useMemo(() => {
    const lista = personas.data ?? [];
    const ids = new Set(lista.map((p) => p.id));
    const hijos = new Map<string | null, Persona[]>();
    for (const p of lista) {
      const clave = p.jefe_id && ids.has(p.jefe_id) ? p.jefe_id : null;
      hijos.set(clave, [...(hijos.get(clave) ?? []), p]);
    }
    // Primero quienes tienen equipo: son la cabeza de la estructura.
    const raices = (hijos.get(null) ?? []).sort((a, b) => (hijos.get(b.id)?.length ?? 0) - (hijos.get(a.id)?.length ?? 0) || a.nombre.localeCompare(b.nombre));
    return { hijos, raices };
  }, [personas.data]);
  const [abiertos, setAbiertos] = useState<Set<string> | null>(null);
  const actuales = abiertos ?? new Set(raices.filter((r) => hijos.has(r.id)).map((r) => r.id));
  const alternar = (id: string) => {
    const s = new Set(actuales);
    if (s.has(id)) s.delete(id);
    else s.add(id);
    setAbiertos(s);
  };
  const todos = () => setAbiertos(new Set([...hijos.keys()].filter((k): k is string => !!k)));
  const conEquipo = raices.filter((r) => hijos.has(r.id));
  const sueltos = raices.filter((r) => !hijos.has(r.id));
  return (
    <>
      <EncabezadoPagina
        titulo="Organigrama"
        descripcion="Construido con el jefe inmediato de cada contrato vigente."
        acciones={<button onClick={todos} className="text-sm font-medium text-marca-700 hover:underline">Expandir todo</button>}
      />
      {personas.isLoading ? <Cargando /> : personas.error ? <AlertaError error={personas.error} /> : (
        <div className="space-y-4">
          <Tarjeta className="overflow-x-auto p-4">
            {conEquipo.length ? (
              <ul>{conEquipo.map((r) => <Nodo key={r.id} p={r} hijos={hijos} nivel={0} abiertos={actuales} alternar={alternar} />)}</ul>
            ) : <p className="text-sm text-slate-500">Aún no hay jefes inmediatos registrados en los contratos.</p>}
          </Tarjeta>
          {sueltos.length > 0 && (
            <Tarjeta className="p-4">
              <p className="mb-2 flex items-center gap-1.5 text-sm font-medium"><UserRound className="size-4" /> Sin jefe inmediato registrado ({sueltos.length})</p>
              <p className="mb-3 text-xs text-slate-500">Registre el jefe en el contrato (otrosí) para ubicarlos en la estructura.</p>
              <div className="flex flex-wrap gap-2">
                {sueltos.map((p) => (
                  <Link key={p.id} to={`/directorio?persona=${p.id}`} className="rounded-md border border-slate-200 px-2.5 py-1 text-sm hover:border-marca-400">
                    {p.nombre} <span className="text-xs text-slate-500">· {p.cargo}</span>
                  </Link>
                ))}
              </div>
            </Tarjeta>
          )}
          <p className="flex items-center gap-1.5 text-xs text-slate-500"><BadgeCheck className="size-3.5" /> Solo se muestran datos corporativos; los datos personales siguen protegidos en el expediente.</p>
        </div>
      )}
    </>
  );
}
