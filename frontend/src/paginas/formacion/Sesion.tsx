import { useQuery } from "@tanstack/react-query";
import { QRCodeSVG } from "qrcode.react";
import { ArrowLeftRegular, PersonAddRegular, PersonAvailableRegular, QrCodeRegular } from "@fluentui/react-icons";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertaError, Boton, BotonEnlace, Campo, Cargando, Casilla, Dialogo, EncabezadoPagina, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { numero } from "@/lib/formato";
import type { Colaborador, DetalleSesion as Detalle, Pagina } from "@/lib/tipos";
import { horaBogota } from "./comun";
import { confirmar } from "@/components/Dialogos";

/** «22 dic 2026, 10:16 a. m. – 1:31 p. m.»: la fecha se repite solo si la sesión termina otro día. */
function horario(inicio: string, fin: string) {
  const [a, b] = [horaBogota(inicio), horaBogota(fin)];
  const dia = a.split(", ")[0];
  return `${a} – ${b.startsWith(`${dia}, `) ? b.slice(dia.length + 2) : b}`;
}

function Indicador({ titulo, valor, sufijo = "" }: { titulo: string; valor: string | number | null; sufijo?: string }) {
  return (
    <Tarjeta className="p-3">
      <p className="text-xs text-slate-500">{titulo}</p>
      <p className="text-xl font-semibold tabular-nums">{valor === null ? "—" : `${Number(valor).toLocaleString("es-CO")}${sufijo}`}</p>
    </Tarjeta>
  );
}

export function DetalleSesion() {
  const { id = "" } = useParams();
  const { empresa } = useEmpresa();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const [convocar, setConvocar] = useState(false);
  const [manual, setManual] = useState(false);
  const [cargo, setCargo] = useState("");
  const [seleccion, setSeleccion] = useState<string[]>([]);
  const detalle = useQuery({ queryKey: ["sesion", id], queryFn: () => api<Detalle>(`/formacion/sesiones/${id}/detalle`) });
  const activos = useQuery({
    queryKey: ["colaboradores", "activos", empresa?.id],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, estado: "activo", tamano: 200 } }),
  });
  const invalidar = [["sesion", id], ["sesiones"], ["cumplimiento"]];
  const convocarAccion = useAccion(() => api(`/formacion/sesiones/${id}/convocar`, { method: "POST", body: { cargo_id: cargo || null, colaborador_ids: seleccion } }), { exito: "Convocatoria enviada", invalidar });
  const manualAccion = useAccion(() => api(`/formacion/sesiones/${id}/asistencia-manual`, { method: "POST", body: { colaborador_ids: seleccion } }), { exito: "Asistencia registrada", invalidar });
  const estado = useAccion((e: string) => api(`/formacion/sesiones/${id}/estado`, { method: "POST", query: { estado: e } }), { exito: "Estado actualizado", invalidar });

  if (detalle.isLoading) return <Cargando />;
  if (!detalle.data) return <AlertaError error={detalle.error} />;
  const { sesion, participantes, eficacia } = detalle.data;
  const lista = activos.data?.items ?? [];
  const abrir = (cual: "convocar" | "manual") => {
    setSeleccion([]);
    setCargo("");
    (cual === "convocar" ? setConvocar : setManual)(true);
  };

  return (
    <>
      <Link to="/formacion?ver=sesiones" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Formación</Link>
      <EncabezadoPagina
        titulo={sesion.curso_nombre ?? "Sesión"}
        descripcion={`${horario(sesion.inicio, sesion.fin)} · ${sesion.lugar} · ${sesion.facilitador}`}
        acciones={sesion.estado !== "cancelada" && (
          <>
            <BotonEnlace a={`/formacion/sesiones/${id}/qr`}><QrCodeRegular /> Proyectar QR</BotonEnlace>
            <Boton variante="secundario" onClick={() => abrir("convocar")}><PersonAddRegular /> Convocar</Boton>
            <Boton variante="secundario" onClick={() => abrir("manual")}><PersonAvailableRegular /> Asistencia manual</Boton>
            {sesion.estado === "programada" && <Boton variante="fantasma" onClick={() => estado.mutate("realizada")}>Marcar realizada</Boton>}
            {sesion.estado === "programada" && <Boton variante="fantasma" onClick={() => void confirmar({ titulo: "¿Cancelar la sesión?", peligro: true }).then((ok) => ok && estado.mutate("cancelada"))}>Cancelar</Boton>}
          </>
        )}
      />
      <AlertaError error={estado.error} />
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <Indicador titulo="Convocados" valor={eficacia.convocados} />
        <Indicador titulo="Asistencia" valor={eficacia.porcentaje_asistencia} sufijo=" %" />
        <Indicador titulo="Promedio pre-test" valor={eficacia.promedio_pre} />
        <Indicador titulo="Promedio post-test" valor={eficacia.promedio_post} />
        <Indicador titulo="Mejora promedio" valor={eficacia.mejora} sufijo=" pts" />
        <Indicador titulo="Aprobación" valor={eficacia.porcentaje_aprobacion} sufijo=" %" />
      </div>
      <Tarjeta>
        <Tabla
          filas={participantes}
          clave={(p) => p.colaborador_id}
          vacio="Aún no hay convocados."
          columnas={[
            { titulo: "Participante", celda: (p) => <span className="font-medium">{p.nombre}</span> },
            { titulo: "Asistencia", celda: (p) => (p.asistio ? <Insignia tono="exito">{p.metodo === "qr" ? "QR + firma" : "Manual"}</Insignia> : <Insignia>Pendiente</Insignia>) },
            { titulo: "Pre-test", celda: (p) => (p.pre !== null ? numero(p.pre) : "—") },
            { titulo: "Post-test", celda: (p) => (p.post !== null ? <span className={p.aprobado ? "text-emerald-700" : "text-red-600"}>{numero(p.post)}</span> : "—") },
            { titulo: "Certificado", celda: (p) => (p.certificado ? <span className="font-mono text-xs">{p.certificado}</span> : "—") },
          ]}
        />
      </Tarjeta>

      <Dialogo abierto={convocar || manual} alCambiar={() => { setConvocar(false); setManual(false); }} titulo={convocar ? "Convocar a la sesión" : "Registrar asistencia manual"}>
        <div className="space-y-3">
          {convocar && (
            <Campo etiqueta="Todo un cargo (contratos vigentes)">
              <Seleccion value={cargo} onChange={(e) => setCargo(e.target.value)}><option value="">—</option>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion>
            </Campo>
          )}
          <p className="text-sm font-medium text-slate-700">{convocar ? "o personas puntuales" : "Asistentes"}</p>
          <div className="max-h-64 space-y-1 overflow-y-auto rounded-md border border-slate-200 p-2">
            {lista.map((c) => (
              <Casilla key={c.id} etiqueta={`${c.apellidos} ${c.nombres}`} checked={seleccion.includes(c.id)} onChange={(e) => setSeleccion(e.target.checked ? [...seleccion, c.id] : seleccion.filter((x) => x !== c.id))} />
            ))}
          </div>
          <AlertaError error={convocar ? convocarAccion.error : manualAccion.error} />
          <PieFormulario>
            <Boton variante="secundario" onClick={() => { setConvocar(false); setManual(false); }}>Cancelar</Boton>
            {convocar ? (
              <Boton disabled={!cargo && !seleccion.length} cargando={convocarAccion.isPending} onClick={() => convocarAccion.mutate(undefined, { onSuccess: () => setConvocar(false) })}>Convocar</Boton>
            ) : (
              <Boton disabled={!seleccion.length} cargando={manualAccion.isPending} onClick={() => manualAccion.mutate(undefined, { onSuccess: () => setManual(false) })}>Registrar</Boton>
            )}
          </PieFormulario>
        </div>
      </Dialogo>
    </>
  );
}

/** Pantalla para proyectar en la sala: el código cambia cada 2 minutos. */
export function ProyectarQr() {
  const { id = "" } = useParams();
  const [restante, setRestante] = useState(0);
  const qr = useQuery({
    queryKey: ["qr", id],
    queryFn: () => api<{ token: string; url: string; expira_en_segundos: number }>(`/formacion/sesiones/${id}/qr`),
    refetchInterval: (q) => Math.max((q.state.data?.expira_en_segundos ?? 30) * 1000, 5000),
  });
  const detalle = useQuery({ queryKey: ["sesion", id], queryFn: () => api<Detalle>(`/formacion/sesiones/${id}/detalle`), refetchInterval: 10_000 });

  useEffect(() => {
    if (!qr.data) return;
    const fin = Date.now() + qr.data.expira_en_segundos * 1000;
    setRestante(qr.data.expira_en_segundos);
    const t = setInterval(() => setRestante(Math.max(0, Math.round((fin - Date.now()) / 1000))), 1000);
    return () => clearInterval(t);
  }, [qr.data]);

  return (
    <div className="flex flex-col items-center gap-4 py-6 text-center">
      <Link to={`/formacion/sesiones/${id}`} className="self-start text-sm text-slate-500 hover:text-slate-800">← Volver a la sesión</Link>
      <h1 className="text-2xl">{detalle.data?.sesion.curso_nombre}</h1>
      <p className="text-slate-600">Escanee con el celular, inicie sesión y firme para registrar su asistencia.</p>
      <AlertaError error={qr.error} />
      {qr.data && (
        <div className="rounded-2xl bg-white p-6 shadow-lg">
          <QRCodeSVG value={qr.data.url} size={320} level="M" />
        </div>
      )}
      <p className="text-sm text-slate-500">El código se renueva en {restante} s · {detalle.data?.eficacia.asistentes ?? 0} asistentes registrados</p>
    </div>
  );
}
