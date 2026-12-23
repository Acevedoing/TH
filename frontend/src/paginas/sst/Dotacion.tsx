import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, DeleteRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { CeldaPersona } from "@/components/Iniciales";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, Boton, Campo, Casilla, Dialogo, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { contar, cop, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { ElementoSst, EntregaElemento, FilaMatrizSst, PeriodoDotacion } from "@/lib/tipos";

const INVALIDAR = [["dotacion"], ["entregas-sst"]];
type Fila = PeriodoDotacion["filas"][number];

function EntregarDotacion({ fila, periodo, alCerrar }: { fila: Fila; periodo: PeriodoDotacion; alCerrar: () => void }) {
  const qc = useQueryClient();
  const [tallas, setTallas] = useState<Record<string, string>>({});
  const [dia, setDia] = useState(hoyISO());
  const [error, setError] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);
  const faltaTalla = fila.elementos.some((e) => e.requiere_talla && !tallas[e.elemento_id]);
  const entregar = async () => {
    setEnviando(true);
    setError(null);
    try {
      for (const e of fila.elementos) {
        await api("/sst/entregas", {
          method: "POST",
          body: { colaborador_id: fila.colaborador_id, elemento_id: e.elemento_id, cantidad: e.cantidad, talla: tallas[e.elemento_id] || null, fecha: dia, motivo: "dotacion_ley", dotacion_anio: periodo.anio, dotacion_numero: periodo.numero },
        });
      }
      await Promise.all(INVALIDAR.map((queryKey) => qc.invalidateQueries({ queryKey })));
      alCerrar();
    } catch (e) {
      setError(e);
    } finally {
      setEnviando(false);
    }
  };
  return (
    <div className="space-y-3">
      <Campo etiqueta="Fecha de entrega"><Entrada type="date" value={dia} max={hoyISO()} onChange={(e) => setDia(e.target.value)} /></Campo>
      <ul className="divide-y divide-slate-100 rounded-md border border-slate-200">
        {fila.elementos.map((e) => (
          <li key={e.elemento_id} className="flex items-center gap-3 px-3 py-2 text-sm">
            <span className="flex-1">{e.cantidad} × {e.nombre}</span>
            {e.requiere_talla && <Entrada className="w-24!" placeholder="Talla" value={tallas[e.elemento_id] ?? ""} onChange={(x) => setTallas({ ...tallas, [e.elemento_id]: x.target.value })} aria-label={`Talla de ${e.nombre}`} />}
          </li>
        ))}
      </ul>
      <AlertaError error={error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={faltaTalla} cargando={enviando} onClick={entregar}>Registrar entrega</Boton>
      </PieFormulario>
    </div>
  );
}

function Periodo() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const anioActual = new Date().getFullYear();
  const [anio, setAnio] = useState(anioActual);
  const [numero, setNumero] = useState(() => {
    const hoy = hoyISO().slice(5);
    return hoy <= "04-30" ? 1 : hoy <= "08-31" ? 2 : 3;
  });
  const [entregando, setEntregando] = useState<Fila | null>(null);
  const periodo = useQuery({
    queryKey: ["dotacion", empresa?.id, anio, numero],
    queryFn: () => api<PeriodoDotacion>("/sst/dotacion", { query: { empresa_id: empresa?.id, anio, numero } }),
    enabled: !!empresa,
  });
  const p = periodo.data;
  return (
    <Tarjeta>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold">Dotación de ley</h2>
          {p && <p className="text-xs text-slate-500">Fecha límite {fecha(p.fecha_limite)} · tope {cop(p.tope_salarial)} · {p.entregados} de {p.elegibles} entregadas</p>}
        </div>
        <Seleccion className="w-24! sm:ml-auto!" value={anio} onChange={(e) => setAnio(Number(e.target.value))} aria-label="Año">
          {[anioActual + 1, anioActual, anioActual - 1].map((a) => <option key={a} value={a}>{a}</option>)}
        </Seleccion>
        <Seleccion className="w-full! sm:w-56!" value={numero} onChange={(e) => setNumero(Number(e.target.value))} aria-label="Entrega">
          {(p?.fechas ?? [`${anio}-04-30`, `${anio}-08-31`, `${anio}-12-20`]).map((f, i) => <option key={f} value={i + 1}>Entrega {i + 1} · {fecha(f)}</option>)}
        </Seleccion>
      </div>
      <AlertaError error={periodo.error} />
      {p && <p className="border-b border-slate-100 bg-slate-50 px-4 py-2 text-xs text-slate-600">{p.norma}.</p>}
      <Tabla
        filas={p?.filas}
        cargando={periodo.isLoading}
        clave={(f) => f.colaborador_id}
        vacio="Sin contratos vigentes" ilustracion="personas"
        columnas={[
          { titulo: "Colaborador", celda: (f) => <CeldaPersona nombre={f.colaborador_nombre} detalle={`${f.cargo_nombre} · ingreso ${fecha(f.ingreso)}`} /> },
          { titulo: "Derecho", celda: (f) => <><Insignia tono={f.elegible ? "exito" : "neutro"}>{f.elegible ? "Sí" : "No"}</Insignia><p className="mt-0.5 text-xs text-slate-500">{f.motivo}</p></> },
          { titulo: "Elementos del cargo", celda: (f) => f.elementos.length ? <span className="text-xs">{f.elementos.map((e) => `${e.cantidad} × ${e.nombre}`).join(", ")}</span> : <span className="text-xs text-amber-700">Sin matriz</span> },
          {
            titulo: "Entrega",
            celda: (f) => f.entregado
              ? <Insignia tono="exito">Entregada {fecha(f.fecha_entrega)}</Insignia>
              : f.elegible && f.elementos.length > 0 && puede("sst:gestionar", "empresa") && <Boton tamano="sm" onClick={() => setEntregando(f)}>Entregar</Boton>,
          },
        ]}
      />
      <Dialogo abierto={!!entregando} alCambiar={() => setEntregando(null)} titulo={`Dotación — ${entregando?.colaborador_nombre ?? ""}`} descripcion={p ? `Entrega ${p.numero} de ${p.anio}` : undefined}>
        {entregando && p && <EntregarDotacion fila={entregando} periodo={p} alCerrar={() => setEntregando(null)} />}
      </Dialogo>
    </Tarjeta>
  );
}

function NuevoElemento({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const [f, setF] = useState({ tipo: "dotacion", nombre: "", requiere_talla: false, vida_util_dias: "", norma_tecnica: "" });
  const crear = useAccion(
    () => api("/sst/elementos", { method: "POST", body: { ...f, empresa_id: empresa?.id, vida_util_dias: f.vida_util_dias ? Number(f.vida_util_dias) : null, norma_tecnica: f.norma_tecnica || null } }),
    { exito: "Elemento creado", invalidar: [["elementos-sst"]] },
  );
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Tipo"><Seleccion value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })}><option value="dotacion">Dotación (calzado y vestido)</option><option value="epp">Elemento de protección personal</option></Seleccion></Campo>
      <Campo etiqueta="Nombre"><Entrada value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} placeholder="Botas de seguridad" /></Campo>
      <Campo etiqueta="Vida útil (días)" ayuda="Para calcular la próxima reposición"><Entrada type="number" min={1} value={f.vida_util_dias} onChange={(e) => setF({ ...f, vida_util_dias: e.target.value })} /></Campo>
      <Campo etiqueta="Norma técnica"><Entrada value={f.norma_tecnica} onChange={(e) => setF({ ...f, norma_tecnica: e.target.value })} placeholder="NTC 2396" /></Campo>
      <Casilla etiqueta="Requiere talla" checked={f.requiere_talla} onChange={(e) => setF({ ...f, requiere_talla: e.target.checked })} />
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={f.nombre.length < 2} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Crear</Boton></PieFormulario></div>
    </div>
  );
}

function Catalogo() {
  const { empresa } = useEmpresa();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const [nuevo, setNuevo] = useState(false);
  const [fila, setFila] = useState({ cargo_id: "", elemento_id: "", cantidad: 1 });
  const elementos = useQuery({ queryKey: ["elementos-sst", empresa?.id], queryFn: () => api<ElementoSst[]>("/sst/elementos", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const matriz = useQuery({ queryKey: ["matriz-sst", empresa?.id], queryFn: () => api<FilaMatrizSst[]>("/sst/matriz", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const agregar = useAccion(() => api("/sst/matriz", { method: "POST", body: fila }), { invalidar: [["matriz-sst"], ["dotacion"]] });
  const quitar = useAccion((id: string) => api(`/sst/matriz/${id}`, { method: "DELETE" }), { invalidar: [["matriz-sst"], ["dotacion"]] });
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Tarjeta>
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold">Elementos</h2>
          <Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Nuevo</Boton>
        </div>
        <Tabla
          filas={elementos.data}
          cargando={elementos.isLoading}
          clave={(e) => e.id}
          vacio="Sin elementos" ilustracion="escudo" accion={<Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}>Crear elemento</Boton>} compacto
          columnas={[
            { titulo: "Elemento", celda: (e) => <><p>{e.nombre}</p>{e.norma_tecnica && <p className="text-xs text-slate-500">{e.norma_tecnica}</p>}</> },
            { titulo: "Tipo", celda: (e) => <Insignia tono={e.tipo === "epp" ? "info" : "neutro"}>{e.tipo === "epp" ? "EPP" : "Dotación"}</Insignia> },
            { titulo: "Vida útil", celda: (e) => e.vida_util_dias ? contar(e.vida_util_dias, "día") : "—" },
          ]}
        />
      </Tarjeta>
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Matriz por cargo</h2>
        <div className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-end gap-2 border-b border-slate-100 p-3">
          <Seleccion value={fila.cargo_id} onChange={(e) => setFila({ ...fila, cargo_id: e.target.value })} aria-label="Cargo" className="col-span-2!"><option value="">Cargo…</option>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion>
          <Seleccion value={fila.elemento_id} onChange={(e) => setFila({ ...fila, elemento_id: e.target.value })} aria-label="Elemento" className="col-span-2!"><option value="">Elemento…</option>{elementos.data?.map((e) => <option key={e.id} value={e.id}>{e.nombre}</option>)}</Seleccion>
          <Entrada type="number" min={1} value={fila.cantidad} onChange={(e) => setFila({ ...fila, cantidad: Number(e.target.value) })} aria-label="Cantidad" />
          <Boton disabled={!fila.cargo_id || !fila.elemento_id} cargando={agregar.isPending} onClick={() => agregar.mutate(undefined)}>Agregar</Boton>
        </div>
        <AlertaError error={agregar.error ?? quitar.error} />
        <Tabla
          filas={matriz.data}
          cargando={matriz.isLoading}
          clave={(m) => m.id}
          vacio="Sin elementos" ilustracion="escudo" compacto
          columnas={[
            { titulo: "Cargo", celda: (m) => m.cargo_nombre },
            { titulo: "Elemento", celda: (m) => `${m.cantidad} × ${m.elemento_nombre}` },
            { titulo: "", celda: (m) => <Boton tamano="icono" variante="fantasma" onClick={() => quitar.mutate(m.id)} aria-label={`Quitar ${m.elemento_nombre} de ${m.cargo_nombre}`}><DeleteRegular className="size-4" /></Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo elemento" ancho="2xl"><NuevoElemento alCerrar={() => setNuevo(false)} /></Dialogo>
    </div>
  );
}

function EntregaEpp({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const elementos = useQuery({ queryKey: ["elementos-sst", empresa?.id], queryFn: () => api<ElementoSst[]>("/sst/elementos", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const [f, setF] = useState({ colaborador_id: "", elemento_id: "", cantidad: 1, talla: "", fecha: hoyISO(), motivo: "epp_inicial", observacion: "" });
  const elemento = elementos.data?.find((e) => e.id === f.elemento_id);
  const crear = useAccion(() => api("/sst/entregas", { method: "POST", body: { ...f, talla: f.talla || null, observacion: f.observacion || null } }), { exito: "Entrega registrada", invalidar: INVALIDAR });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Colaborador"><SelectorColaborador value={f.colaborador_id} onChange={(e) => setF({ ...f, colaborador_id: e.target.value })} /></Campo>
      <Campo etiqueta="Elemento"><Seleccion value={f.elemento_id} onChange={(e) => setF({ ...f, elemento_id: e.target.value })}><option value="">Seleccione…</option>{elementos.data?.map((e) => <option key={e.id} value={e.id}>{e.nombre}</option>)}</Seleccion></Campo>
      <Campo etiqueta="Motivo"><Seleccion value={f.motivo} onChange={(e) => setF({ ...f, motivo: e.target.value })}><option value="epp_inicial">Entrega inicial</option><option value="reposicion">Reposición</option></Seleccion></Campo>
      <Campo etiqueta="Fecha"><Entrada type="date" value={f.fecha} max={hoyISO()} onChange={(e) => setF({ ...f, fecha: e.target.value })} /></Campo>
      <Campo etiqueta="Cantidad"><Entrada type="number" min={1} value={f.cantidad} onChange={(e) => setF({ ...f, cantidad: Number(e.target.value) })} /></Campo>
      {elemento?.requiere_talla && <Campo etiqueta="Talla"><Entrada value={f.talla} onChange={(e) => setF({ ...f, talla: e.target.value })} /></Campo>}
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={!f.colaborador_id || !f.elemento_id} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton></PieFormulario></div>
    </div>
  );
}

function Entregas() {
  const { empresa } = useEmpresa();
  const [nueva, setNueva] = useState(false);
  const entregas = useQuery({ queryKey: ["entregas-sst", empresa?.id], queryFn: () => api<EntregaElemento[]>("/sst/entregas", { query: { empresa_id: empresa?.id } }), enabled: !!empresa });
  const MOTIVO = { dotacion_ley: "Dotación de ley", epp_inicial: "EPP inicial", reposicion: "Reposición" };
  return (
    <Tarjeta>
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <h2 className="text-sm font-semibold">Historial de entregas</h2>
        <Boton tamano="sm" onClick={() => setNueva(true)}><AddRegular className="size-4" /> Entregar EPP</Boton>
      </div>
      <Tabla
        filas={entregas.data}
        cargando={entregas.isLoading}
        clave={(e) => e.id}
        vacio="Sin entregas" ilustracion="escudo" accion={<Boton tamano="sm" variante="secundario" onClick={() => setNueva(true)}>Registrar entrega</Boton>}
        columnas={[
          { titulo: "Colaborador", celda: (e) => <CeldaPersona nombre={e.colaborador_nombre} /> },
          { titulo: "Fecha", celda: (e) => fecha(e.fecha) },
          { titulo: "Elemento", celda: (e) => `${e.cantidad} × ${e.elemento_nombre}${e.talla ? ` (talla ${e.talla})` : ""}` },
          { titulo: "Motivo", celda: (e) => <span className="text-xs">{MOTIVO[e.motivo]}{e.dotacion_numero && ` · entrega ${e.dotacion_numero}/${e.dotacion_anio}`}</span> },
          { titulo: "Reposición", celda: (e) => e.proxima_reposicion ? <span className={e.proxima_reposicion < hoyISO() ? "text-red-600" : undefined}>{fecha(e.proxima_reposicion)}{e.proxima_reposicion < hoyISO() && " · vencida"}</span> : "—" },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Entrega de elemento de protección" ancho="2xl"><EntregaEpp alCerrar={() => setNueva(false)} /></Dialogo>
    </Tarjeta>
  );
}

export function Dotacion() {
  return (
    <div className="space-y-4">
      <Periodo />
      <Catalogo />
      <Entregas />
    </div>
  );
}
