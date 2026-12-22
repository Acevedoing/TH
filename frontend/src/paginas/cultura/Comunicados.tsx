import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, CheckmarkCircleRegular, ChevronDownRegular, MegaphoneRegular, PeopleRegular, PinRegular } from "@fluentui/react-icons";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { confirmar } from "@/components/Dialogos";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, fechaHora } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Comunicado, PendienteLectura } from "@/lib/tipos";

const CATEGORIAS: Record<Comunicado["categoria"], { titulo: string; tono: "neutro" | "info" | "aviso" | "exito" | "peligro" }> = {
  general: { titulo: "General", tono: "neutro" },
  politica: { titulo: "Política", tono: "info" },
  sst: { titulo: "SST", tono: "aviso" },
  bienestar: { titulo: "Bienestar", tono: "exito" },
  urgente: { titulo: "Urgente", tono: "peligro" },
};

function ComunicadoLector({ c }: { c: Comunicado }) {
  const cliente = useQueryClient();
  const [abierto, setAbierto] = useState(!c.leido_at);
  const refrescar = () => Promise.all([cliente.invalidateQueries({ queryKey: ["comunicados-mios"] }), cliente.invalidateQueries({ queryKey: ["pendientes"] })]);
  const leer = useAccion(() => api(`/cultura/comunicados/${c.id}/leer`, { method: "POST" }), {});
  const confirmarLectura = useAccion(() => api(`/cultura/comunicados/${c.id}/confirmar`, { method: "POST" }), { exito: "Lectura confirmada" });
  // Abrir el comunicado (o verlo abierto al entrar) cuenta como leído.
  const marcado = useRef(false); // una sola marca de lectura por comunicado, aunque el efecto corra dos veces
  useEffect(() => {
    if (abierto && !c.leido_at && !marcado.current) {
      marcado.current = true;
      leer.mutate(undefined, { onSuccess: () => void refrescar() });
    }
  }, [abierto, c.leido_at]); // eslint-disable-line react-hooks/exhaustive-deps
  const alternar = () => setAbierto(!abierto);
  return (
    <Tarjeta className={cn("overflow-hidden", !c.leido_at && "border-marca-300")}>
      <button onClick={alternar} aria-expanded={abierto} className="flex w-full items-start gap-3 p-4 text-left hover:bg-slate-50">
        <MegaphoneRegular className={cn("mt-0.5 size-5 shrink-0", c.categoria === "urgente" ? "text-red-600" : "text-marca-700")} />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className={cn("text-sm", !c.leido_at ? "font-semibold" : "font-medium")}>{c.fijado && <PinRegular className="mr-1.5 inline size-3.5 align-text-bottom text-slate-500" aria-label="Fijado" />}{c.titulo}</span>
            <Insignia tono={CATEGORIAS[c.categoria].tono}>{CATEGORIAS[c.categoria].titulo}</Insignia>
            {!c.leido_at && <span className="size-2 rounded-full bg-marca-600" aria-label="Sin leer" />}
          </span>
          <span className="text-xs text-slate-500">Publicado el {fecha(c.publicado_el)}{c.vence_el ? ` · vigente hasta ${fecha(c.vence_el)}` : ""}</span>
        </span>
        <ChevronDownRegular className={cn("size-4 shrink-0 text-slate-400 transition-transform", abierto && "rotate-180")} />
      </button>
      {abierto && (
        <div className="border-t border-slate-100 px-4 pb-4 pt-3 sm:pl-12">
          <p className="whitespace-pre-line text-sm text-slate-700">{c.cuerpo}</p>
          {c.requiere_confirmacion && (
            <div className="mt-4 flex flex-wrap items-center gap-3 rounded-md bg-slate-50 p-3">
              {c.confirmado_at ? (
                <p className="flex items-center gap-1.5 text-sm text-emerald-700"><CheckmarkCircleRegular className="size-4" /> Confirmó la lectura el {fechaHora(c.confirmado_at)}</p>
              ) : (
                <>
                  <p className="flex-1 basis-60 text-sm text-slate-600">Este comunicado requiere que confirme que lo leyó y lo entendió.</p>
                  <Boton tamano="sm" cargando={confirmarLectura.isPending} onClick={() => confirmarLectura.mutate(undefined, { onSuccess: () => void refrescar() })}>Leí y entendí</Boton>
                </>
              )}
              <AlertaError error={confirmarLectura.error} />
            </div>
          )}
        </div>
      )}
    </Tarjeta>
  );
}

function MisComunicados() {
  const lista = useQuery({ queryKey: ["comunicados-mios"], queryFn: () => api<Comunicado[]>("/cultura/comunicados/mios") });
  if (lista.isLoading) return <Cargando />;
  if (lista.error) return <AlertaError error={lista.error} />;
  if (!lista.data!.length) return <Tarjeta className="p-6 text-center text-sm text-slate-500">No hay comunicados vigentes para usted.</Tarjeta>;
  return <div className="space-y-2">{lista.data!.map((c) => <ComunicadoLector key={c.id} c={c} />)}</div>;
}

function Publicar({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { areas, sedes } = useCatalogoOrganizacion(empresa?.id);
  const { register, handleSubmit } = useForm({ defaultValues: { titulo: "", cuerpo: "", categoria: "general", area_id: "", sede_id: "", requiere_confirmacion: false, vence_el: "", fijado: false } });
  const publicar = useAccion(
    (d: Record<string, unknown>) => api("/cultura/comunicados", { method: "POST", body: { ...d, empresa_id: empresa!.id, area_id: d.area_id || null, sede_id: d.sede_id || null, vence_el: d.vence_el || null } }),
    { exito: "Comunicado publicado", invalidar: [["comunicados"], ["comunicados-mios"]] },
  );
  return (
    <form className="space-y-3" onSubmit={handleSubmit((d) => publicar.mutate(d, { onSuccess: alCerrar }))}>
      <Campo etiqueta="Título"><Entrada required minLength={5} maxLength={200} {...register("titulo")} /></Campo>
      <Campo etiqueta="Mensaje"><AreaTexto required minLength={10} rows={7} {...register("cuerpo")} /></Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Categoría">
          <Seleccion {...register("categoria")}>{Object.entries(CATEGORIAS).map(([k, v]) => <option key={k} value={k}>{v.titulo}</option>)}</Seleccion>
        </Campo>
        <Campo etiqueta="Área"><Seleccion {...register("area_id")}><option value="">Todas</option>{areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Sede"><Seleccion {...register("sede_id")}><option value="">Todas</option>{sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}</Seleccion></Campo>
      </div>
      <Campo etiqueta="Vigente hasta (opcional)"><Entrada type="date" {...register("vence_el")} /></Campo>
      <Casilla etiqueta="Exigir confirmación de lectura («Leí y entendí»)" {...register("requiere_confirmacion")} />
      <Casilla etiqueta="Fijar arriba" {...register("fijado")} />
      <AlertaError error={publicar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={publicar.isPending}>Publicar</Boton>
      </PieFormulario>
    </form>
  );
}

function Pendientes({ id }: { id: string }) {
  const lista = useQuery({ queryKey: ["comunicado-pendientes", id], queryFn: () => api<PendienteLectura[]>(`/cultura/comunicados/${id}/pendientes`) });
  if (lista.isLoading) return <Cargando />;
  if (!lista.data?.length) return <p className="text-sm text-emerald-700">Todas las personas de la audiencia ya lo leyeron.</p>;
  return (
    <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto text-sm">
      {lista.data.map((p) => <li key={p.colaborador_id} className="flex justify-between py-1.5"><span>{p.nombre}</span><span className="text-xs text-slate-500">{p.leido ? "Leído, sin confirmar" : "Sin leer"}</span></li>)}
    </ul>
  );
}

function Gestion() {
  const { empresa } = useEmpresa();
  const { areas, sedes } = useCatalogoOrganizacion(empresa?.id);
  const [nuevo, setNuevo] = useState(false);
  const [detalle, setDetalle] = useState<Comunicado | null>(null);
  const lista = useQuery({ queryKey: ["comunicados", empresa?.id], queryFn: () => api<Comunicado[]>("/cultura/comunicados", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const retirar = useAccion((id: string) => api(`/cultura/comunicados/${id}`, { method: "DELETE" }), { exito: "Comunicado retirado", invalidar: [["comunicados"], ["comunicados-mios"]] });
  return (
    <>
      <div className="mb-3 flex justify-end"><Boton onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Nuevo comunicado</Boton></div>
      <Tarjeta>
        <Tabla
          filas={lista.data}
          cargando={lista.isLoading}
          clave={(c) => c.id}
          vacio="Aún no hay comunicados."
          columnas={[
            { titulo: "Comunicado", celda: (c) => <span><span className="font-medium">{c.titulo}</span><span className="block text-xs text-slate-500">{CATEGORIAS[c.categoria].titulo} · {fecha(c.publicado_el)}</span></span> },
            { titulo: "Audiencia", celda: (c) => [c.area_id && nombrePor(areas, c.area_id, "nombre"), c.sede_id && nombrePor(sedes, c.sede_id, "nombre")].filter(Boolean).join(" · ") || "Toda la empresa" },
            {
              titulo: "Lectura",
              celda: (c) => {
                const meta = c.requiere_confirmacion ? c.confirmados ?? 0 : c.leidos ?? 0;
                const pct = c.audiencia ? Math.round((meta * 100) / c.audiencia) : 0;
                return (
                  <button onClick={() => setDetalle(c)} type="button" className="w-44 text-left">
                    <span className="flex justify-between text-xs"><span>{meta} de {c.audiencia} {c.requiere_confirmacion ? "confirmaron" : "leyeron"}</span><span>{pct} %</span></span>
                    <span className="mt-1 block h-1.5 rounded bg-slate-100"><span className="block h-1.5 rounded bg-marca-600" style={{ width: `${pct}%` }} /></span>
                    <span className="mt-1 block text-xs text-marca-800 hover:underline">Ver quién falta</span>
                  </button>
                );
              },
            },
            { titulo: "", className: "text-right", celda: (c) => <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: `¿Retirar «${c.titulo}»?`, mensaje: "Dejará de verse; las lecturas registradas se conservan.", accion: "Retirar", peligro: true }).then((ok) => ok && retirar.mutate(c.id))}>Retirar</Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo comunicado" ancho="2xl">{nuevo && <Publicar alCerrar={() => setNuevo(false)} />}</Dialogo>
      <Dialogo abierto={!!detalle} alCambiar={(a) => !a && setDetalle(null)} titulo={detalle?.titulo ?? ""} descripcion="Personas de la audiencia que aún no lo leen o no lo confirman.">
        {detalle && <><p className="mb-3 flex items-center gap-1.5 text-xs text-slate-500"><PeopleRegular className="size-3.5" /> Audiencia: {detalle.audiencia} personas</p><Pendientes id={detalle.id} /></>}
      </Dialogo>
    </>
  );
}

export function Comunicados() {
  const { puede, me } = useSesion();
  const gestiona = puede("comunicados:gestionar", "empresa");
  return (
    <>
      <EncabezadoPagina titulo="Comunicados" descripcion="Noticias y políticas de la empresa. Algunas requieren que confirme la lectura." />
      {gestiona ? (
        <Pestanas parametro="ver" pestanas={[...(me?.colaborador_id ? [{ id: "mios", titulo: "Para mí", contenido: <MisComunicados /> }] : []), { id: "gestion", titulo: "Publicar y seguimiento", contenido: <Gestion /> }]} />
      ) : <MisComunicados />}
    </>
  );
}
