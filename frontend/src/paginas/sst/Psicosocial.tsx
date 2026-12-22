import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Dato, Dialogo, Entrada, Insignia, PieFormulario, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { contar, fecha, hoyISO, numero } from "@/lib/formato";
import type { NivelRiesgo, Psicosocial as Aplicacion } from "@/lib/tipos";
import { pedir } from "@/components/Dialogos";

const NIVELES: Record<NivelRiesgo, { texto: string; tono: "exito" | "neutro" | "aviso" | "peligro" }> = {
  sin_riesgo: { texto: "Sin riesgo", tono: "exito" },
  bajo: { texto: "Bajo", tono: "exito" },
  medio: { texto: "Medio", tono: "aviso" },
  alto: { texto: "Alto", tono: "peligro" },
  muy_alto: { texto: "Muy alto", tono: "peligro" },
};

const DOMINIOS = ["Liderazgo y relaciones sociales en el trabajo", "Control sobre el trabajo", "Demandas del trabajo", "Recompensas", "Factores extralaborales", "Estrés"];
const INVALIDAR = [["psicosocial"], ["alertas-sst"]];

function Nivel({ nivel }: { nivel: NivelRiesgo }) {
  return <Insignia tono={NIVELES[nivel].tono}>{NIVELES[nivel].texto}</Insignia>;
}

function NuevaAplicacion({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const [f, setF] = useState({ proveedor: "", psicologo: "", licencia_sst: "", fecha_aplicacion: hoyISO(), poblacion_objetivo: 0, evaluados: 0, nivel_riesgo_general: "medio" as NivelRiesgo, observaciones: "" });
  const crear = useAccion(
    () => api("/sst/psicosocial", { method: "POST", body: { ...f, empresa_id: empresa?.id, anio: Number(f.fecha_aplicacion.slice(0, 4)), observaciones: f.observaciones || null } }),
    { exito: "Aplicación registrada", invalidar: INVALIDAR },
  );
  return (
    <div className="space-y-3">
      <Aviso tono="info">La batería la aplica un psicólogo especialista con licencia en SST. Aquí solo se registran la cobertura y los resultados agregados; los resultados individuales son reserva del profesional.</Aviso>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Proveedor"><Entrada value={f.proveedor} onChange={(e) => setF({ ...f, proveedor: e.target.value })} /></Campo>
        <Campo etiqueta="Psicólogo"><Entrada value={f.psicologo} onChange={(e) => setF({ ...f, psicologo: e.target.value })} /></Campo>
        <Campo etiqueta="Licencia en SST"><Entrada value={f.licencia_sst} onChange={(e) => setF({ ...f, licencia_sst: e.target.value })} /></Campo>
        <Campo etiqueta="Fecha de aplicación"><Entrada type="date" value={f.fecha_aplicacion} onChange={(e) => setF({ ...f, fecha_aplicacion: e.target.value })} /></Campo>
        <Campo etiqueta="Población objetivo"><Entrada type="number" min={1} value={f.poblacion_objetivo || ""} onChange={(e) => setF({ ...f, poblacion_objetivo: Number(e.target.value) })} /></Campo>
        <Campo etiqueta="Evaluados"><Entrada type="number" min={0} value={f.evaluados || ""} onChange={(e) => setF({ ...f, evaluados: Number(e.target.value) })} /></Campo>
        <Campo etiqueta="Nivel de riesgo general" ayuda="Alto o muy alto: se repite en un año; si no, en dos.">
          <Seleccion value={f.nivel_riesgo_general} onChange={(e) => setF({ ...f, nivel_riesgo_general: e.target.value as NivelRiesgo })}>{Object.entries(NIVELES).map(([k, v]) => <option key={k} value={k}>{v.texto}</option>)}</Seleccion>
        </Campo>
      </div>
      <Campo etiqueta="Observaciones"><AreaTexto value={f.observaciones} onChange={(e) => setF({ ...f, observaciones: e.target.value })} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!f.proveedor || !f.psicologo || !f.licencia_sst || f.poblacion_objetivo < 1} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton>
      </PieFormulario>
    </div>
  );
}

function TarjetaAplicacion({ a }: { a: Aplicacion }) {
  const { empresa } = useEmpresa();
  const { areas } = useCatalogoOrganizacion(empresa?.id);
  const [res, setRes] = useState({ dominio: DOMINIOS[0], area_id: "", nivel_riesgo: "medio" as NivelRiesgo, n: 0 });
  const [act, setAct] = useState({ descripcion: "", responsable: "", fecha: hoyISO() });
  const agregarRes = useAccion(() => api(`/sst/psicosocial/${a.id}/resultados`, { method: "POST", body: { ...res, area_id: res.area_id || null } }), { invalidar: INVALIDAR });
  const agregarAct = useAccion(() => api(`/sst/psicosocial/${a.id}/actividades`, { method: "POST", body: act }), { invalidar: INVALIDAR });
  const cumplir = useAccion(async (id: string) => {
    const datos = await pedir({ titulo: "Actividad cumplida", campos: [{ nombre: "evidencia", etiqueta: "Evidencia", tipo: "area", ayuda: "Acta, lista de asistencia o informe." }] });
    if (!datos) return null;
    return api(`/sst/actividades/${id}`, { method: "PATCH", body: { estado: "cumplida", evidencia: datos.evidencia } });
  }, { invalidar: INVALIDAR });
  return (
    <Tarjeta className="p-4">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">Batería {a.anio} · {a.proveedor}</p>
          <p className="text-xs text-slate-500">{a.psicologo} · licencia {a.licencia_sst}</p>
        </div>
        <Nivel nivel={a.nivel_riesgo_general} />
      </div>
      <dl className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Dato titulo="Aplicada">{fecha(a.fecha_aplicacion)}</Dato>
        <Dato titulo="Cobertura">{a.cobertura_pct ? `${numero(a.cobertura_pct)} %` : "—"} <span className="text-xs text-slate-500">({a.evaluados} de {a.poblacion_objetivo})</span></Dato>
        <Dato titulo="Próxima aplicación">{fecha(a.proxima_aplicacion)}</Dato>
        <Dato titulo="Actividades">{a.actividades.filter((x) => x.estado === "cumplida").length} de {a.actividades.length} cumplidas</Dato>
      </dl>

      <h3 className="mb-1 text-sm font-semibold text-slate-800">Resultados por dominio</h3>
      <ul className="mb-2 divide-y divide-slate-100 text-sm">
        {a.resultados.map((r) => <li key={r.id} className="flex items-center justify-between gap-3 py-1.5"><span>{r.dominio}{r.area_nombre && <span className="text-xs text-slate-500"> · {r.area_nombre}</span>} <span className="text-xs text-slate-500">· {contar(r.n, "evaluado")}</span></span><Nivel nivel={r.nivel_riesgo} /></li>)}
        {!a.resultados.length && <li className="py-1.5 text-xs text-slate-500">Sin resultados registrados.</li>}
      </ul>
      <div className="mb-4 grid grid-cols-2 gap-2 lg:grid-cols-[minmax(0,1fr)_11rem_8rem_7rem_auto]">
        <Seleccion value={res.dominio} onChange={(e) => setRes({ ...res, dominio: e.target.value })} aria-label="Dominio" className="col-span-2! lg:col-span-1!">{DOMINIOS.map((d) => <option key={d}>{d}</option>)}</Seleccion>
        <Seleccion value={res.area_id} onChange={(e) => setRes({ ...res, area_id: e.target.value })} aria-label="Área"><option value="">Toda la empresa</option>{areas.map((x) => <option key={x.id} value={x.id}>{x.nombre}</option>)}</Seleccion>
        <Seleccion value={res.nivel_riesgo} onChange={(e) => setRes({ ...res, nivel_riesgo: e.target.value as NivelRiesgo })} aria-label="Nivel">{Object.entries(NIVELES).map(([k, v]) => <option key={k} value={k}>{v.texto}</option>)}</Seleccion>
        <Entrada type="number" min={1} placeholder="Evaluados" value={res.n || ""} onChange={(e) => setRes({ ...res, n: Number(e.target.value) })} aria-label="Número de evaluados" />
        <Boton variante="secundario" disabled={res.n < 1} cargando={agregarRes.isPending} onClick={() => agregarRes.mutate(undefined)}>Agregar</Boton>
      </div>
      <AlertaError error={agregarRes.error} />

      <h3 className="mb-1 text-sm font-semibold text-slate-800">Plan de intervención</h3>
      <ul className="mb-2 divide-y divide-slate-100 text-sm">
        {a.actividades.map((x) => (
          <li key={x.id} className="flex items-start justify-between gap-2 py-1.5">
            <div>
              <p>{x.descripcion}</p>
              <p className="text-xs text-slate-500">{x.responsable} · {fecha(x.fecha)}{x.evidencia && ` · evidencia: ${x.evidencia}`}</p>
            </div>
            {x.estado === "cumplida" ? <Insignia tono="exito">Cumplida</Insignia> : <Boton tamano="sm" variante="secundario" onClick={() => cumplir.mutate(x.id)}>Marcar cumplida</Boton>}
          </li>
        ))}
        {!a.actividades.length && <li className="py-1.5 text-xs text-slate-500">Sin actividades.</li>}
      </ul>
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-[minmax(0,1fr)_11rem_10rem_auto]">
        <Entrada placeholder="Actividad" value={act.descripcion} onChange={(e) => setAct({ ...act, descripcion: e.target.value })} aria-label="Actividad" className="col-span-2! lg:col-span-1!" />
        <Entrada placeholder="Responsable" value={act.responsable} onChange={(e) => setAct({ ...act, responsable: e.target.value })} aria-label="Responsable" />
        <Entrada type="date" value={act.fecha} onChange={(e) => setAct({ ...act, fecha: e.target.value })} aria-label="Fecha" />
        <Boton variante="secundario" disabled={act.descripcion.length < 3 || act.responsable.length < 2} cargando={agregarAct.isPending} onClick={() => agregarAct.mutate(undefined, { onSuccess: () => setAct({ ...act, descripcion: "" }) })}>Agregar</Boton>
      </div>
      <AlertaError error={agregarAct.error ?? cumplir.error} />
    </Tarjeta>
  );
}

export function Psicosocial() {
  const { empresa } = useEmpresa();
  const [nueva, setNueva] = useState(false);
  const lista = useQuery({ queryKey: ["psicosocial", empresa?.id], queryFn: () => api<Aplicacion[]>("/sst/psicosocial", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-3 md:flex-nowrap">
        <p className="text-sm text-slate-600">Seguimiento de la batería de riesgo psicosocial (Res. 2764 de 2022). Los resultados por área exigen al menos 5 evaluados.</p>
        <Boton className="shrink-0! md:ml-auto!" onClick={() => setNueva(true)}><AddRegular className="size-4" /> Registrar aplicación</Boton>
      </div>
      <div className="space-y-4">
        {lista.data?.map((a) => <TarjetaAplicacion key={a.id} a={a} />)}
        {lista.data?.length === 0 && <Tarjeta className="p-5 text-sm text-slate-600">Aún no hay aplicaciones registradas.</Tarjeta>}
      </div>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Aplicación de la batería psicosocial" ancho="3xl"><NuevaAplicacion alCerrar={() => setNueva(false)} /></Dialogo>
    </>
  );
}
