import { useQuery } from "@tanstack/react-query";
import { AddRegular, CheckmarkRegular, DismissRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { CeldaPersona } from "@/components/Iniciales";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, AreaTexto, Boton, BotonAprobar, Campo, Cargando, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { etiqueta, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { EstadoSolicitud, SaldoVacaciones as Saldo, Solicitud, TipoNovedad } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

const TONO: Record<EstadoSolicitud, "aviso" | "exito" | "peligro" | "neutro"> = { pendiente: "aviso", aprobada: "exito", rechazada: "peligro", anulada: "neutro" };
const UNIDAD: Record<string, string> = { dias_habiles: "días hábiles", dias_calendario: "días calendario", horas: "horas" };

export function cantidad(s: Solicitud) {
  return `${Number(s.cantidad)} ${UNIDAD[s.tipo.unidad]}`;
}

export function SaldoVacaciones({ colaboradorId }: { colaboradorId: string }) {
  const saldo = useQuery({
    queryKey: ["saldo", colaboradorId],
    queryFn: () => api<Saldo>(`/tiempos/vacaciones/${colaboradorId}/saldo`),
    retry: false,
  });
  if (saldo.isLoading) return <Cargando texto="Calculando saldo…" />;
  if (!saldo.data) return null;
  const s = saldo.data;
  return (
    <Tarjeta className="flex flex-wrap items-center gap-6 p-4">
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Vacaciones disponibles</p>
        <p className="text-3xl font-semibold tabular-nums text-marca-800">{Number(s.saldo_disponible).toLocaleString("es-CO")}<span className="text-base font-normal text-slate-500"> días hábiles</span></p>
      </div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
        <div><dt className="text-xs text-slate-500">Causados</dt><dd className="tabular-nums">{Number(s.causados).toLocaleString("es-CO")}</dd></div>
        <div><dt className="text-xs text-slate-500">Disfrutados</dt><dd className="tabular-nums">{Number(s.disfrutados).toLocaleString("es-CO")}</dd></div>
        <div><dt className="text-xs text-slate-500">En trámite</dt><dd className="tabular-nums">{Number(s.pendientes).toLocaleString("es-CO")}</dd></div>
        <div><dt className="text-xs text-slate-500">Desde</dt><dd>{fecha(s.fecha_ingreso)}</dd></div>
      </dl>
      {s.dias_no_computables > 0 && <p className="w-full text-xs text-slate-500">−{s.dias_no_computables} días por licencias no remuneradas o suspensiones</p>}
    </Tarjeta>
  );
}

interface FormSolicitud {
  colaborador_id: string;
  tipo_novedad_id: string;
  fecha_inicio: string;
  fecha_fin: string;
  horas: string;
  motivo: string;
}

export function SolicitarNovedad({ colaboradorFijo, alCerrar }: { colaboradorFijo?: string; alCerrar: () => void }) {
  const tipos = useQuery({ queryKey: ["tipos-novedad"], queryFn: () => api<TipoNovedad[]>("/tiempos/tipos-novedad") });
  const { register, handleSubmit, watch } = useForm<FormSolicitud>({ defaultValues: { colaborador_id: colaboradorFijo ?? "", fecha_inicio: hoyISO(), fecha_fin: hoyISO() } });
  const tipo = tipos.data?.find((t) => t.id === watch("tipo_novedad_id"));
  const porHoras = tipo?.unidad === "horas";

  const enviar = useAccion(
    (d: FormSolicitud) =>
      api<Solicitud>("/tiempos/novedades", {
        method: "POST",
        body: { ...d, colaborador_id: colaboradorFijo ?? d.colaborador_id, fecha_fin: porHoras ? d.fecha_inicio : d.fecha_fin, horas: porHoras ? d.horas : null, motivo: d.motivo || null },
      }),
    { invalidar: [["novedades"], ["saldo"]] },
  );

  return (
    <form
      onSubmit={handleSubmit((d) =>
        enviar.mutate(d, {
          onSuccess: (s) => {
            toast.success(`Solicitud registrada: ${cantidad(s)}${s.fecha_reintegro ? `, reintegro ${fecha(s.fecha_reintegro)}` : ""}`);
            s.advertencias.forEach((a) => toast.warning(a));
            alCerrar();
          },
        }),
      )}
      className="space-y-3"
    >
      {!colaboradorFijo && (
        <Campo etiqueta="Colaborador"><SelectorColaborador required {...register("colaborador_id")} /></Campo>
      )}
      <Campo etiqueta="Tipo de novedad" ayuda={tipo?.norma ?? undefined}>
        <Seleccion required {...register("tipo_novedad_id")}>
          <option value="">Seleccione…</option>
          {tipos.data?.map((t) => <option key={t.id} value={t.id}>{t.nombre}</option>)}
        </Seleccion>
      </Campo>
      {tipo && (tipo.requiere_soporte || !tipo.remunerada) && (
        <div className="flex flex-wrap gap-2">
          {tipo.requiere_soporte && <Insignia tono="aviso">Requiere soporte</Insignia>}
          {!tipo.remunerada && <Insignia>No remunerada</Insignia>}
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta={porHoras ? "Fecha" : "Desde"}><Entrada type="date" required {...register("fecha_inicio")} /></Campo>
        {porHoras ? (
          <Campo etiqueta="Horas"><Entrada required inputMode="decimal" {...register("horas")} /></Campo>
        ) : (
          <Campo etiqueta="Hasta"><Entrada type="date" required {...register("fecha_fin")} /></Campo>
        )}
      </div>
      <Campo etiqueta="Motivo u observación"><AreaTexto {...register("motivo")} /></Campo>
      <AlertaError error={enviar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={enviar.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

export function TablaSolicitudes({ filas, cargando, decidir, mostrarColaborador = true, vacio = "Sin solicitudes", accion }: { filas?: Solicitud[]; cargando?: boolean; decidir?: boolean; mostrarColaborador?: boolean; vacio?: string; accion?: ReactNode }) {
  const { me } = useSesion();
  const [rechazando, setRechazando] = useState<Solicitud | null>(null);
  const [comentario, setComentario] = useState("");
  const invalidar = [["novedades"], ["saldo"]];
  const decision = useAccion(
    ({ s, aprobar, comentario }: { s: Solicitud; aprobar: boolean; comentario?: string }) =>
      api(`/tiempos/novedades/${s.id}/decision`, { method: "POST", body: { aprobar, comentario: comentario || null } }),
    { exito: "Decisión registrada", invalidar },
  );
  const anular = useAccion((s: Solicitud) => api(`/tiempos/novedades/${s.id}/anular`, { method: "POST" }), { exito: "Solicitud anulada", invalidar });

  return (
    <>
      <AlertaError error={decision.error ?? anular.error} />
      <Tabla
        filas={filas}
        cargando={cargando}
        clave={(s) => s.id}
        vacio={vacio}
        ilustracion={vacio === "Al día" ? "alDia" : "calendario"}
        accion={accion}
        columnas={[
          ...(mostrarColaborador ? [{ titulo: "Colaborador", celda: (s: Solicitud) => <CeldaPersona nombre={s.colaborador_nombre} /> }] : []),
          { titulo: "Novedad", celda: (s) => s.tipo.nombre },
          { titulo: "Fechas", celda: (s) => (s.fecha_inicio === s.fecha_fin ? fecha(s.fecha_inicio) : `${fecha(s.fecha_inicio)} – ${fecha(s.fecha_fin)}`) },
          { titulo: "Cantidad", celda: cantidad },
          { titulo: "Reintegro", celda: (s) => fecha(s.fecha_reintegro) },
          { titulo: "Estado", celda: (s) => (<><Insignia tono={TONO[s.estado]}>{etiqueta(s.estado)}</Insignia>{s.comentario_decision && <p className="mt-1 text-xs text-slate-500">{s.comentario_decision}</p>}</>) },
          {
            titulo: "",
            className: "text-right whitespace-nowrap",
            celda: (s) => (
              <div className="flex justify-end gap-1">
                {decidir && s.estado === "pendiente" && s.colaborador_id !== me?.colaborador_id && (
                  <>
                    <BotonAprobar tamano="sm" onClick={() => decision.mutate({ s, aprobar: true })}><CheckmarkRegular /> Aprobar</BotonAprobar>
                    <Boton tamano="sm" variante="secundario" onClick={() => { setComentario(""); setRechazando(s); }}><DismissRegular /> Rechazar</Boton>
                  </>
                )}
                {(s.estado === "pendiente" || (decidir && s.estado === "aprobada" && s.colaborador_id !== me?.colaborador_id)) && (
                  <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Anular esta solicitud?", peligro: true }).then((ok) => ok && anular.mutate(s))}>Anular</Boton>
                )}
              </div>
            ),
          },
        ]}
      />
      <Dialogo abierto={!!rechazando} alCambiar={() => setRechazando(null)} titulo="Rechazar solicitud">
        <Campo etiqueta="Motivo del rechazo"><AreaTexto value={comentario} onChange={(e) => setComentario(e.target.value)} /></Campo>
        <PieFormulario>
          <Boton variante="secundario" onClick={() => setRechazando(null)}>Cancelar</Boton>
          <Boton variante="peligro" cargando={decision.isPending} onClick={() => rechazando && decision.mutate({ s: rechazando, aprobar: false, comentario }, { onSuccess: () => setRechazando(null) })}>Rechazar</Boton>
        </PieFormulario>
      </Dialogo>
    </>
  );
}

export function Novedades() {
  const { me, puede } = useSesion();
  const [nueva, setNueva] = useState<"propia" | "otro" | null>(null);
  const propio = !!me?.colaborador_id && puede("novedades:solicitar");
  const aprueba = puede("novedades:aprobar", "equipo");
  const veTodas = puede("novedades:leer", "equipo");

  const mias = useQuery({
    queryKey: ["novedades", "mias", me?.colaborador_id],
    queryFn: () => api<Solicitud[]>("/tiempos/novedades", { query: { colaborador_id: me!.colaborador_id } }),
    enabled: propio,
  });
  const porAprobar = useQuery({ queryKey: ["novedades", "por-aprobar"], queryFn: () => api<Solicitud[]>("/tiempos/novedades", { query: { por_aprobar: true } }), enabled: aprueba });
  const todas = useQuery({ queryKey: ["novedades", "todas"], queryFn: () => api<Solicitud[]>("/tiempos/novedades"), enabled: veTodas });

  const pestanas = [
    ...(aprueba ? [{ id: "aprobar", titulo: `Por aprobar${porAprobar.data?.length ? ` (${porAprobar.data.length})` : ""}`, contenido: <Tarjeta><TablaSolicitudes filas={porAprobar.data} cargando={porAprobar.isLoading} decidir vacio="Al día" /></Tarjeta> }] : []),
    ...(propio ? [{ id: "mias", titulo: "Mis solicitudes", contenido: (<div className="space-y-4"><SaldoVacaciones colaboradorId={me!.colaborador_id!} /><Tarjeta><TablaSolicitudes filas={mias.data} cargando={mias.isLoading} mostrarColaborador={false} accion={<Boton tamano="sm" variante="secundario" onClick={() => setNueva("propia")}>Solicitar vacaciones</Boton>} /></Tarjeta></div>) }] : []),
    ...(veTodas ? [{ id: "todas", titulo: "Todas", contenido: <Tarjeta><TablaSolicitudes filas={todas.data} cargando={todas.isLoading} decidir={aprueba} /></Tarjeta> }] : []),
  ];

  return (
    <>
      <EncabezadoPagina
        titulo="Vacaciones y permisos"
        ayuda="Aprueba el jefe inmediato o Talento Humano; nadie aprueba las propias."
        acciones={
          <>
            {propio && <Boton onClick={() => setNueva("propia")}><AddRegular /> Solicitar</Boton>}
            {aprueba && <Boton variante="secundario" onClick={() => setNueva("otro")}><AddRegular /> Registrar para un colaborador</Boton>}
          </>
        }
      />
      {pestanas.length ? <Pestanas parametro="ver" pestanas={pestanas} /> : <p className="text-sm text-slate-500">Usuario sin colaborador vinculado</p>}
      <Dialogo abierto={!!nueva} alCambiar={() => setNueva(null)} titulo={nueva === "propia" ? "Nueva solicitud" : "Registrar novedad"}>
        <SolicitarNovedad colaboradorFijo={nueva === "propia" ? me?.colaborador_id ?? undefined : undefined} alCerrar={() => setNueva(null)} />
      </Dialogo>
    </>
  );
}
