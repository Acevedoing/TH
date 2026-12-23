import { useQuery } from "@tanstack/react-query";
import { Anillo } from "@/components/Portada";
import { BriefcaseRegular, CalendarClockRegular, ChevronDownRegular, ChevronRightRegular, DocumentRegular, HatGraduationRegular, MailRegular, OrganizationRegular, PersonRegular, SearchRegular, TargetArrowRegular } from "@fluentui/react-icons";
import { useEffect, useMemo, useState, type ComponentType } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Iniciales } from "@/components/Iniciales";
import { PanelPersona } from "@/components/PanelPersona";
import { AlertaError, Boton, BotonEnlace, Cargando, EncabezadoPagina, Entrada, Seleccion, Tarjeta, Vacio } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { antiguedad, cn, cop, fecha } from "@/lib/formato";
import type { EventoLinea, Persona, ResumenColaborador } from "@/lib/tipos";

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
    <div className={cn("mb-5 grid gap-3", d.expediente.length > 0 && "lg:grid-cols-[minmax(0,1fr)_auto]")}>
    <Tarjeta className="grid grid-cols-2 content-center gap-x-6 gap-y-3 p-4 sm:grid-cols-3">
      {datos.map((x) => (
        <div key={x.titulo} className="min-w-0">
          <p className="text-xs text-slate-500">{x.titulo}</p>
          <p className="text-sm font-medium break-words">{x.valor}</p>
        </div>
      ))}
      {(d.firmas_pendientes > 0 || d.certificados_formacion > 0) && (
        <div className="flex flex-wrap gap-3 text-xs text-slate-600 col-span-2 sm:col-span-3">
          {d.firmas_pendientes > 0 && <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-800">{d.firmas_pendientes} documentos por firmar</span>}
          {d.certificados_formacion > 0 && <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-800">{d.certificados_formacion} certificados de formación</span>}
        </div>
      )}
    </Tarjeta>
    {d.expediente.length > 0 && <AvanceExpediente pasos={d.expediente} />}
    </div>
  );
}

/** Dónde se completa cada parte del expediente. */
const PASOS: Record<ResumenColaborador["expediente"][number]["codigo"], { texto: string; seccion: string }> = {
  contacto: { texto: "Datos de contacto", seccion: "datos" },
  emergencia: { texto: "Contacto de emergencia", seccion: "familia" },
  formacion: { texto: "Formación académica", seccion: "hoja" },
  contrato: { texto: "Contrato vigente", seccion: "contratos" },
  documentos: { texto: "Documentos", seccion: "documentos" },
  eps: { texto: "EPS", seccion: "afiliaciones" },
  arl: { texto: "ARL", seccion: "afiliaciones" },
  autorizacion: { texto: "Autorización de datos", seccion: "habeas" },
};

function AvanceExpediente({ pasos }: { pasos: ResumenColaborador["expediente"] }) {
  const listos = pasos.filter((p) => p.completo).length;
  const faltan = pasos.filter((p) => !p.completo);
  return (
    <Tarjeta className="flex items-center gap-4 p-4 lg:w-80">
      <span className="text-marca-700"><Anillo valor={listos} total={pasos.length} texto={`${listos}/${pasos.length}`} etiqueta={`Expediente: ${listos} de ${pasos.length} partes completas`} /></span>
      <div className="min-w-0">
        <h2 className="text-sm font-semibold">{faltan.length ? "Falta en el expediente" : "Expediente completo"}</h2>
        {faltan.length > 0 && (
          <ul className="mt-1 flex flex-wrap gap-x-3 text-sm">
            {faltan.map((p) => <li key={p.codigo}><Link to={`?seccion=${PASOS[p.codigo].seccion}`} replace className="inline-block py-0.5 text-marca-700 hover:underline">{PASOS[p.codigo].texto}</Link></li>)}
          </ul>
        )}
      </div>
    </Tarjeta>
  );
}

const ICONOS: Record<EventoLinea["categoria"], ComponentType<{ className?: string }>> = {
  contrato: BriefcaseRegular,
  tiempo: CalendarClockRegular,
  formacion: HatGraduationRegular,
  desempeno: TargetArrowRegular,
  documento: DocumentRegular,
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
        <p className="text-sm text-slate-500">Sin hechos</p>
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
                <p className="text-xs text-slate-500">{fecha(e.fecha)}</p>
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

function TarjetaPersona({ p, jefe, resaltada, alAbrir }: { p: Persona; jefe?: Persona; resaltada?: boolean; alAbrir: () => void }) {
  return (
    <Tarjeta id={`persona-${p.id}`} className={cn("relative flex gap-3 p-4 transition-shadow hover:shadow-[var(--shadow8)]", resaltada && "ring-2 ring-marca-500")}>
      <Iniciales nombre={p.nombre} />
      <div className="min-w-0 text-sm">
        {/* El botón cubre la tarjeta; el correo queda por encima. */}
        <button type="button" onClick={alAbrir} aria-haspopup="dialog" className="block max-w-full truncate text-left font-medium after:absolute after:inset-0 after:rounded-lg">{p.nombre}</button>
        <p className="truncate text-slate-600">{p.cargo}</p>
        <p className="truncate text-xs text-slate-500">{[p.area, p.sede].filter(Boolean).join(" · ")}</p>
        {jefe && <p className="truncate text-xs text-slate-500">Reporta a {jefe.nombre}</p>}
        {p.email_corporativo && (
          <a href={`mailto:${p.email_corporativo}`} className="relative z-[1] mt-1 inline-flex max-w-full items-center gap-1 truncate text-xs text-marca-700 hover:underline">
            <MailRegular className="size-3.5 shrink-0" /> {p.email_corporativo}
          </a>
        )}
      </div>
    </Tarjeta>
  );
}

function conJefe(id: string | null, porId: Map<string, Persona>) {
  const p = id ? porId.get(id) : undefined;
  return p && { ...p, jefe: p.jefe_id ? porId.get(p.jefe_id)?.nombre : undefined };
}

export function Directorio() {
  const personas = useDirectorio();
  const [parametros, setParametros] = useSearchParams();
  const resaltada = parametros.get("persona");
  const elegir = (id: string | null) => setParametros(id ? { persona: id } : {});
  const [texto, setTexto] = useState("");
  const [area, setArea] = useState("");
  const porId = useMemo(() => new Map((personas.data ?? []).map((p) => [p.id, p])), [personas.data]);
  const areas = useMemo(() => [...new Map((personas.data ?? []).filter((p) => p.area_id).map((p) => [p.area_id!, p.area!])).entries()].sort((a, b) => a[1].localeCompare(b[1])), [personas.data]);
  useEffect(() => {
    if (resaltada && personas.data) document.getElementById(`persona-${resaltada}`)?.scrollIntoView({ block: "nearest" });
  }, [resaltada, personas.data]);
  const t = texto.trim().toLowerCase();
  const lista = (personas.data ?? []).filter(
    (p) => (!area || p.area_id === area) && (!t || [p.nombre, p.cargo, p.area, p.sede].some((x) => x?.toLowerCase().includes(t))),
  );
  return (
    <>
      <EncabezadoPagina
        titulo="Directorio"
        acciones={<BotonEnlace a="/organigrama" variante="secundario"><OrganizationRegular /> Ver organigrama</BotonEnlace>}
      />
      <div className="mb-4 flex flex-wrap gap-2">
        <div className="relative min-w-60 flex-1">
          <Entrada antes={<SearchRegular className="size-4 text-slate-500" />} placeholder="Nombre, cargo, área o sede" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar en el directorio" />
        </div>
        <Seleccion className="w-56!" value={area} onChange={(e) => setArea(e.target.value)} aria-label="Área">
          <option value="">Todas las áreas</option>
          {areas.map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
        </Seleccion>
      </div>
      {personas.isLoading ? <Cargando /> : personas.error ? <AlertaError error={personas.error} /> : (
        <>
          <p className="mb-2 text-xs text-slate-500">{lista.length} {lista.length === 1 ? "persona" : "personas"}</p>
          {!lista.length && <Tarjeta><Vacio ilustracion={texto || area ? "lupa" : "personas"} accion={(texto || area) && <Boton tamano="sm" variante="secundario" onClick={() => { setTexto(""); setArea(""); }}>Limpiar filtros</Boton>}>{texto || area ? "Sin resultados" : "Sin personas"}</Vacio></Tarjeta>}
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {lista.map((p) => <TarjetaPersona key={p.id} p={p} jefe={p.jefe_id ? porId.get(p.jefe_id) : undefined} resaltada={p.id === resaltada} alAbrir={() => elegir(p.id)} />)}
          </div>
        </>
      )}
      <PanelPersona id={resaltada} persona={conJefe(resaltada, porId)} rutaPersona={(id) => `/directorio?persona=${id}`} alCerrar={() => elegir(null)} />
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
            {abierto ? <ChevronDownRegular className="size-4" /> : <ChevronRightRegular className="size-4" />}
          </button>
        ) : <span className="w-5" />}
        <Link to={`/directorio?persona=${p.id}`} className="flex min-w-0 items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 hover:border-marca-400">
          <Iniciales nombre={p.nombre} tamano={28} />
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
        ayuda="Se arma con el jefe inmediato de cada contrato vigente."
        acciones={<Boton type="button" variante="secundario" onClick={todos}>Expandir todo</Boton>}
      />
      {personas.isLoading ? <Cargando /> : personas.error ? <AlertaError error={personas.error} /> : (
        <div className="space-y-4">
          <Tarjeta className="overflow-x-auto p-4">
            {conEquipo.length ? (
              <ul>{conEquipo.map((r) => <Nodo key={r.id} p={r} hijos={hijos} nivel={0} abiertos={actuales} alternar={alternar} />)}</ul>
            ) : <Vacio ilustracion="personas">Sin jefes registrados</Vacio>}
          </Tarjeta>
          {sueltos.length > 0 && (
            <Tarjeta className="p-4">
              <p className="mb-2 flex items-center gap-1.5 text-sm font-medium"><PersonRegular className="size-4" /> Sin jefe ({sueltos.length})</p>
              <div className="flex flex-wrap gap-2">
                {sueltos.map((p) => (
                  <Link key={p.id} to={`/directorio?persona=${p.id}`} className="rounded-md border border-slate-200 px-2.5 py-1 text-sm hover:border-marca-400">
                    {p.nombre} <span className="text-xs text-slate-500">· {p.cargo}</span>
                  </Link>
                ))}
              </div>
            </Tarjeta>
          )}
        </div>
      )}
    </>
  );
}
