import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRegular, ArrowUploadRegular, BriefcaseRegular, CheckmarkCircleRegular, LocationRegular, SearchRegular } from "@fluentui/react-icons";
import { useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { LogoEccosis } from "@/components/Marca";
import { AreaTexto, Boton, Campo, Cargando, Casilla, Dialogo, Entrada, Seleccion, Tarjeta } from "@/components/ui";
import { fecha } from "@/lib/formato";
import type { EmpleoPublico } from "@/lib/tipos";

const BASE = "/api/v1/publico/empleos";

async function obtener<T>(ruta: string): Promise<T> {
  const r = await fetch(BASE + ruta);
  const cuerpo = await r.json().catch(() => null);
  if (!r.ok) throw new Error(cuerpo?.error?.mensaje ?? "No se pudo cargar la información");
  return cuerpo as T;
}

function Cabecera() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-4xl items-center gap-4 px-4 py-3">
        <LogoEccosis alto={32} />
        <Link to="/empleos" className="font-semibold">Trabaje con nosotros</Link>
      </div>
    </header>
  );
}

function Etiquetas({ e }: { e: EmpleoPublico }) {
  return (
    <p className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-600">
      {e.ciudad && <span className="inline-flex items-center gap-1"><LocationRegular className="size-3.5" />{e.ciudad}</span>}
      <span>{e.modalidad}</span>
      <span>{e.tipo_contrato}</span>
      {e.salario && <span className="font-medium text-slate-800">{e.salario}</span>}
    </p>
  );
}

export function Empleos() {
  const lista = useQuery({ queryKey: ["empleos"], queryFn: () => obtener<EmpleoPublico[]>("") });
  const [texto, setTexto] = useState("");
  const t = texto.trim().toLowerCase();
  const filtrados = (lista.data ?? []).filter((e) => !t || [e.titulo, e.cargo, e.area, e.ciudad, e.empresa].some((x) => x?.toLowerCase().includes(t)));
  return (
    <div className="min-h-screen bg-slate-50">
      <Cabecera />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <h1 className="text-2xl font-semibold">Vacantes abiertas</h1>
        <p className="mb-5 text-slate-600">Conozca las oportunidades disponibles y postúlese en línea.</p>
        <div className="relative mb-4">
          <Entrada antes={<SearchRegular className="size-4 text-slate-400" />} placeholder="Buscar por cargo, área o ciudad" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar vacantes" />
        </div>
        {lista.isLoading ? <Cargando /> : lista.error ? <p className="text-sm text-red-700">{(lista.error as Error).message}</p> : filtrados.length === 0 ? (
          <Tarjeta className="p-8 text-center text-slate-500">En este momento no hay vacantes abiertas{t ? " con esa búsqueda" : ""}.</Tarjeta>
        ) : (
          <ul className="space-y-3">
            {filtrados.map((e) => (
              <li key={e.codigo}>
                <Link to={`/empleos/${e.codigo}`} className="block rounded-lg border border-slate-200 bg-white p-4 transition hover:border-marca-400 hover:shadow-sm">
                  <p className="font-semibold text-slate-900">{e.titulo}</p>
                  <p className="mb-2 text-sm text-slate-600">{e.empresa}{e.area ? ` · ${e.area}` : ""}</p>
                  <Etiquetas e={e} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </main>
    </div>
  );
}

function Formulario({ e }: { e: EmpleoPublico }) {
  const archivo = useRef<HTMLInputElement>(null);
  const [verPolitica, setVerPolitica] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hecho, setHecho] = useState<string | null>(null);
  const [nombreArchivo, setNombreArchivo] = useState("");
  const politica = useQuery({ queryKey: ["politica-publica"], queryFn: () => obtener<{ numero_version: string; texto: string }>("/politica-datos"), retry: false });

  const enviar = async (ev: FormEvent<HTMLFormElement>) => {
    ev.preventDefault();
    setError(null);
    const datos = new FormData(ev.currentTarget);
    const hv = datos.get("hoja_vida") as File | null;
    if (!hv || !hv.size) return setError("Adjunte su hoja de vida en PDF");
    if (hv.size > 5 * 1024 * 1024) return setError("La hoja de vida supera 5 MB");
    datos.set("acepta_politica", datos.get("acepta_politica") ? "true" : "false");
    datos.set("acepta_futuras", datos.get("acepta_futuras") ? "true" : "false");
    setEnviando(true);
    try {
      const r = await fetch(`${BASE}/${e.codigo}/postular`, { method: "POST", body: datos });
      const cuerpo = await r.json().catch(() => null);
      if (!r.ok) {
        const detalle = Array.isArray(cuerpo?.detail) ? "Revise los datos: " + cuerpo.detail.map((d: { loc: string[] }) => d.loc.at(-1)).join(", ") : null;
        throw new Error(cuerpo?.error?.mensaje ?? detalle ?? "No se pudo enviar la postulación");
      }
      setHecho(cuerpo.mensaje);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  if (hecho) {
    return (
      <Tarjeta className="flex items-start gap-3 border-emerald-200 bg-emerald-50 p-5">
        <CheckmarkCircleRegular className="size-6 shrink-0 text-emerald-600" />
        <div><p className="font-semibold text-emerald-900">¡Postulación enviada!</p><p className="text-sm text-emerald-800">{hecho}</p></div>
      </Tarjeta>
    );
  }
  if (politica.error) return <Tarjeta className="p-5 text-sm text-slate-600">Esta empresa aún no recibe postulaciones en línea.</Tarjeta>;
  return (
    <Tarjeta className="p-5">
      <h2 className="mb-3 font-semibold">Postúlese</h2>
      <form className="space-y-3" onSubmit={(ev) => void enviar(ev)}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo etiqueta="Nombres"><Entrada name="nombres" required minLength={2} autoComplete="given-name" /></Campo>
          <Campo etiqueta="Apellidos"><Entrada name="apellidos" required minLength={2} autoComplete="family-name" /></Campo>
          <Campo etiqueta="Tipo de documento">
            <Seleccion name="tipo_documento" defaultValue="CC">
              <option value="CC">Cédula de ciudadanía</option><option value="CE">Cédula de extranjería</option><option value="PPT">Permiso por Protección Temporal</option><option value="PA">Pasaporte</option><option value="PEP">PEP</option>
            </Seleccion>
          </Campo>
          <Campo etiqueta="Número de documento"><Entrada name="numero_documento" required pattern="[A-Za-z0-9]{3,20}" /></Campo>
          <Campo etiqueta="Correo electrónico"><Entrada name="email" type="email" required autoComplete="email" /></Campo>
          <Campo etiqueta="Celular"><Entrada name="celular" required inputMode="tel" pattern="\+?\d{7,15}" autoComplete="tel" /></Campo>
          <Campo etiqueta="Ciudad de residencia"><Entrada name="ciudad" maxLength={80} /></Campo>
        </div>
        <Campo etiqueta="Cuéntenos por qué le interesa (opcional)"><AreaTexto name="presentacion" rows={3} maxLength={3000} /></Campo>
        <div>
          <p className="mb-1 text-sm font-medium text-slate-700">Hoja de vida (PDF, máximo 5 MB)</p>
          <input ref={archivo} name="hoja_vida" type="file" accept="application/pdf,.pdf" className="hidden" onChange={(ev) => setNombreArchivo(ev.target.files?.[0]?.name ?? "")} />
          <Boton type="button" variante="secundario" onClick={() => archivo.current?.click()}><ArrowUploadRegular className="size-4" /> {nombreArchivo || "Adjuntar PDF"}</Boton>
        </div>
        {/* Campo trampa: invisible para las personas, los robots lo llenan */}
        <input name="sitio_web" tabIndex={-1} autoComplete="off" className="absolute -left-[9999px]" aria-hidden />
        <div className="space-y-2 rounded-md bg-slate-50 p-3">
          <Casilla name="acepta_politica" required etiqueta="Autorizo el tratamiento de mis datos personales para este proceso de selección, según la política de tratamiento de datos." />
          <button type="button" className="ml-6 text-xs font-medium text-marca-700 hover:underline" onClick={() => setVerPolitica(true)}>Leer la política (versión {politica.data?.numero_version})</button>
          <Casilla name="acepta_futuras" etiqueta="También autorizo conservar mi hoja de vida para tenerme en cuenta en futuras vacantes (opcional)." />
        </div>
        {error && <p className="rounded-md bg-red-50 p-2 text-sm text-red-700" role="alert">{error}</p>}
        <Boton type="submit" cargando={enviando} className="w-full! sm:w-auto!">Enviar postulación</Boton>
      </form>
      <Dialogo abierto={verPolitica} alCambiar={setVerPolitica} titulo="Política de tratamiento de datos" ancho="2xl">
        <p className="max-h-[60vh] overflow-y-auto whitespace-pre-line text-sm text-slate-700">{politica.data?.texto}</p>
      </Dialogo>
    </Tarjeta>
  );
}

export function Empleo() {
  const { codigo = "" } = useParams();
  const e = useQuery({ queryKey: ["empleo", codigo], queryFn: () => obtener<EmpleoPublico>(`/${codigo}`), retry: false });
  return (
    <div className="min-h-screen bg-slate-50">
      <Cabecera />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <Link to="/empleos" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Todas las vacantes</Link>
        {e.isLoading ? <Cargando /> : e.error || !e.data ? (
          <Tarjeta className="p-8 text-center text-slate-600">{(e.error as Error)?.message ?? "Vacante no encontrada"}</Tarjeta>
        ) : (
          <div className="grid gap-5 lg:grid-cols-[1fr_22rem]">
            <div>
              <p className="mb-1 inline-flex items-center gap-1.5 text-sm text-slate-500"><BriefcaseRegular className="size-4" /> {e.data.empresa}</p>
              <h1 className="text-2xl font-semibold">{e.data.titulo}</h1>
              <div className="mb-5 mt-2"><Etiquetas e={e.data} /></div>
              <h2 className="mb-1 font-semibold">Descripción</h2>
              <p className="mb-4 whitespace-pre-line text-slate-700">{e.data.descripcion}</p>
              {e.data.requisitos && <><h2 className="mb-1 font-semibold">Requisitos</h2><p className="whitespace-pre-line text-slate-700">{e.data.requisitos}</p></>}
              <p className="mt-4 text-xs text-slate-500">Publicada el {fecha(e.data.publicada_el)}{e.data.cierra_el ? ` · recibe postulaciones hasta el ${fecha(e.data.cierra_el)}` : ""}</p>
            </div>
            <Formulario e={e.data} />
          </div>
        )}
      </main>
    </div>
  );
}
