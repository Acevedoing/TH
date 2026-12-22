import { useQuery } from "@tanstack/react-query";
import { ArrowDownloadRegular, DeleteRegular, DocumentAddRegular, EyeRegular, FolderPersonRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { confirmar } from "@/components/Dialogos";
import { AlertaError, AreaTexto, Boton, Campo, Cargando, Casilla, Dialogo, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { abrirArchivo, api, descargar, subirArchivo } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { fecha } from "@/lib/formato";
import type { Contrato, DocumentoGenerado, Otrosi, ResultadoLote, ValorCampo } from "@/lib/tipos";
import { TONO_FIRMA } from "@/paginas/documentos/Documentos";
import { nombreLibre, useCatalogoCampos, usePlantillas } from "./Plantillas";

const avisar = (e: unknown) => toast.error(mensajeError(e));

function SinPlantillas() {
  return (
    <p className="text-sm text-slate-600">
      No hay plantillas para este documento. <Link className="font-medium text-marca-700 hover:underline" to="/contratos/plantillas">Suba una plantilla de Word</Link>.
    </p>
  );
}

function FormGenerar({ contrato, otrosies, alCerrar }: { contrato: Contrato; otrosies: Otrosi[]; alCerrar: () => void }) {
  const plantillas = usePlantillas(contrato.empresa_id);
  const [plantillaId, setPlantillaId] = useState("");
  const [otrosiId, setOtrosiId] = useState(otrosies.at(-1)?.id ?? "");
  const [escritos, setEscritos] = useState<Record<string, string>>({});
  const opciones = (plantillas.data ?? []).filter((p) => p.clase === "contrato" || otrosies.length > 0);
  const plantilla = opciones.find((p) => p.id === plantillaId);
  const base = { plantilla_id: plantillaId, contrato_id: contrato.id, otrosi_id: plantilla?.clase === "otrosi" ? otrosiId : null };
  const campos = useQuery({
    queryKey: ["generados", "preparar", base],
    queryFn: () => api<ValorCampo[]>("/documentos-generados/preparar", { method: "POST", body: base }),
    enabled: !!plantilla,
    gcTime: 0, // datos personales: no se conservan al cerrar
    retry: false,
  });
  const generar = useAccion(
    () => {
      const valores = Object.fromEntries((campos.data ?? []).filter((c) => c.editable).map((c) => [c.campo, escritos[c.campo] ?? c.valor ?? ""]));
      return api<DocumentoGenerado>("/documentos-generados", { method: "POST", body: { ...base, valores } });
    },
    { exito: "Borrador generado: revíselo antes de pasarlo al expediente", invalidar: [["generados"]] },
  );
  const porCompletar = campos.data?.filter((c) => c.editable) ?? [];
  const registrados = campos.data?.filter((c) => !c.editable) ?? [];

  if (plantillas.isLoading) return <Cargando />;
  if (!opciones.length) return <SinPlantillas />;
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        generar.mutate(undefined, { onSuccess: alCerrar });
      }}
    >
      <Campo etiqueta="Plantilla">
        <Seleccion required value={plantillaId} onChange={(e) => setPlantillaId(e.target.value)}>
          <option value="">Seleccione…</option>
          {opciones.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
        </Seleccion>
      </Campo>
      {plantilla?.clase === "otrosi" && (
        <Campo etiqueta="Otrosí que documenta">
          <Seleccion required value={otrosiId} onChange={(e) => setOtrosiId(e.target.value)}>
            {otrosies.map((o) => <option key={o.id} value={o.id}>{fecha(o.vigente_desde)} · {o.descripcion}</option>)}
          </Seleccion>
        </Campo>
      )}
      {campos.isLoading && <Cargando texto="Revisando los datos…" />}
      <AlertaError error={campos.error} />
      {porCompletar.length > 0 && (
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold">Datos por completar</legend>
          {porCompletar.map((c) => (
            <Campo key={c.campo} etiqueta={c.descripcion} ayuda={c.campo.startsWith("otro_") ? undefined : "No está registrado: también puede agregarlo en la ficha o en el contrato."}>
              <AreaTexto required rows={1} className="min-h-9!" maxLength={5000} value={escritos[c.campo] ?? c.valor ?? ""} onChange={(e) => setEscritos({ ...escritos, [c.campo]: e.target.value })} />
            </Campo>
          ))}
        </fieldset>
      )}
      {registrados.length > 0 && (
        <details open={!porCompletar.length}>
          <summary className="cursor-pointer text-sm font-semibold">Datos registrados ({registrados.length})</summary>
          <dl className="mt-2 grid gap-x-4 gap-y-2 rounded-md bg-slate-50 p-3 text-sm sm:grid-cols-2">
            {registrados.map((c) => (
              <div key={c.campo}>
                <dt className="text-xs text-slate-500">{c.descripcion}</dt>
                <dd className="whitespace-pre-line">{c.valor}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
      <AlertaError error={generar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={generar.isPending} disabled={!campos.data}>Generar borrador</Boton>
      </PieFormulario>
    </form>
  );
}

function FormArchivar({ documento, contrato, alCerrar }: { documento: DocumentoGenerado; contrato: Contrato; alCerrar: () => void }) {
  const catalogo = useCatalogoCampos();
  const [pdf, setPdf] = useState<File | null>(null);
  const [firma, setFirma] = useState(true);
  const manual = catalogo.data?.convierte_a_pdf === false;
  const archivar = useAccion(
    () => {
      const f = new FormData();
      f.append("enviar_a_firma", String(firma));
      if (pdf) f.append("pdf", pdf);
      return subirArchivo<{ documento: DocumentoGenerado; aviso: string | null }>(`/documentos-generados/${documento.id}/archivar`, f);
    },
    { invalidar: [["generados"], ["documentos"], ["firmas"]] },
  );
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        archivar.mutate(undefined, {
          onSuccess: (r) => {
            toast.success(firma && !r.aviso ? "En el expediente y enviado a firma" : "Guardado en el expediente");
            if (r.aviso) toast.warning(`No se envió a firma: ${r.aviso}`);
            alCerrar();
          },
        });
      }}
    >
      {manual && (
        <Campo etiqueta="Documento en PDF" ayuda="Este servidor no convierte a PDF: descargue el Word, guárdelo como PDF sin cambiarlo y súbalo aquí.">
          <Entrada type="file" required accept="application/pdf" onChange={(e) => setPdf(e.target.files?.[0] ?? null)} className="h-auto! py-1.5!" />
        </Campo>
      )}
      <Casilla etiqueta={`Enviar a firma de ${contrato.colaborador_nombre ?? "la persona"}`} checked={firma} onChange={(e) => setFirma(e.target.checked)} />
      <AlertaError error={archivar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={archivar.isPending} disabled={!catalogo.data}>Pasar al expediente</Boton>
      </PieFormulario>
    </form>
  );
}

/** Documentos hechos desde plantillas para un contrato y sus otrosíes. */
export function DocumentosContrato({ contrato, otrosies }: { contrato: Contrato; otrosies: Otrosi[] }) {
  const [generar, setGenerar] = useState(false);
  const [aArchivar, setAArchivar] = useState<DocumentoGenerado | null>(null);
  const catalogo = useCatalogoCampos();
  const generados = useQuery({
    queryKey: ["generados", contrato.id],
    queryFn: () => api<DocumentoGenerado[]>("/documentos-generados", { query: { contrato_id: contrato.id } }),
  });
  const descartar = useAccion((id: string) => api(`/documentos-generados/${id}`, { method: "DELETE" }), { exito: "Borrador descartado", invalidar: [["generados"]] });

  return (
    <Tarjeta className="mt-4">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
        <h2 className="text-sm font-semibold">Documentos generados</h2>
        <Boton tamano="sm" onClick={() => setGenerar(true)}><DocumentAddRegular /> Generar documento</Boton>
      </div>
      <AlertaError error={descartar.error} />
      <Tabla
        filas={generados.data}
        cargando={generados.isLoading}
        clave={(d) => d.id}
        vacio="Genere el contrato o un otrosí desde una plantilla de Word."
        columnas={[
          { titulo: "Documento", celda: (d) => (<><p className="font-medium">{d.nombre}</p><p className="text-xs text-slate-500">Plantilla: {d.plantilla}</p></>) },
          { titulo: "Generado", celda: (d) => fecha(d.generado_el) },
          {
            titulo: "Estado",
            celda: (d) =>
              d.estado_firma ? <Insignia tono={TONO_FIRMA[d.estado_firma]}>Firma {d.estado_firma}</Insignia> : <Insignia tono={d.archivo_id ? "exito" : "aviso"}>{d.archivo_id ? "En el expediente" : "Borrador"}</Insignia>,
          },
          {
            titulo: "",
            className: "text-right whitespace-nowrap",
            celda: (d) => (
              <>
                {d.archivo_id ? (
                  <Boton tamano="sm" variante="fantasma" onClick={() => abrirArchivo(`/documentos/${d.archivo_id}/contenido`).catch(avisar)}><EyeRegular /> Ver PDF</Boton>
                ) : (
                  <>
                    {catalogo.data?.convierte_a_pdf && <Boton tamano="sm" variante="fantasma" onClick={() => abrirArchivo(`/documentos-generados/${d.id}/pdf`).catch(avisar)}><EyeRegular /> Ver PDF</Boton>}
                    <Boton tamano="sm" variante="fantasma" onClick={() => setAArchivar(d)}><FolderPersonRegular /> Pasar al expediente</Boton>
                  </>
                )}
                <Boton tamano="sm" variante="fantasma" onClick={() => descargar(`/documentos-generados/${d.id}/word`).catch(avisar)}><ArrowDownloadRegular /> Word</Boton>
                {!d.archivo_id && (
                  <Boton
                    tamano="sm"
                    variante="fantasma"
                    aria-label="Descartar borrador"
                    onClick={async () => {
                      if (await confirmar({ titulo: "Descartar borrador", mensaje: "Se borra el documento. Los datos del contrato no cambian.", accion: "Descartar", peligro: true })) descartar.mutate(d.id);
                    }}
                  >
                    <DeleteRegular />
                  </Boton>
                )}
              </>
            ),
          },
        ]}
      />
      <Dialogo abierto={generar} alCambiar={setGenerar} titulo="Generar documento" descripcion="Se llena con los datos registrados. Solo se piden los que falten." ancho="2xl">
        <FormGenerar contrato={contrato} otrosies={otrosies} alCerrar={() => setGenerar(false)} />
      </Dialogo>
      <Dialogo abierto={!!aArchivar} alCambiar={() => setAArchivar(null)} titulo="Pasar al expediente" descripcion="Revise antes el borrador: el documento queda en PDF en el expediente y ya no se puede descartar desde aquí.">
        {aArchivar && <FormArchivar documento={aArchivar} contrato={contrato} alCerrar={() => setAArchivar(null)} />}
      </Dialogo>
    </Tarjeta>
  );
}

const MAX_LOTE = 30;

export function GenerarLote({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const plantillas = usePlantillas(empresa?.id);
  const contratos = useQuery({ queryKey: ["contratos", "vigente", ""], queryFn: () => api<Contrato[]>("/contratos", { query: { estado: "vigente", tipo: "" } }) });
  const [plantillaId, setPlantillaId] = useState("");
  const [seleccion, setSeleccion] = useState<string[]>([]);
  const [valores, setValores] = useState<Record<string, string>>({});
  const opciones = (plantillas.data ?? []).filter((p) => p.clase === "contrato");
  const plantilla = opciones.find((p) => p.id === plantillaId);
  const compatibles = (contratos.data ?? []).filter((k) => k.empresa_id === empresa?.id && (!plantilla?.tipo_contrato || k.tipo === plantilla.tipo_contrato));
  const libres = plantilla?.campos.filter((c) => c.startsWith("otro_")) ?? [];
  const generar = useAccion(
    () => api<ResultadoLote[]>("/documentos-generados/lote", { method: "POST", body: { plantilla_id: plantillaId, contrato_ids: seleccion, valores: { ...plantilla?.valores_defecto, ...valores } } }),
    { invalidar: [["generados"]] },
  );

  if (plantillas.isLoading || contratos.isLoading) return <Cargando />;
  if (!opciones.length) return <SinPlantillas />;

  if (generar.data) {
    const listos = generar.data.filter((r) => r.documento_id);
    return (
      <div className="space-y-3">
        <p className="text-sm">{listos.length} de {generar.data.length} documentos generados.</p>
        <ul className="max-h-72 space-y-1 overflow-y-auto text-sm">
          {generar.data.map((r) => (
            <li key={r.contrato_id} className="flex flex-wrap items-center gap-2">
              <Insignia tono={r.documento_id ? "exito" : "peligro"}>{r.documento_id ? "Listo" : "Falta"}</Insignia>
              <Link className="font-medium text-marca-700 hover:underline" to={`/contratos/${r.contrato_id}`}>{r.colaborador}</Link>
              {r.error && <span className="text-slate-600">{r.error}</span>}
            </li>
          ))}
        </ul>
        <PieFormulario>
          <Boton variante="secundario" onClick={alCerrar}>Cerrar</Boton>
          {listos.length > 0 && (
            <Boton onClick={() => descargar(`/documentos-generados/zip?${listos.map((r) => `ids=${r.documento_id}`).join("&")}`).catch(avisar)}><ArrowDownloadRegular /> Descargar todos (Word)</Boton>
          )}
        </PieFormulario>
      </div>
    );
  }

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        generar.mutate(undefined);
      }}
    >
      <Campo etiqueta="Plantilla">
        <Seleccion
          required
          value={plantillaId}
          onChange={(e) => {
            setPlantillaId(e.target.value);
            setSeleccion([]);
            setValores({});
          }}
        >
          <option value="">Seleccione…</option>
          {opciones.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
        </Seleccion>
      </Campo>
      {plantilla && (
        <>
          <div>
            <p className="mb-1 text-sm font-medium text-slate-700">Contratos vigentes ({seleccion.length} de máximo {MAX_LOTE})</p>
            <div className="max-h-56 space-y-1 overflow-y-auto rounded-md border border-slate-200 p-2">
              {compatibles.map((k) => (
                <Casilla
                  key={k.id}
                  etiqueta={`${k.colaborador_nombre} · ${k.numero}`}
                  checked={seleccion.includes(k.id)}
                  disabled={!seleccion.includes(k.id) && seleccion.length >= MAX_LOTE}
                  onChange={(e) => setSeleccion(e.target.checked ? [...seleccion, k.id] : seleccion.filter((x) => x !== k.id))}
                />
              ))}
              {!compatibles.length && <p className="p-2 text-sm text-slate-500">No hay contratos vigentes de este tipo.</p>}
            </div>
          </div>
          {libres.map((c) => (
            <Campo key={c} etiqueta={nombreLibre(c)} ayuda="Igual para todos">
              <Entrada required value={valores[c] ?? plantilla.valores_defecto[c] ?? ""} onChange={(e) => setValores({ ...valores, [c]: e.target.value })} />
            </Campo>
          ))}
        </>
      )}
      <AlertaError error={generar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={generar.isPending} disabled={!seleccion.length}>Generar {seleccion.length || ""}</Boton>
      </PieFormulario>
    </form>
  );
}
