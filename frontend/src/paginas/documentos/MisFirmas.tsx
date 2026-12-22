import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckmarkCircleRegular, DismissCircleRegular, DocumentSignatureRegular, EyeRegular, ShieldCheckmarkRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { toast } from "sonner";
import { PadFirma } from "@/components/PadFirma";
import { AlertaError, AreaTexto, Boton, Campo, Casilla, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Tabla, Tarjeta } from "@/components/ui";
import { abrirArchivo, api } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import { etiqueta, fecha, fechaHora } from "@/lib/formato";
import type { Constancia, SolicitudFirma } from "@/lib/tipos";
import { TONO_FIRMA } from "./Documentos";

function Firmar({ firma, alCerrar }: { firma: SolicitudFirma; alCerrar: () => void }) {
  const [nombre, setNombre] = useState("");
  const [trazo, setTrazo] = useState<string | null>(null);
  const [acepto, setAcepto] = useState(false);
  const firmar = useAccion(
    () => api(`/firmas/${firma.id}/firmar`, { method: "POST", body: { nombre_declarado: nombre, firma_imagen: trazo, acepto } }),
    { exito: "Documento firmado", invalidar: [["firmas"]] },
  );
  return (
    <div className="space-y-4">
      <div className="rounded-md bg-slate-50 p-3 text-sm">
        <p className="font-medium">{firma.tipo_documento}: {firma.archivo_nombre}</p>
        <p className="text-xs text-slate-500">Leído el {fechaHora(firma.visto_at)}</p>
      </div>
      <Campo etiqueta="Escriba su nombre completo" ayuda="Nombres y apellidos tal como aparecen en su expediente.">
        <Entrada value={nombre} onChange={(e) => setNombre(e.target.value)} autoComplete="name" />
      </Campo>
      <div>
        <p className="mb-1 text-sm font-medium text-slate-700">Firma</p>
        <PadFirma alCambiar={setTrazo} />
      </div>
      <Casilla etiqueta="Leí el documento completo y acepto su contenido. Entiendo que esta firma electrónica tiene la misma validez que la manuscrita." checked={acepto} onChange={(e) => setAcepto(e.target.checked)} />
      <AlertaError error={firmar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!nombre || !trazo || !acepto} cargando={firmar.isPending} onClick={() => firmar.mutate(undefined, { onSuccess: alCerrar })}>
          <DocumentSignatureRegular /> Firmar
        </Boton>
      </PieFormulario>
    </div>
  );
}

export function VerConstancia({ firmaId }: { firmaId: string }) {
  const c = useQuery({ queryKey: ["constancia", firmaId], queryFn: () => api<Constancia>(`/firmas/${firmaId}/constancia`) });
  if (!c.data) return <AlertaError error={c.error} />;
  const d = c.data;
  return (
    <div className="space-y-4 text-sm">
      <div className={`flex items-center gap-2 rounded-md p-3 ${d.integro ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}>
        {d.integro ? <ShieldCheckmarkRegular className="size-5" /> : <DismissCircleRegular className="size-5" />}
        {d.integro ? "El documento no ha cambiado desde que se envió a firma." : "¡Atención! El documento actual no coincide con el firmado."}
      </div>
      <dl className="grid gap-3 sm:grid-cols-2">
        <Dato titulo="Documento">{`${d.documento.tipo}: ${d.documento.nombre}`}</Dato>
        <Dato titulo="Firmante">{`${d.firmante.nombre} · ${d.firmante.documento}`}</Dato>
        <Dato titulo="Enviado a firma">{fechaHora(d.solicitada_at)}</Dato>
        <Dato titulo="Leído">{fechaHora(d.visto_at)}</Dato>
        <Dato titulo="Firmado">{fechaHora(d.firmado_at)}</Dato>
        <Dato titulo="Nombre declarado">{d.nombre_declarado}</Dato>
        <Dato titulo="Dirección IP">{d.ip}</Dato>
        <Dato titulo="Navegador">{<span className="text-xs">{d.user_agent}</span>}</Dato>
      </dl>
      <Dato titulo="Huella SHA-256">{<span className="break-all font-mono text-xs">{d.hash_al_solicitar}</span>}</Dato>
      {d.firma_imagen && (
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Trazo</p>
          <img src={d.firma_imagen} alt="Firma manuscrita" className="mt-1 h-24 rounded border border-slate-200 bg-white" />
        </div>
      )}
      <p className="text-xs text-slate-500">{d.marco_legal}</p>
    </div>
  );
}

export function MisFirmas() {
  const queryClient = useQueryClient();
  const firmas = useQuery({ queryKey: ["firmas", "mias"], queryFn: () => api<SolicitudFirma[]>("/firmas/mias") });
  const [firmando, setFirmando] = useState<SolicitudFirma | null>(null);
  const [rechazando, setRechazando] = useState<SolicitudFirma | null>(null);
  const [constancia, setConstancia] = useState<string | null>(null);
  const [motivo, setMotivo] = useState("");
  const rechazar = useAccion((f: SolicitudFirma) => api(`/firmas/${f.id}/rechazar`, { method: "POST", body: { motivo } }), { exito: "Firma rechazada", invalidar: [["firmas"]] });

  const leer = async (f: SolicitudFirma) => {
    try {
      await abrirArchivo(`/documentos/${f.archivo_id}/contenido`);
      await queryClient.invalidateQueries({ queryKey: ["firmas"] });
    } catch (e) {
      toast.error(mensajeError(e));
    }
  };
  const pendientes = firmas.data?.filter((f) => f.estado === "pendiente") ?? [];

  return (
    <>
      <EncabezadoPagina titulo="Mis firmas" descripcion="Para firmar debe abrir primero el documento: la lectura queda registrada como evidencia." />
      {pendientes.length > 0 && (
        <div className="mb-4 grid gap-3 md:grid-cols-2">
          {pendientes.map((f) => (
            <Tarjeta key={f.id} className="p-4">
              <p className="text-xs uppercase tracking-wide text-slate-500">{f.tipo_documento}</p>
              <p className="font-medium">{f.archivo_nombre}</p>
              {f.mensaje && <p className="mt-1 text-sm text-slate-600">“{f.mensaje}”</p>}
              {f.vence_el && <p className="mt-1 text-xs text-amber-700">Firmar antes del {fecha(f.vence_el)}</p>}
              <div className="mt-3 flex flex-wrap gap-2">
                <Boton variante={f.visto_at ? "secundario" : "primario"} onClick={() => leer(f)}><EyeRegular /> {f.visto_at ? "Volver a leer" : "1. Leer documento"}</Boton>
                <Boton disabled={!f.visto_at} onClick={() => setFirmando(f)}><DocumentSignatureRegular /> 2. Firmar</Boton>
                <Boton variante="fantasma" onClick={() => { setMotivo(""); setRechazando(f); }}>Rechazar</Boton>
              </div>
            </Tarjeta>
          ))}
        </div>
      )}
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Historial</h2>
        <Tabla
          filas={firmas.data}
          cargando={firmas.isLoading}
          clave={(f) => f.id}
          vacio="No tiene documentos para firmar."
          columnas={[
            { titulo: "Documento", celda: (f) => (<><p className="font-medium">{f.archivo_nombre}</p><p className="text-xs text-slate-500">{f.tipo_documento}</p></>) },
            { titulo: "Recibido", celda: (f) => fecha(f.created_at) },
            { titulo: "Estado", celda: (f) => (<><Insignia tono={TONO_FIRMA[f.estado]}>{etiqueta(f.estado)}</Insignia>{f.motivo_rechazo && <p className="mt-1 text-xs text-slate-500">{f.motivo_rechazo}</p>}</>) },
            { titulo: "Firmado", celda: (f) => fechaHora(f.firmado_at) },
            { titulo: "", className: "text-right", celda: (f) => f.estado === "firmada" && <Boton tamano="sm" variante="secundario" onClick={() => setConstancia(f.id)}><CheckmarkCircleRegular /> Constancia</Boton> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={!!firmando} alCambiar={() => setFirmando(null)} titulo="Firmar documento" ancho="xl">
        {firmando && <Firmar firma={firmando} alCerrar={() => setFirmando(null)} />}
      </Dialogo>
      <Dialogo abierto={!!rechazando} alCambiar={() => setRechazando(null)} titulo="Rechazar firma">
        <Campo etiqueta="Motivo"><AreaTexto value={motivo} onChange={(e) => setMotivo(e.target.value)} /></Campo>
        <AlertaError error={rechazar.error} />
        <PieFormulario>
          <Boton variante="secundario" onClick={() => setRechazando(null)}>Cancelar</Boton>
          <Boton variante="peligro" disabled={motivo.length < 5} cargando={rechazar.isPending} onClick={() => rechazando && rechazar.mutate(rechazando, { onSuccess: () => setRechazando(null) })}>Rechazar</Boton>
        </PieFormulario>
      </Dialogo>
      <Dialogo abierto={!!constancia} alCambiar={() => setConstancia(null)} titulo="Constancia de firma electrónica" ancho="2xl">
        {constancia && <VerConstancia firmaId={constancia} />}
      </Dialogo>
    </>
  );
}
