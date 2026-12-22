import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRegular, ArrowUploadRegular, BriefcaseRegular, CheckmarkCircleRegular, LocationRegular, SearchRegular } from "@fluentui/react-icons";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { LogoEccosis } from "@/components/Marca";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Cargando, Casilla, Dialogo, Entrada, Seleccion, Tarjeta } from "@/components/ui";
import { contar, fecha } from "@/lib/formato";
import type { EmpleoPublico } from "@/lib/tipos";

const BASE = "/api/v1/publico/empleos";

async function obtener<T>(ruta: string): Promise<T> {
  const r = await fetch(BASE + ruta);
  const cuerpo = await r.json().catch(() => null);
  if (!r.ok) throw new Error(cuerpo?.error?.mensaje ?? "No se pudo cargar la información");
  return cuerpo as T;
}

/** Título de la pestaña del navegador mientras se ve el portal: lo leen personas de fuera de la empresa. */
function useTituloPestana(titulo: string) {
  useEffect(() => {
    const previo = document.title;
    document.title = titulo;
    return () => { document.title = previo; };
  }, [titulo]);
}

function Cabecera() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center gap-4 px-4 py-3">
        <LogoEccosis alto={32} />
        <Link to="/empleos" className="font-semibold">Trabaje con nosotros</Link>
      </div>
    </header>
  );
}

function Etiquetas({ e }: { e: EmpleoPublico }) {
  return (
    <p className="flex flex-wrap gap-x-3 gap-y-1 text-sm text-slate-600">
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
  useTituloPestana("Trabaje con nosotros");
  const t = texto.trim().toLowerCase();
  const filtrados = (lista.data ?? []).filter((e) => !t || [e.titulo, e.cargo, e.area, e.ciudad, e.empresa].some((x) => x?.toLowerCase().includes(t)));
  return (
    <div className="min-h-screen bg-slate-50">
      <Cabecera />
      <main className="mx-auto max-w-5xl px-4 py-6 sm:py-8">
        <h1 className="text-2xl">Vacantes abiertas</h1>
        <p className="mb-5 text-slate-600">Conozca las oportunidades disponibles y postúlese en línea.</p>
        <div className="relative mb-4">
          <Entrada antes={<SearchRegular className="size-4 text-slate-500" />} placeholder="Buscar por cargo, área o ciudad" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Buscar vacantes" />
        </div>
        {lista.isLoading ? <Cargando /> : lista.error ? <AlertaError error={lista.error} /> : filtrados.length === 0 ? (
          <Tarjeta className="p-8 text-center text-slate-500">En este momento no hay vacantes abiertas{t ? " con esa búsqueda" : ""}.</Tarjeta>
        ) : (
          <>
          <p className="mb-2 text-sm text-slate-600" role="status">{contar(filtrados.length, "vacante")}</p>
          <ul className="space-y-3">
            {filtrados.map((e) => (
              <li key={e.codigo}>
                <Link to={`/empleos/${e.codigo}`} className="block rounded-lg border border-slate-200 bg-white p-4 transition hover:border-marca-400 hover:shadow-sm">
                  <h2 className="font-semibold text-marca-800">{e.titulo}</h2>
                  <p className="mb-2 text-sm text-slate-600">{e.empresa}{e.area ? ` · ${e.area}` : ""}</p>
                  <Etiquetas e={e} />
                </Link>
              </li>
            ))}
          </ul>
          </>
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

  // La confirmación reemplaza el formulario: se enfoca para que quede a la vista y la lea el lector de pantalla.
  const confirmacion = useRef<HTMLDivElement>(null);
  useEffect(() => { if (hecho) confirmacion.current?.focus(); }, [hecho]);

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
      <div ref={confirmacion} tabIndex={-1} role="status" className="flex items-start gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-5 outline-none">
        <CheckmarkCircleRegular className="size-6 shrink-0 text-emerald-600" />
        <div><p className="font-semibold text-emerald-900">¡Postulación enviada!</p><p className="mt-1 text-sm text-emerald-900">{hecho}</p><p className="mt-3 text-sm"><Link to="/empleos" className="font-medium text-marca-700 hover:underline">Ver otras vacantes</Link></p></div>
      </div>
    );
  }
  if (politica.error) return <Aviso tono="info">Esta empresa aún no recibe postulaciones en línea.</Aviso>;
  return (
    <Tarjeta className="p-4 sm:p-5">
      <h2 className="font-semibold">Postúlese</h2>
      <p className="mb-3 text-sm text-slate-600">Los campos son obligatorios, salvo los marcados como opcionales.</p>
      <form className="space-y-3" onSubmit={(ev) => void enviar(ev)}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo etiqueta="Nombres"><Entrada name="nombres" required minLength={2} autoComplete="given-name" /></Campo>
          <Campo etiqueta="Apellidos"><Entrada name="apellidos" required minLength={2} autoComplete="family-name" /></Campo>
          <Campo etiqueta="Tipo de documento">
            <Seleccion name="tipo_documento" defaultValue="CC">
              <option value="CC">Cédula de ciudadanía</option><option value="CE">Cédula de extranjería</option><option value="PPT">Permiso por Protección Temporal</option><option value="PA">Pasaporte</option><option value="PEP">PEP</option>
            </Seleccion>
          </Campo>
          <Campo etiqueta="Número de documento" ayuda="Sin puntos ni espacios"><Entrada name="numero_documento" required pattern="[A-Za-z0-9]{3,20}" title="Solo letras y números, sin puntos ni espacios" /></Campo>
          <Campo etiqueta="Correo electrónico"><Entrada name="email" type="email" required autoComplete="email" /></Campo>
          <Campo etiqueta="Celular" ayuda="Solo números, sin espacios"><Entrada name="celular" required inputMode="tel" pattern="\+?\d{7,15}" title="Solo números, sin espacios; puede empezar por +" autoComplete="tel" /></Campo>
          <Campo etiqueta="Ciudad de residencia (opcional)" className="sm:col-span-2"><Entrada name="ciudad" maxLength={80} autoComplete="address-level2" /></Campo>
        </div>
        <Campo etiqueta="Cuéntenos por qué le interesa (opcional)"><AreaTexto name="presentacion" rows={3} maxLength={3000} /></Campo>
        <div>
          <p id="rotulo-hv" className="mb-1 text-sm font-medium text-slate-700">Hoja de vida (PDF, máximo 5 MB)</p>
          <input ref={archivo} name="hoja_vida" type="file" accept="application/pdf,.pdf" className="hidden" onChange={(ev) => setNombreArchivo(ev.target.files?.[0]?.name ?? "")} />
          <div className="flex flex-wrap items-center gap-2">
            <Boton type="button" variante="secundario" aria-describedby="rotulo-hv" onClick={() => archivo.current?.click()}><ArrowUploadRegular className="size-4" /> {nombreArchivo ? "Cambiar PDF" : "Adjuntar PDF"}</Boton>
            <span className="min-w-0 break-all text-sm text-slate-600" role="status">{nombreArchivo}</span>
          </div>
        </div>
        {/* Campo trampa: invisible para las personas, los robots lo llenan */}
        <input name="sitio_web" tabIndex={-1} autoComplete="off" className="absolute -left-[9999px]" aria-hidden />
        <div className="space-y-2 rounded-md bg-slate-50 p-3">
          <Casilla name="acepta_politica" required etiqueta="Autorizo el tratamiento de mis datos personales para este proceso de selección, según la política de tratamiento de datos." />
          <div className="pl-6"><Boton type="button" tamano="sm" variante="secundario" onClick={() => setVerPolitica(true)}>Leer la política (versión {politica.data?.numero_version})</Boton></div>
          <Casilla name="acepta_futuras" etiqueta="También autorizo conservar mi hoja de vida para tenerme en cuenta en futuras vacantes (opcional)." />
        </div>
        <AlertaError error={error && new Error(error)} />
        <Boton type="submit" cargando={enviando} className="w-full! sm:w-auto!">Enviar postulación</Boton>
      </form>
      <Dialogo abierto={verPolitica} alCambiar={setVerPolitica} titulo="Política de tratamiento de datos" ancho="2xl">
        <p className="whitespace-pre-line text-sm text-slate-700">{politica.data?.texto}</p>
      </Dialogo>
    </Tarjeta>
  );
}

export function Empleo() {
  const { codigo = "" } = useParams();
  const e = useQuery({ queryKey: ["empleo", codigo], queryFn: () => obtener<EmpleoPublico>(`/${codigo}`), retry: false });
  useTituloPestana(e.data ? `${e.data.titulo} — ${e.data.empresa}` : "Trabaje con nosotros");
  return (
    <div className="min-h-screen bg-slate-50">
      <Cabecera />
      <main className="mx-auto max-w-5xl px-4 py-6 sm:py-8">
        <Link to="/empleos" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Todas las vacantes</Link>
        {e.isLoading ? <Cargando /> : e.error || !e.data ? (
          <Tarjeta className="p-8 text-center text-slate-600">{(e.error as Error)?.message ?? "Vacante no encontrada"}</Tarjeta>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_27rem]">
            <div>
              <p className="mb-1 inline-flex items-center gap-1.5 text-sm text-slate-500"><BriefcaseRegular className="size-4" /> {e.data.empresa}</p>
              <h1 className="text-2xl">{e.data.titulo}</h1>
              <div className="mb-5 mt-2"><Etiquetas e={e.data} /></div>
              <Boton type="button" className="mb-5! w-full! lg:hidden!" onClick={() => document.getElementById("postulacion")?.scrollIntoView({ behavior: "smooth" })}>Ir al formulario de postulación</Boton>
              <h2 className="mb-1 font-semibold">Descripción</h2>
              <p className="mb-4 whitespace-pre-line text-slate-700">{e.data.descripcion}</p>
              {e.data.requisitos && <><h2 className="mb-1 font-semibold">Requisitos</h2><p className="whitespace-pre-line text-slate-700">{e.data.requisitos}</p></>}
              <p className="mt-4 text-sm text-slate-600">Publicada el {fecha(e.data.publicada_el)}{e.data.cierra_el ? ` · recibe postulaciones hasta el ${fecha(e.data.cierra_el)}` : ""}</p>
            </div>
            <div id="postulacion" className="scroll-mt-4"><Formulario e={e.data} /></div>
          </div>
        )}
      </main>
    </div>
  );
}
