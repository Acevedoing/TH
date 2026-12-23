import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowUploadRegular, DeleteRegular, DocumentSignatureRegular, EyeRegular, PeopleRegular } from "@fluentui/react-icons";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { CeldaPersona } from "@/components/Iniciales";
import { AlertaError, AreaTexto, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { abrirArchivo, api, subirArchivo } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { contar, etiqueta, fecha, fechaHora, hoyISO, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Archivo, Colaborador, EstadoFirma, Pagina, PorVencer, SolicitudFirma, TipoDocumento } from "@/lib/tipos";
import { confirmar, pedir } from "@/components/Dialogos";

export const TONO_FIRMA: Record<EstadoFirma, "aviso" | "exito" | "peligro" | "neutro"> = { pendiente: "aviso", firmada: "exito", rechazada: "peligro", anulada: "neutro" };

function tamano(bytes: number) {
  return bytes > 1024 * 1024 ? `${numero((bytes / 1024 / 1024).toFixed(1))} MB` : `${Math.ceil(bytes / 1024)} KB`;
}

/** Abre un documento; si es sensible y no es propio, pide la finalidad (queda registrada). */
export async function verDocumento(a: Archivo, esTitular: boolean) {
  let finalidad: string | undefined;
  if (a.es_sensible && !esTitular) {
    const datos = await pedir({
      titulo: "Documento con datos sensibles",
      mensaje: "La consulta queda registrada.",
      campos: [{ nombre: "finalidad", etiqueta: "¿Para qué lo consulta?" }],
      accion: "Abrir documento",
    });
    finalidad = datos?.finalidad.trim();
    if (!finalidad) return;
  }
  await abrirArchivo(`/documentos/${a.id}/contenido`, { finalidad }).catch((e) => toast.error(mensajeError(e)));
}

function SubirDocumento({ colaboradorId, soloTitular, alCerrar }: { colaboradorId?: string; soloTitular?: boolean; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const tipos = useQuery({ queryKey: ["tipos-documento"], queryFn: () => api<TipoDocumento[]>("/documentos/tipos") });
  const [tipoId, setTipoId] = useState("");
  const [archivo, setArchivo] = useState<File | null>(null);
  const [vence, setVence] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const tipo = tipos.data?.find((t) => t.id === tipoId);
  const disponibles = (tipos.data ?? []).filter((t) => (soloTitular ? t.titular_puede_cargar : true) && (colaboradorId ? true : ["POL", "OTR"].includes(t.codigo)));

  const subir = useAccion(
    () => {
      const f = new FormData();
      f.append("archivo", archivo!);
      f.append("tipo_documento_id", tipoId);
      if (colaboradorId) f.append("colaborador_id", colaboradorId);
      else if (empresa) f.append("empresa_id", empresa.id);
      if (vence) f.append("vence_el", vence);
      if (descripcion) f.append("descripcion", descripcion);
      return subirArchivo<Archivo>("/documentos", f);
    },
    { exito: "Documento cargado y cifrado", invalidar: [["documentos"], ["resumen"]] },
  );

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    subir.mutate(undefined, { onSuccess: alCerrar });
  };

  return (
    <form onSubmit={enviar} className="space-y-3">
      <Campo etiqueta="Tipo de documento" ayuda={tipo?.es_sensible ? "Dato sensible: solo lo ven el titular y quien tenga permiso." : undefined}>
        <Seleccion required value={tipoId} onChange={(e) => setTipoId(e.target.value)}>
          <option value="">Seleccione…</option>
          {disponibles.map((t) => <option key={t.id} value={t.id}>{t.nombre}</option>)}
        </Seleccion>
      </Campo>
      <Campo etiqueta="Archivo" ayuda="PDF, PNG o JPEG, máximo 10 MB.">
        <Entrada type="file" required accept="application/pdf,image/png,image/jpeg" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} className="h-auto! py-1.5!" />
      </Campo>
      {tipo?.controla_vencimiento && (
        <Campo etiqueta="Vence el"><Entrada type="date" required value={vence} onChange={(e) => setVence(e.target.value)} /></Campo>
      )}
      <Campo etiqueta="Descripción (opcional)"><AreaTexto value={descripcion} onChange={(e) => setDescripcion(e.target.value)} /></Campo>
      <AlertaError error={subir.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={subir.isPending} disabled={!archivo || !tipoId}><ArrowUploadRegular /> Cargar</Boton>
      </PieFormulario>
    </form>
  );
}

function SolicitarFirmas({ archivo, colaboradorFijo, alCerrar }: { archivo: Archivo; colaboradorFijo?: string; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const activos = useQuery({
    queryKey: ["colaboradores", "activos", empresa?.id],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, estado: "activo", tamano: 200 } }),
    enabled: !colaboradorFijo,
  });
  const [seleccion, setSeleccion] = useState<string[]>(colaboradorFijo ? [colaboradorFijo] : []);
  const [mensaje, setMensaje] = useState("");
  const [vence, setVence] = useState("");
  const enviar = useAccion(
    () => api<{ creadas: unknown[]; omitidos: { motivo: string }[] }>(`/documentos/${archivo.id}/firmas`, { method: "POST", body: { colaborador_ids: seleccion, mensaje: mensaje || null, vence_el: vence || null } }),
    { invalidar: [["firmas"]] },
  );
  const lista = activos.data?.items ?? [];

  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">Documento: <strong className="break-words">{archivo.descripcion || archivo.nombre_original}</strong></p>
      {!colaboradorFijo && (
        <div>
          <div className="mb-1 flex items-center justify-between">
            <p className="text-sm font-medium text-slate-700">Firmantes: {seleccion.length} de {lista.length}</p>
            <Boton tamano="sm" variante="fantasma" onClick={() => setSeleccion(seleccion.length === lista.length ? [] : lista.map((c) => c.id))}>
              {seleccion.length === lista.length ? "Quitar todos" : "Seleccionar todos"}
            </Boton>
          </div>
          <div className="max-h-56 space-y-1 overflow-y-auto rounded-md border border-slate-200 p-2">
            {lista.map((c) => (
              <Casilla key={c.id} etiqueta={`${c.apellidos} ${c.nombres}`} checked={seleccion.includes(c.id)} onChange={(e) => setSeleccion(e.target.checked ? [...seleccion, c.id] : seleccion.filter((x) => x !== c.id))} />
            ))}
          </div>
        </div>
      )}
      <Campo etiqueta="Mensaje (opcional)"><AreaTexto value={mensaje} onChange={(e) => setMensaje(e.target.value)} /></Campo>
      <Campo etiqueta="Fecha límite (opcional)"><Entrada type="date" value={vence} onChange={(e) => setVence(e.target.value)} /></Campo>
      <AlertaError error={enviar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton
          disabled={!seleccion.length}
          cargando={enviar.isPending}
          onClick={() =>
            enviar.mutate(undefined, {
              onSuccess: (r) => {
                toast.success(`${contar(r.creadas.length, "solicitud", "solicitudes")} de firma ${r.creadas.length === 1 ? "enviada" : "enviadas"}`);
                r.omitidos.forEach((o) => toast.warning(o.motivo));
                alCerrar();
              },
            })
          }
        >
          <DocumentSignatureRegular /> Enviar a firma
        </Boton>
      </PieFormulario>
    </div>
  );
}

function FirmasDeArchivo({ archivo }: { archivo: Archivo }) {
  const firmas = useQuery({ queryKey: ["firmas", archivo.id], queryFn: () => api<SolicitudFirma[]>(`/documentos/${archivo.id}/firmas`) });
  const anular = useAccion((f: SolicitudFirma) => api(`/firmas/${f.id}/anular`, { method: "POST" }), { exito: "Solicitud anulada", invalidar: [["firmas"]] });
  const resumen = (firmas.data ?? []).reduce<Record<string, number>>((acc, f) => ({ ...acc, [f.estado]: (acc[f.estado] ?? 0) + 1 }), {});
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        {Object.entries(resumen).map(([estado, n]) => <Insignia key={estado} tono={TONO_FIRMA[estado as EstadoFirma]}>{contar(n, estado)}</Insignia>)}
      </div>
      <AlertaError error={anular.error} />
      <Tabla
        filas={firmas.data}
        cargando={firmas.isLoading}
        clave={(f) => f.id}
        vacio="Sin envíos a firma" ilustracion="documento" compacto
        columnas={[
          { titulo: "Firmante", celda: (f) => <CeldaPersona nombre={f.colaborador_nombre} /> },
          { titulo: "Estado", celda: (f) => <Insignia tono={TONO_FIRMA[f.estado]}>{etiqueta(f.estado)}</Insignia> },
          { titulo: "Leído", celda: (f) => (f.visto_at ? fechaHora(f.visto_at) : "No") },
          { titulo: "Firmado", celda: (f) => fechaHora(f.firmado_at) },
          { titulo: "", className: "text-right", celda: (f) => f.estado === "pendiente" && <Boton tamano="sm" variante="fantasma" onClick={() => anular.mutate(f)}>Anular</Boton> },
        ]}
      />
    </div>
  );
}

/** Pestaña "Documentos" del expediente. */
export function PanelDocumentos({ colaboradorId }: { colaboradorId: string }) {
  const { me, puede } = useSesion();
  const esTitular = me?.colaborador_id === colaboradorId;
  const gestiona = puede("colaboradores:gestionar");
  const [subir, setSubir] = useState(false);
  const [aFirma, setAFirma] = useState<Archivo | null>(null);
  const [verFirmas, setVerFirmas] = useState<Archivo | null>(null);
  const docs = useQuery({ queryKey: ["documentos", colaboradorId], queryFn: () => api<Archivo[]>("/documentos", { query: { colaborador_id: colaboradorId } }) });
  const eliminar = useAccion((a: Archivo) => api(`/documentos/${a.id}`, { method: "DELETE" }), { exito: "Documento eliminado", invalidar: [["documentos"], ["resumen"]] });

  return (
    <Tarjeta>
      {(gestiona || esTitular) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 p-3 sm:flex-nowrap">
          <Boton tamano="sm" onClick={() => setSubir(true)}><AddRegular /> Cargar documento</Boton>
        </div>
      )}
      <AlertaError error={eliminar.error} />
      <Tabla
        filas={docs.data}
        cargando={docs.isLoading}
        clave={(a) => a.id}
        vacio="Sin documentos" ilustracion="documento" accion={(gestiona || esTitular) && <Boton tamano="sm" variante="secundario" onClick={() => setSubir(true)}>Subir documento</Boton>}
        columnas={[
          { titulo: "Documento", celda: (a) => (<><p className="font-medium">{a.tipo.nombre} {a.es_sensible && <Insignia tono="aviso">Sensible</Insignia>}</p><p className="text-xs text-slate-500">{a.nombre_original} · {tamano(a.tamano)}</p></>) },
          { titulo: "Cargado", celda: (a) => fecha(a.created_at) },
          { titulo: "Vence", celda: (a) => (a.vence_el ? <Insignia tono={a.vence_el < hoyISO() ? "peligro" : "neutro"}>{fecha(a.vence_el)}</Insignia> : "—") },
          {
            titulo: "",
            className: "text-right whitespace-nowrap",
            celda: (a) => (
              <div className="flex flex-wrap gap-1 md:flex-nowrap md:justify-end">
                <Boton tamano="sm" variante="secundario" onClick={() => verDocumento(a, esTitular)}><EyeRegular /> Ver</Boton>
                {puede("colaboradores:gestionar", "empresa") && (
                  <>
                    <Boton tamano="sm" variante="secundario" onClick={() => setAFirma(a)}><DocumentSignatureRegular /> Firma</Boton>
                    <Boton tamano="sm" variante="fantasma" onClick={() => setVerFirmas(a)}>Estado</Boton>
                  </>
                )}
                {gestiona && <Boton tamano="icono" variante="fantasma" aria-label={`Eliminar ${a.tipo.nombre}`} onClick={() => void confirmar({ titulo: "¿Eliminar este documento?", peligro: true }).then((ok) => ok && eliminar.mutate(a))}><DeleteRegular /></Boton>}
              </div>
            ),
          },
        ]}
      />
      <Dialogo abierto={subir} alCambiar={setSubir} titulo="Cargar documento">
        <SubirDocumento colaboradorId={colaboradorId} soloTitular={esTitular && !gestiona} alCerrar={() => setSubir(false)} />
      </Dialogo>
      <Dialogo abierto={!!aFirma} alCambiar={() => setAFirma(null)} titulo="Solicitar firma electrónica">
        {aFirma && <SolicitarFirmas archivo={aFirma} colaboradorFijo={colaboradorId} alCerrar={() => setAFirma(null)} />}
      </Dialogo>
      <Dialogo abierto={!!verFirmas} alCambiar={() => setVerFirmas(null)} titulo="Estado de las firmas" ancho="2xl">
        {verFirmas && <FirmasDeArchivo archivo={verFirmas} />}
      </Dialogo>
    </Tarjeta>
  );
}

/** Página de Talento Humano: documentos de empresa (políticas) con firma masiva y vencimientos. */
export function Documentos() {
  const { empresa } = useEmpresa();
  const [subir, setSubir] = useState(false);
  const [aFirma, setAFirma] = useState<Archivo | null>(null);
  const [verFirmas, setVerFirmas] = useState<Archivo | null>(null);
  const [dias, setDias] = useState(30);
  const empresariales = useQuery({
    queryKey: ["documentos", "empresa", empresa?.id],
    queryFn: () => api<Archivo[]>("/documentos", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa,
  });
  const vencen = useQuery({
    queryKey: ["documentos", "por-vencer", empresa?.id, dias],
    queryFn: () => api<PorVencer[]>("/documentos/por-vencer", { query: { empresa_id: empresa!.id, dias } }),
    enabled: !!empresa,
  });

  return (
    <>
      <EncabezadoPagina titulo="Documentos y firmas" ayuda="Cada firma exige leer antes el documento y deja constancia (Ley 527 de 1999, Decreto 2364 de 2012)." />
      <Pestanas
        parametro="ver"
        pestanas={[
          {
            id: "empresa",
            titulo: "Documentos de la empresa",
            contenido: (
              <Tarjeta>
                <div className="flex justify-end border-b border-slate-100 p-3">
                  <Boton tamano="sm" onClick={() => setSubir(true)}><AddRegular /> Cargar documento</Boton>
                </div>
                <Tabla
                  filas={empresariales.data}
                  cargando={empresariales.isLoading}
                  clave={(a) => a.id}
                  vacio="Sin documentos" ilustracion="documento" accion={<Boton tamano="sm" variante="secundario" onClick={() => setSubir(true)}>Subir documento</Boton>}
                  columnas={[
                    { titulo: "Documento", celda: (a) => (<><p className="font-medium">{a.descripcion || a.nombre_original}</p><p className="text-xs text-slate-500">{a.tipo.nombre} · {a.nombre_original}</p></>) },
                    { titulo: "Cargado", celda: (a) => fecha(a.created_at) },
                    {
                      titulo: "",
                      className: "text-right whitespace-nowrap",
                      celda: (a) => (
                        <div className="flex flex-wrap gap-1 md:flex-nowrap md:justify-end">
                          <Boton tamano="sm" variante="secundario" onClick={() => verDocumento(a, false)}><EyeRegular /> Ver</Boton>
                          <Boton tamano="sm" onClick={() => setAFirma(a)}><PeopleRegular /> Enviar a firma</Boton>
                          <Boton tamano="sm" variante="fantasma" onClick={() => setVerFirmas(a)}>Seguimiento</Boton>
                        </div>
                      ),
                    },
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "vencen",
            titulo: "Por vencer",
            contenido: (
              <Tarjeta>
                <div className="flex items-end gap-3 border-b border-slate-100 p-3">
                  <Campo etiqueta="Vencen en los próximos">
                    <Seleccion value={dias} onChange={(e) => setDias(Number(e.target.value))}>
                      {[15, 30, 60, 90].map((d) => <option key={d} value={d}>{d} días</option>)}
                    </Seleccion>
                  </Campo>
                </div>
                <Tabla
                  filas={vencen.data}
                  cargando={vencen.isLoading}
                  clave={(v) => v.archivo.id}
                  vacio="Sin vencimientos" ilustracion="calendario"
                  columnas={[
                    { titulo: "Colaborador", celda: (v) => (v.colaborador_nombre ? <CeldaPersona nombre={v.colaborador_nombre} /> : "Empresa") },
                    { titulo: "Documento", celda: (v) => v.archivo.tipo.nombre },
                    { titulo: "Vence", celda: (v) => fecha(v.archivo.vence_el) },
                    { titulo: "Estado", celda: (v) => (v.dias_para_vencer < 0 ? <Insignia tono="peligro">Venció hace {contar(-v.dias_para_vencer, "día")}</Insignia> : <Insignia tono={v.dias_para_vencer <= 15 ? "peligro" : "aviso"}>{v.dias_para_vencer === 0 ? "Vence hoy" : `En ${contar(v.dias_para_vencer, "día")}`}</Insignia>) },
                  ]}
                />
              </Tarjeta>
            ),
          },
        ]}
      />
      <Dialogo abierto={subir} alCambiar={setSubir} titulo="Cargar documento">
        <SubirDocumento alCerrar={() => setSubir(false)} />
      </Dialogo>
      <Dialogo abierto={!!aFirma} alCambiar={() => setAFirma(null)} titulo="Enviar a firma" ancho="xl">
        {aFirma && <SolicitarFirmas archivo={aFirma} alCerrar={() => setAFirma(null)} />}
      </Dialogo>
      <Dialogo abierto={!!verFirmas} alCambiar={() => setVerFirmas(null)} titulo="Seguimiento de firmas" ancho="2xl">
        {verFirmas && <FirmasDeArchivo archivo={verFirmas} />}
      </Dialogo>
    </>
  );
}
