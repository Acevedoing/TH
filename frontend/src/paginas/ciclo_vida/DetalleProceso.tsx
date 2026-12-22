import { Radio, RadioGroup } from "@fluentui/react-components";
import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowLeftRegular, BoxRegular, CheckmarkCircleRegular, CircleRegular, KeyRegular, SubtractCircleRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertaError, AreaTexto, Aviso, Boton, Cargando, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { cn, contar, cop, etiqueta, fecha, fechaHora, hoyISO } from "@/lib/formato";
import type { AreaResponsable, PazSalvo, ProcesoDetalle, TareaProceso, TipoActivo } from "@/lib/tipos";
import { AREAS, Avance, EstadoProcesoInsignia } from "./CicloVida";

/** La API nombra las áreas con su código («Paz y salvo sin firmar: ALMACEN»). */
const textoBloqueo = (texto: string) => texto.replace(/^(Paz y salvo [^:]+: )(\w+)$/, (_, antes: string, area: string) => antes + (AREAS[area as AreaResponsable] ?? area));

const INVALIDAR = [["proceso"], ["procesos"], ["paz-salvo-pendientes"]];

function Tarea({ t, abierto }: { t: TareaProceso; abierto: boolean }) {
  const [noAplica, setNoAplica] = useState(false);
  const [motivo, setMotivo] = useState("");
  const cambiar = useAccion((cuerpo: { estado: string; observacion?: string }) => api(`/ciclo-vida/tareas/${t.id}`, { method: "PATCH", body: cuerpo }), { invalidar: INVALIDAR });
  const vencida = t.estado === "pendiente" && t.vence_el < hoyISO();
  const Icono = t.estado === "completada" ? CheckmarkCircleRegular : t.estado === "no_aplica" ? SubtractCircleRegular : CircleRegular;
  return (
    <li className="flex items-start gap-3 px-4 py-2.5">
      <button
        disabled={!abierto || cambiar.isPending}
        onClick={() => cambiar.mutate({ estado: t.estado === "pendiente" ? "completada" : "pendiente" })}
        className="-m-2.5 grid size-11 shrink-0 place-items-center rounded-full disabled:cursor-not-allowed"
        aria-label={`${t.estado === "pendiente" ? "Marcar como hecha" : "Marcar como pendiente"}: ${t.nombre}`}
      >
        <Icono className={cn("size-5", t.estado === "completada" ? "text-emerald-600" : t.estado === "no_aplica" ? "text-slate-400" : "text-slate-400 hover:text-marca-600")} />
      </button>
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm", t.estado !== "pendiente" && "text-slate-500", t.estado === "no_aplica" && "line-through")}>
          {t.nombre} {!t.obligatoria && <span className="text-xs text-slate-500">(opcional)</span>}
        </p>
        <p className="text-xs text-slate-500">
          {AREAS[t.area_responsable]} · vence {fecha(t.vence_el)}
          {vencida && <Insignia tono="peligro" className="ml-2!">Vencida</Insignia>}
          {t.completada_por_nombre && <> · {t.estado === "no_aplica" ? "marcada no aplica" : "hecha"} por {t.completada_por_nombre} el {fechaHora(t.completada_at)}</>}
        </p>
        {t.observacion && <p className="mt-0.5 text-xs text-slate-600">“{t.observacion}”</p>}
        <AlertaError error={cambiar.error} />
      </div>
      {abierto && t.estado === "pendiente" && <Boton variante="fantasma" tamano="sm" onClick={() => setNoAplica(true)}>No aplica</Boton>}
      <Dialogo abierto={noAplica} alCambiar={setNoAplica} titulo="La tarea no aplica" descripcion={t.nombre}>
        <Campo etiqueta="Motivo" ayuda={t.obligatoria ? "Obligatorio: la tarea es requerida" : undefined}><AreaTexto value={motivo} onChange={(e) => setMotivo(e.target.value)} /></Campo>
        <PieFormulario>
          <Boton variante="secundario" onClick={() => setNoAplica(false)}>Cancelar</Boton>
          <Boton disabled={t.obligatoria && motivo.trim().length < 3} cargando={cambiar.isPending} onClick={() => cambiar.mutate({ estado: "no_aplica", observacion: motivo }, { onSuccess: () => setNoAplica(false) })}>Guardar</Boton>
        </PieFormulario>
      </Dialogo>
    </li>
  );
}

function FirmarPaz({ paz, alCerrar }: { paz: PazSalvo; alCerrar: () => void }) {
  const [conPendientes, setConPendientes] = useState(false);
  const [texto, setTexto] = useState("");
  const [descuento, setDescuento] = useState("");
  const firmar = useAccion(
    () => api(`/ciclo-vida/paz-salvo/${paz.id}/firmar`, {
      method: "POST",
      body: conPendientes
        ? { estado: "con_pendientes", pendientes: texto.split("\n").map((x) => x.trim()).filter(Boolean), valor_descuento: descuento || null }
        : { estado: "aprobado" },
    }),
    { exito: "Paz y salvo firmado", invalidar: INVALIDAR },
  );
  return (
    <div className="space-y-3">
      <RadioGroup aria-label="Resultado" value={conPendientes ? "pendientes" : "aprobado"} onChange={(_, d) => setConPendientes(d.value === "pendientes")}>
        <Radio value="aprobado" label="A paz y salvo: no debe nada a esta área" />
        <Radio value="pendientes" label="Con pendientes: falta devolver o resolver algo" />
      </RadioGroup>
      {conPendientes && (
        <>
          <Campo etiqueta="Pendientes" ayuda="Escriba uno por línea."><AreaTexto value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Falta devolver el carné" /></Campo>
          <Campo etiqueta="Valor estimado (opcional)" ayuda="Solo informativo: descontarlo de la liquidación exige autorización escrita del trabajador (CST art. 149).">
            <Entrada type="number" min={0} value={descuento} onChange={(e) => setDescuento(e.target.value)} />
          </Campo>
        </>
      )}
      <AlertaError error={firmar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={conPendientes && !texto.trim()} cargando={firmar.isPending} onClick={() => firmar.mutate(undefined, { onSuccess: alCerrar })}>Firmar</Boton>
      </PieFormulario>
    </div>
  );
}

export function TarjetaPazSalvo({ paz, abierto, mostrarColaborador }: { paz: PazSalvo; abierto: boolean; mostrarColaborador?: boolean }) {
  const [firmando, setFirmando] = useState(false);
  const tono = paz.estado === "aprobado" ? "exito" : paz.estado === "con_pendientes" ? "aviso" : "neutro";
  return (
    <Tarjeta className="p-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{mostrarColaborador ? paz.colaborador_nombre : AREAS[paz.area]}</p>
          {mostrarColaborador && <p className="text-xs text-slate-600">{AREAS[paz.area]}</p>}
        </div>
        <Insignia tono={tono}>{paz.estado === "aprobado" ? "A paz y salvo" : paz.estado === "con_pendientes" ? "Con pendientes" : "Pendiente"}</Insignia>
      </div>
      {paz.pendientes.length > 0 && <ul className="mt-2 list-disc pl-5 text-xs text-amber-900">{paz.pendientes.map((p) => <li key={p}>{p}</li>)}</ul>}
      {paz.valor_descuento && <p className="mt-1 text-xs text-slate-600">Valor estimado: {cop(paz.valor_descuento)}</p>}
      {paz.aprobador_nombre && <p className="mt-1 text-xs text-slate-500">Firmó {paz.aprobador_nombre} · {fechaHora(paz.firmado_at)}</p>}
      {abierto && paz.estado !== "aprobado" && <Boton className="mt-2!" tamano="sm" variante="secundario" onClick={() => setFirmando(true)}>Firmar</Boton>}
      <Dialogo abierto={firmando} alCambiar={setFirmando} titulo={`Paz y salvo de ${AREAS[paz.area]}`} descripcion={paz.colaborador_nombre ?? undefined}>
        <FirmarPaz paz={paz} alCerrar={() => setFirmando(false)} />
      </Dialogo>
    </Tarjeta>
  );
}

const TIPOS_ACTIVO: Record<TipoActivo, string> = { TI: "Equipo de cómputo", herramienta: "Herramienta", vehiculo: "Vehículo", llave: "Llave", tarjeta: "Tarjeta / carné", dotacion: "Dotación", otro: "Otro" };

const ESTADO_DEVOLUCION: Record<string, string> = { bueno: "En buen estado", danado: "Dañado", perdido: "Perdido" };

function NuevoActivo({ colaboradorId, alCerrar }: { colaboradorId: string; alCerrar: () => void }) {
  const [datos, setDatos] = useState({ tipo: "TI" as TipoActivo, descripcion: "", serial: "", entregado_el: hoyISO() });
  const crear = useAccion(() => api("/ciclo-vida/activos", { method: "POST", body: { ...datos, serial: datos.serial || null, colaborador_id: colaboradorId } }), { exito: "Activo asignado", invalidar: INVALIDAR });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Campo etiqueta="Tipo"><Seleccion value={datos.tipo} onChange={(e) => setDatos({ ...datos, tipo: e.target.value as TipoActivo })}>{Object.entries(TIPOS_ACTIVO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Seleccion></Campo>
      <Campo etiqueta="Entregado el"><Entrada type="date" value={datos.entregado_el} onChange={(e) => setDatos({ ...datos, entregado_el: e.target.value })} /></Campo>
      <Campo etiqueta="Descripción"><Entrada value={datos.descripcion} onChange={(e) => setDatos({ ...datos, descripcion: e.target.value })} placeholder="Portátil Lenovo" /></Campo>
      <Campo etiqueta="Serial"><Entrada value={datos.serial} onChange={(e) => setDatos({ ...datos, serial: e.target.value })} /></Campo>
      <div className="sm:col-span-2"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-2"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={datos.descripcion.length < 2} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Asignar</Boton></PieFormulario></div>
    </div>
  );
}

function NuevoAcceso({ colaboradorId, alCerrar }: { colaboradorId: string; alCerrar: () => void }) {
  const [datos, setDatos] = useState({ sistema: "", usuario: "", otorgado_el: hoyISO() });
  const crear = useAccion(() => api("/ciclo-vida/accesos", { method: "POST", body: { ...datos, usuario: datos.usuario || null, colaborador_id: colaboradorId } }), { exito: "Acceso registrado", invalidar: INVALIDAR });
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Campo etiqueta="Sistema"><Entrada value={datos.sistema} onChange={(e) => setDatos({ ...datos, sistema: e.target.value })} placeholder="Correo, ERP, VPN…" /></Campo>
      <Campo etiqueta="Usuario"><Entrada value={datos.usuario} onChange={(e) => setDatos({ ...datos, usuario: e.target.value })} /></Campo>
      <Campo etiqueta="Otorgado el"><Entrada type="date" value={datos.otorgado_el} onChange={(e) => setDatos({ ...datos, otorgado_el: e.target.value })} /></Campo>
      <div className="sm:col-span-3"><AlertaError error={crear.error} /></div>
      <div className="sm:col-span-3"><PieFormulario><Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton disabled={datos.sistema.length < 2} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: alCerrar })}>Registrar</Boton></PieFormulario></div>
    </div>
  );
}

export function DetalleProceso() {
  const { id = "" } = useParams();
  const [dialogo, setDialogo] = useState<"activo" | "acceso" | null>(null);
  const proceso = useQuery({ queryKey: ["proceso", id], queryFn: () => api<ProcesoDetalle>(`/ciclo-vida/procesos/${id}`) });
  const cerrar = useAccion(() => api(`/ciclo-vida/procesos/${id}/cerrar`, { method: "POST" }), { exito: "Proceso cerrado", invalidar: INVALIDAR });
  const devolver = useAccion((activoId: string) => api(`/ciclo-vida/activos/${activoId}/devolucion`, { method: "POST", body: { devuelto_el: hoyISO(), estado_devolucion: "bueno" } }), { exito: "Devolución registrada", invalidar: INVALIDAR });
  const bloquear = useAccion((accesoId: string) => api(`/ciclo-vida/accesos/${accesoId}/bloqueo`, { method: "POST", body: { bloqueado_el: hoyISO() } }), { exito: "Acceso bloqueado", invalidar: INVALIDAR });

  if (proceso.isLoading) return <Cargando />;
  if (!proceso.data) return <AlertaError error={proceso.error} />;
  const p = proceso.data;
  const abierto = p.estado === "abierto";
  const retiro = p.tipo === "offboarding";

  return (
    <>
      <Link to={retiro ? "/ciclo-vida?ver=offboarding" : "/ciclo-vida"} className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Ingresos y retiros</Link>
      <EncabezadoPagina
        titulo={`${retiro ? "Retiro" : "Ingreso"} de ${p.colaborador_nombre}`}
        descripcion={`${p.cargo_nombre ?? ""} · ${p.area_nombre ?? "sin área"} · contrato ${p.contrato_numero} · ${retiro ? "retiro" : "ingreso"} el ${fecha(p.fecha_evento)}${p.causal_retiro ? ` · ${etiqueta(p.causal_retiro)}` : ""}`}
        acciones={
          <>
            <EstadoProcesoInsignia estado={p.estado} />
            {abierto && <Boton cargando={cerrar.isPending} disabled={p.bloqueos.length > 0} onClick={() => cerrar.mutate(undefined)}>Cerrar proceso</Boton>}
          </>
        }
      />
      <AlertaError error={cerrar.error ?? devolver.error ?? bloquear.error} />
      {abierto && p.bloqueos.length > 0 && (
        <div className="mb-4">
          <Aviso>
            <details>
              <summary className="cursor-pointer font-medium">Falta para cerrar: {contar(p.bloqueos.length, "pendiente")}</summary>
              <ul className="mt-1 list-disc pl-5">{p.bloqueos.map((b) => <li key={b}>{textoBloqueo(b)}</li>)}</ul>
            </details>
          </Aviso>
        </div>
      )}
      {p.estado === "cerrado" && <div className="mb-4"><Aviso tono="exito">Proceso cerrado el {fecha(p.cerrado_el)}.</Aviso></div>}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <Tarjeta>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold">Lista de tareas</h2>
            <Avance valor={p.avance} />
          </div>
          <ul className="divide-y divide-slate-100">{p.tareas.map((t) => <Tarea key={t.id} t={t} abierto={abierto} />)}</ul>
        </Tarjeta>

        <div className="space-y-4">
          {retiro && (
            <section>
              <h2 className="mb-2 text-sm font-semibold">Paz y salvo</h2>
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-1">{p.paz_salvos.map((z) => <TarjetaPazSalvo key={z.id} paz={z} abierto={abierto} />)}</div>
            </section>
          )}
          <section>
            <h2 className="mb-2 text-sm font-semibold">Encuestas</h2>
            <Tarjeta className="divide-y divide-slate-100">
              {p.encuestas.length ? p.encuestas.map((e) => (
                <div key={e.aplicacion_id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
                  <div>
                    <Link to={`/encuestas/aplicaciones/${e.aplicacion_id}`} className="font-medium text-marca-800 hover:underline">{e.nombre}</Link>
                    <p className="text-xs text-slate-500">{fecha(e.desde)} – {fecha(e.hasta)}</p>
                  </div>
                  <Insignia tono={e.respondida ? "exito" : "neutro"}>{e.respondida ? "Respondida" : "Sin responder"}</Insignia>
                </div>
              )) : <p className="p-3 text-sm text-slate-500">Sin encuestas vinculadas.</p>}
            </Tarjeta>
          </section>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Tarjeta>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold"><BoxRegular className="size-4" /> Activos asignados</h2>
            {abierto && <Boton tamano="sm" variante="secundario" onClick={() => setDialogo("activo")}><AddRegular /> Asignar</Boton>}
          </div>
          <Tabla
            filas={p.activos}
            clave={(a) => a.id}
            vacio="Sin activos asignados."
            columnas={[
              { titulo: "Activo", celda: (a) => <><p>{a.descripcion}</p><p className="text-xs text-slate-500">{TIPOS_ACTIVO[a.tipo]}{a.serial && ` · ${a.serial}`}</p></> },
              { titulo: "Entregado", celda: (a) => fecha(a.entregado_el) },
              { titulo: "Devolución", celda: (a) => a.devuelto_el ? <span>{fecha(a.devuelto_el)} · {ESTADO_DEVOLUCION[a.estado_devolucion ?? ""] ?? etiqueta(a.estado_devolucion)}</span> : abierto && retiro ? <Boton tamano="sm" variante="secundario" aria-label={`Recibir hoy: ${a.descripcion}`} onClick={() => devolver.mutate(a.id)}>Recibir hoy</Boton> : <Insignia>En uso</Insignia> },
            ]}
          />
        </Tarjeta>
        <Tarjeta>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold"><KeyRegular className="size-4" /> Accesos a sistemas</h2>
            {abierto && <Boton tamano="sm" variante="secundario" onClick={() => setDialogo("acceso")}><AddRegular /> Registrar</Boton>}
          </div>
          <Tabla
            filas={p.accesos}
            clave={(a) => a.id}
            vacio="Sin accesos registrados."
            columnas={[
              { titulo: "Sistema", celda: (a) => <><p>{a.sistema}</p>{a.usuario && <p className="font-mono text-xs text-slate-500">{a.usuario}</p>}</> },
              { titulo: "Otorgado", celda: (a) => fecha(a.otorgado_el) },
              { titulo: "Bloqueo", celda: (a) => a.bloqueado_el ? fecha(a.bloqueado_el) : abierto && retiro ? <Boton tamano="sm" variante="peligro" aria-label={`Bloquear hoy: ${a.sistema}`} onClick={() => bloquear.mutate(a.id)}>Bloquear hoy</Boton> : <Insignia tono="exito">Activo</Insignia> },
            ]}
          />
        </Tarjeta>
      </div>

      <Dialogo abierto={dialogo === "activo"} alCambiar={() => setDialogo(null)} titulo="Asignar activo">
        <NuevoActivo colaboradorId={p.colaborador_id} alCerrar={() => setDialogo(null)} />
      </Dialogo>
      <Dialogo abierto={dialogo === "acceso"} alCambiar={() => setDialogo(null)} titulo="Registrar acceso" ancho="2xl">
        <NuevoAcceso colaboradorId={p.colaborador_id} alCerrar={() => setDialogo(null)} />
      </Dialogo>
    </>
  );
}
