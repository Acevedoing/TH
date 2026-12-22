import { useQuery } from "@tanstack/react-query";
import { AddRegular, LockClosedRegular, RocketRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertaError, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { etiqueta, fecha, hoyISO } from "@/lib/formato";
import type { AplicacionEncuesta, Encuesta, Plantilla, TipoEncuesta } from "@/lib/tipos";

export const TIPOS: Record<TipoEncuesta, string> = {
  clima: "Clima organizacional",
  pulso: "Pulso",
  enps: "eNPS",
  onboarding_30: "Onboarding 30 días",
  onboarding_90: "Onboarding 90 días",
  retiro: "Entrevista de retiro",
  satisfaccion_evento: "Satisfacción de actividad",
  libre: "Libre",
};

const TIPO_PREGUNTA: Record<string, string> = {
  likert5: "Escala 1 a 5",
  enps: "0 a 10 (eNPS)",
  seleccion_unica: "Selección única",
  seleccion_multiple: "Selección múltiple",
  abierta: "Abierta",
};

function NuevaEncuesta({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const plantillas = useQuery({ queryKey: ["plantillas-encuesta"], queryFn: () => api<Record<string, Plantilla>>("/encuestas/plantillas") });
  const [clave, setClave] = useState<string>("clima");
  const [nombre, setNombre] = useState("");
  const p = plantillas.data?.[clave];
  const crear = useAccion(
    () => api("/encuestas", { method: "POST", body: { empresa_id: empresa?.id, nombre: nombre || p!.nombre, tipo: clave, anonima: p!.anonima, descripcion: p!.descripcion, preguntas: p!.preguntas } }),
    { exito: "Encuesta creada", invalidar: [["encuestas"]] },
  );
  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-2">
        {Object.entries(plantillas.data ?? {}).map(([k, v]) => (
          <button key={k} onClick={() => { setClave(k); setNombre(""); }} className={`rounded-md border p-3 text-left text-sm ${clave === k ? "border-marca-600 bg-marca-50" : "border-slate-200 hover:bg-slate-50"}`}>
            <p className="font-medium">{v.nombre}</p>
            <p className="text-xs text-slate-500">{v.preguntas.length} preguntas · {v.anonima ? "anónima" : "identificada"}</p>
          </button>
        ))}
      </div>
      {p && (
        <>
          <Campo etiqueta="Nombre"><Entrada placeholder={p.nombre} value={nombre} onChange={(e) => setNombre(e.target.value)} /></Campo>
          <ol className="max-h-56 list-decimal space-y-1 overflow-y-auto rounded-md border border-slate-200 p-3 pl-8 text-sm">
            {p.preguntas.map((q) => <li key={q.id}>{q.texto} <span className="text-xs text-slate-500">({TIPO_PREGUNTA[q.tipo]})</span></li>)}
          </ol>
          {p.anonima && <p className="flex items-center gap-1.5 text-xs text-slate-600"><LockClosedRegular className="size-3" /> Anónima: nadie, ni Talento Humano, puede ver quién respondió qué.</p>}
        </>
      )}
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!p} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Crear encuesta</Boton>
      </PieFormulario>
    </div>
  );
}

function Lanzar({ encuesta, alCerrar }: { encuesta: Encuesta; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { areas, sedes } = useCatalogoOrganizacion(empresa?.id);
  const [desde, setDesde] = useState(hoyISO());
  const [hasta, setHasta] = useState(hoyISO());
  const [areaIds, setAreaIds] = useState<string[]>([]);
  const [sedeIds, setSedeIds] = useState<string[]>([]);
  const lanzar = useAccion(() => api(`/encuestas/${encuesta.id}/aplicaciones`, { method: "POST", body: { desde, hasta, area_ids: areaIds, sede_ids: sedeIds } }), {
    exito: "Encuesta lanzada",
    invalidar: [["aplicaciones"]],
  });
  const marcar = (lista: string[], fijar: (v: string[]) => void, id: string, si: boolean) => fijar(si ? [...lista, id] : lista.filter((x) => x !== id));
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Abre"><Entrada type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></Campo>
        <Campo etiqueta="Cierra"><Entrada type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></Campo>
      </div>
      <p className="text-sm font-medium text-slate-700">Población <span className="font-normal text-slate-500">(sin selección: todos los colaboradores activos)</span></p>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1 rounded-md border border-slate-200 p-2"><p className="text-xs font-medium text-slate-500">Áreas</p>{areas.map((a) => <Casilla key={a.id} etiqueta={a.nombre} checked={areaIds.includes(a.id)} onChange={(e) => marcar(areaIds, setAreaIds, a.id, e.target.checked)} />)}</div>
        <div className="space-y-1 rounded-md border border-slate-200 p-2"><p className="text-xs font-medium text-slate-500">Sedes</p>{sedes.map((s) => <Casilla key={s.id} etiqueta={s.nombre} checked={sedeIds.includes(s.id)} onChange={(e) => marcar(sedeIds, setSedeIds, s.id, e.target.checked)} />)}</div>
      </div>
      {encuesta.anonima && <p className="text-xs text-slate-500">Para proteger el anonimato se exigen al menos 5 invitados, y ningún grupo con menos de 5 respuestas se muestra en los resultados.</p>}
      <AlertaError error={lanzar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton cargando={lanzar.isPending} onClick={() => lanzar.mutate(undefined, { onSuccess: alCerrar })}><RocketRegular /> Lanzar</Boton>
      </PieFormulario>
    </div>
  );
}

export function Encuestas() {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const [nueva, setNueva] = useState(false);
  const [lanzando, setLanzando] = useState<Encuesta | null>(null);
  const encuestas = useQuery({ queryKey: ["encuestas", empresa?.id], queryFn: () => api<Encuesta[]>("/encuestas", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const aplicaciones = useQuery({ queryKey: ["aplicaciones", empresa?.id], queryFn: () => api<AplicacionEncuesta[]>("/encuestas/aplicaciones", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });

  return (
    <>
      <EncabezadoPagina
        titulo="Encuestas y clima"
        descripcion="Las encuestas anónimas guardan quién participó y qué respondió por separado, sin forma de unirlos."
        acciones={<Boton onClick={() => setNueva(true)}><AddRegular /> Nueva encuesta</Boton>}
      />
      <Pestanas
        parametro="ver"
        pestanas={[
          {
            id: "aplicaciones",
            titulo: "Lanzamientos y resultados",
            contenido: (
              <Tarjeta>
                <Tabla
                  filas={aplicaciones.data}
                  cargando={aplicaciones.isLoading}
                  clave={(a) => a.id}
                  alSeleccionar={(a) => navegar(`/encuestas/aplicaciones/${a.id}`)}
                  vacio="Aún no se ha lanzado ninguna encuesta."
                  columnas={[
                    { titulo: "Encuesta", celda: (a) => (<><p className="font-medium">{a.encuesta_nombre}</p><p className="text-xs text-slate-500">{a.tipo ? TIPOS[a.tipo] : ""}</p></>) },
                    { titulo: "Periodo", celda: (a) => `${fecha(a.desde)} – ${fecha(a.hasta)}` },
                    { titulo: "Participación", celda: (a) => `${a.respondieron} / ${a.invitados} (${a.invitados ? Math.round((a.respondieron * 100) / a.invitados) : 0} %)` },
                    { titulo: "Privacidad", celda: (a) => (a.anonima ? <Insignia tono="info"><LockClosedRegular className="mr-1 size-3" />Anónima</Insignia> : <Insignia>Identificada</Insignia>) },
                    { titulo: "Estado", celda: (a) => a.estado === "abierta" && a.desde > hoyISO() ? <Insignia tono="info">Programada</Insignia> : <Insignia tono={a.estado === "abierta" ? "exito" : "neutro"}>{etiqueta(a.estado)}</Insignia> },
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "encuestas",
            titulo: "Encuestas",
            contenido: (
              <Tarjeta>
                <Tabla
                  filas={encuestas.data}
                  cargando={encuestas.isLoading}
                  clave={(e) => e.id}
                  vacio="Cree una encuesta desde una plantilla."
                  columnas={[
                    { titulo: "Encuesta", celda: (e) => <span className="font-medium">{e.nombre}</span> },
                    { titulo: "Tipo", celda: (e) => TIPOS[e.tipo] },
                    { titulo: "Preguntas", celda: (e) => e.preguntas.length },
                    { titulo: "Privacidad", celda: (e) => (e.anonima ? "Anónima" : "Identificada") },
                    { titulo: "", className: "text-right", celda: (e) => e.tipo !== "retiro" && <Boton tamano="sm" onClick={() => setLanzando(e)}><RocketRegular /> Lanzar</Boton> },
                  ]}
                />
                <p className="border-t border-slate-100 p-3 text-xs text-slate-500">La entrevista de retiro se envía a cada persona al registrar la terminación de su contrato.</p>
              </Tarjeta>
            ),
          },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Nueva encuesta desde plantilla" ancho="2xl">
        <NuevaEncuesta alCerrar={() => setNueva(false)} />
      </Dialogo>
      <Dialogo abierto={!!lanzando} alCambiar={() => setLanzando(null)} titulo={`Lanzar: ${lanzando?.nombre ?? ""}`}>
        {lanzando && <Lanzar encuesta={lanzando} alCerrar={() => setLanzando(null)} />}
      </Dialogo>
    </>
  );
}
