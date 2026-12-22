import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, BalloonRegular, DeleteRegular, EyeOffRegular, GiftRegular, RibbonRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { confirmar, pedir } from "@/components/Dialogos";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Aplausos, Celebracion, Reconocimiento, ResumenReconocimientos, ValorEmpresa } from "@/lib/tipos";
import { Iniciales } from "@/components/Iniciales";
import { useDirectorio } from "../personas/Personas";

export function useValores() {
  const { empresa } = useEmpresa();
  return useQuery({ queryKey: ["valores", empresa?.id], queryFn: () => api<ValorEmpresa[]>("/cultura/valores", { query: { empresa_id: empresa?.id } }) });
}

function Reconocer() {
  const { me } = useSesion();
  const personas = useDirectorio();
  const valores = useValores();
  const [para, setPara] = useState("");
  const [valor, setValor] = useState("");
  const [mensaje, setMensaje] = useState("");
  const enviar = useAccion(
    () => api<Reconocimiento>("/cultura/reconocimientos", { method: "POST", body: { para_id: para, valor_id: valor || null, mensaje } }),
    { exito: "¡Reconocimiento publicado!", invalidar: [["reconocimientos"]] },
  );
  const companeros = (personas.data ?? []).filter((p) => p.id !== me?.colaborador_id);
  return (
    <Tarjeta className="p-5">
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><GiftRegular className="size-4 text-marca-700" /> Reconozca a un compañero</h2>
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          enviar.mutate(undefined, { onSuccess: () => { setMensaje(""); setPara(""); setValor(""); } });
        }}
      >
        <Campo etiqueta="¿A quién?">
          <Seleccion required value={para} onChange={(e) => setPara(e.target.value)}>
            <option value="">Seleccione…</option>
            {companeros.map((p) => <option key={p.id} value={p.id}>{p.nombre}{p.cargo ? ` — ${p.cargo}` : ""}</option>)}
          </Seleccion>
        </Campo>
        {(valores.data?.length ?? 0) > 0 && (
          <div>
            <p className="mb-1.5 text-sm font-medium text-slate-700">Valor que representa</p>
            <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Valor de la empresa">
              {valores.data!.map((v) => (
                <button
                  type="button"
                  key={v.id}
                  role="radio"
                  aria-checked={valor === v.id}
                  title={v.descripcion ?? undefined}
                  onClick={() => setValor(valor === v.id ? "" : v.id)}
                  className={cn("rounded-full border px-3 py-1.5 text-xs", valor === v.id ? "border-marca-600 bg-marca-50 font-medium text-marca-800" : "border-slate-200 text-slate-600 hover:bg-slate-50")}
                >
                  {v.nombre}
                </button>
              ))}
            </div>
          </div>
        )}
        <Campo etiqueta="Mensaje" ayuda="Cuente qué hizo y por qué importa. Será visible para toda la empresa.">
          <AreaTexto required minLength={10} maxLength={1000} rows={3} value={mensaje} onChange={(e) => setMensaje(e.target.value)} />
        </Campo>
        <AlertaError error={enviar.error} />
        <div className="flex justify-end"><Boton type="submit" cargando={enviar.isPending}><RibbonRegular className="size-4" /> Reconocer</Boton></div>
      </form>
    </Tarjeta>
  );
}

function TarjetaReconocimiento({ r, moderar }: { r: Reconocimiento; moderar: boolean }) {
  const cliente = useQueryClient();
  const aplaudir = useAccion(() => api<Aplausos>(`/cultura/reconocimientos/${r.id}/aplauso`, { method: "POST" }), { invalidar: [["reconocimientos"]] });
  const ocultar = async () => {
    const d = await pedir({ titulo: "Ocultar reconocimiento", mensaje: "Dejará de verse en el muro. Quedará registrado el motivo.", campos: [{ nombre: "motivo", etiqueta: "Motivo", tipo: "area", requerido: true, min: 5 }], accion: "Ocultar" });
    if (!d) return;
    await api(`/cultura/reconocimientos/${r.id}/ocultar`, { method: "POST", body: { motivo: d.motivo } });
    await cliente.invalidateQueries({ queryKey: ["reconocimientos"] });
  };
  return (
    <Tarjeta className={cn("p-4", r.oculto && "opacity-60")}>
      <div className="flex items-start gap-3">
        <Iniciales nombre={r.para_nombre} />
        <div className="min-w-0 flex-1">
          <p className="text-sm"><span className="font-semibold">{r.de_nombre}</span> reconoció a <span className="font-semibold">{r.para_nombre}</span></p>
          <p className="text-xs text-slate-500">{fecha(r.fecha)}{r.valor && <Insignia tono="info" className="ml-2!">{r.valor}</Insignia>}{r.oculto && <Insignia tono="peligro" className="ml-1!">Oculto</Insignia>}</p>
          <p className="mt-2 whitespace-pre-line text-sm text-slate-700">{r.mensaje}</p>
          <div className="mt-3 flex items-center gap-2">
            <button
              onClick={() => aplaudir.mutate(undefined)}
              disabled={r.oculto || aplaudir.isPending}
              aria-pressed={r.aplaudido}
              className={cn("inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs", r.aplaudido ? "border-marca-600 bg-marca-50 text-marca-800" : "border-slate-200 text-slate-600 hover:bg-slate-50")}
            >
              <BalloonRegular className="size-3.5" /> {r.aplausos > 0 ? r.aplausos : ""} {r.aplaudido ? "Aplaudido" : "Aplaudir"}
            </button>
            {moderar && !r.oculto && (
              <button onClick={() => void ocultar()} className="ml-auto inline-flex items-center gap-1 text-xs text-slate-500 hover:text-red-700"><EyeOffRegular className="size-3.5" /> Ocultar</button>
            )}
          </div>
        </div>
      </div>
    </Tarjeta>
  );
}

function Muro() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const moderar = puede("cultura:gestionar", "empresa");
  const lista = useQuery({ queryKey: ["reconocimientos", empresa?.id], queryFn: () => api<Reconocimiento[]>("/cultura/reconocimientos", { query: { empresa_id: empresa?.id } }) });
  const fiestas = useQuery({ queryKey: ["celebraciones", empresa?.id], queryFn: () => api<Celebracion[]>("/cultura/celebraciones", { query: { empresa_id: empresa?.id } }) });
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-3">
        <Boton className="w-full! lg:hidden!" onClick={() => document.getElementById("reconocer")?.scrollIntoView({ behavior: "smooth" })}><RibbonRegular className="size-4" /> Reconocer a un compañero</Boton>
        {lista.isLoading ? <Cargando /> : lista.error ? <AlertaError error={lista.error} /> : lista.data!.length === 0 ? (
          <Tarjeta className="p-6 text-center text-sm text-slate-500">Aún no hay reconocimientos. ¡Sea el primero en reconocer a un compañero!</Tarjeta>
        ) : lista.data!.map((r) => <TarjetaReconocimiento key={r.id} r={r} moderar={moderar} />)}
      </div>
      <div className="space-y-4">
        <div id="reconocer" className="scroll-mt-16"><Reconocer /></div>
        <Tarjeta className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><BalloonRegular className="size-4 text-amber-600" /> Aniversarios del próximo mes</h2>
          {fiestas.data?.length ? (
            <ul className="space-y-2 text-sm">
              {fiestas.data.map((f) => (
                <li key={f.colaborador_id + f.fecha} className="flex items-center gap-2">
                  <Iniciales nombre={f.nombre} tamano={28} />
                  <span className="min-w-0 flex-1"><span className="block truncate font-medium">{f.nombre}</span><span className="text-xs text-slate-500">{f.anios} {f.anios === 1 ? "año" : "años"} · {fecha(f.fecha)}</span></span>
                </li>
              ))}
            </ul>
          ) : <p className="text-sm text-slate-500">No hay aniversarios laborales en los próximos 30 días.</p>}
          <p className="mt-3 text-xs text-slate-500">Los cumpleaños no se publican sin la autorización de cada persona.</p>
        </Tarjeta>
      </div>
    </div>
  );
}

function Valores() {
  const { empresa } = useEmpresa();
  const valores = useValores();
  const [nombre, setNombre] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const crear = useAccion(() => api("/cultura/valores", { method: "POST", body: { empresa_id: empresa!.id, nombre, descripcion: descripcion || null, orden: valores.data?.length ?? 0 } }), { exito: "Valor agregado", invalidar: [["valores"]] });
  const retirar = useAccion((id: string) => api(`/cultura/valores/${id}`, { method: "DELETE" }), { invalidar: [["valores"]] });
  const hoy = hoyISO();
  const inicioAnio = `${hoy.slice(0, 4)}-01-01`;
  const resumen = useQuery({ queryKey: ["resumen-reconocimientos", empresa?.id, inicioAnio], queryFn: () => api<ResumenReconocimientos>("/cultura/reconocimientos/resumen", { query: { empresa_id: empresa!.id, desde: inicioAnio, hasta: hoy } }), enabled: !!empresa });
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Tarjeta className="p-5">
        <h2 className="mb-1 text-sm font-semibold">Valores de la empresa</h2>
        <p className="mb-3 text-xs text-slate-500">Los reconocimientos se asocian a estos valores. Retirar un valor no borra los reconocimientos que ya lo usan.</p>
        <ul className="mb-4 divide-y divide-slate-100">
          {valores.data?.map((v) => (
            <li key={v.id} className="flex items-start gap-2 py-2 text-sm">
              <span className="flex-1"><span className="font-medium">{v.nombre}</span>{v.descripcion && <span className="block text-xs text-slate-500">{v.descripcion}</span>}</span>
              <button aria-label={`Retirar ${v.nombre}`} className="rounded p-1 text-slate-500 hover:text-red-700" onClick={() => void confirmar({ titulo: `¿Retirar el valor «${v.nombre}»?`, peligro: true, accion: "Retirar" }).then((ok) => ok && retirar.mutate(v.id))}><DeleteRegular className="size-4" /></button>
            </li>
          ))}
        </ul>
        <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); crear.mutate(undefined, { onSuccess: () => { setNombre(""); setDescripcion(""); } }); }}>
          <Campo etiqueta="Nuevo valor"><Entrada required minLength={2} maxLength={80} value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ej.: Servicio, Integridad, Trabajo en equipo" /></Campo>
          <Campo etiqueta="Descripción (opcional)"><Entrada maxLength={500} value={descripcion} onChange={(e) => setDescripcion(e.target.value)} /></Campo>
          <AlertaError error={crear.error} />
          <PieFormulario><Boton type="submit" cargando={crear.isPending}><AddRegular className="size-4" /> Agregar</Boton></PieFormulario>
        </form>
      </Tarjeta>
      <Tarjeta className="p-5">
        <h2 className="mb-3 text-sm font-semibold">Este año</h2>
        {resumen.data && (
          <>
            <div className="mb-4 grid grid-cols-3 gap-3 text-center">
              {[["Reconocimientos", resumen.data.total], ["Personas reconocidas", resumen.data.personas_reconocidas], ["Personas que reconocen", resumen.data.personas_que_reconocen]].map(([t, v]) => (
                <div key={t as string} className="rounded-md bg-slate-50 p-3"><p className="text-2xl font-semibold tabular-nums">{v}</p><p className="text-xs text-slate-500">{t}</p></div>
              ))}
            </div>
            <ul className="space-y-1.5 text-sm">
              {Object.entries(resumen.data.por_valor).map(([valor, n]) => {
                const max = Math.max(...Object.values(resumen.data!.por_valor));
                return (
                  <li key={valor}>
                    <div className="flex justify-between text-xs"><span>{valor}</span><span className="tabular-nums text-slate-500">{n}</span></div>
                    <div className="h-2 rounded bg-slate-100"><div className="h-2 rounded bg-marca-600" style={{ width: `${(n / max) * 100}%` }} /></div>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </Tarjeta>
    </div>
  );
}

export function Reconocimientos() {
  const { puede } = useSesion();
  return (
    <>
      <EncabezadoPagina titulo="Reconocimientos" descripcion="Celebre el buen trabajo de sus compañeros y los valores que nos unen." />
      {puede("cultura:gestionar", "empresa") ? (
        <Pestanas parametro="ver" pestanas={[{ id: "muro", titulo: "Muro", contenido: <Muro /> }, { id: "valores", titulo: "Valores y resumen", contenido: <Valores /> }]} />
      ) : <Muro />}
    </>
  );
}
