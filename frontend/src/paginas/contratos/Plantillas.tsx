import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowDownloadRegular, ArrowUploadRegular, CopyRegular, DeleteRegular, EditRegular } from "@fluentui/react-icons";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { confirmar } from "@/components/Dialogos";
import { AlertaError, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api, descargar, subirArchivo } from "@/lib/api";
import { mensajeError, useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { ETIQUETAS } from "@/lib/formato";
import type { CatalogoCampos, ClasePlantilla, PlantillaDocumento } from "@/lib/tipos";
import { TIPOS_CONTRATO } from "./NuevoContrato";

const CLASES: Record<ClasePlantilla, string> = { contrato: "Contrato", otrosi: "Otrosí" };

export function useCatalogoCampos() {
  return useQuery({ queryKey: ["plantillas", "campos"], queryFn: () => api<CatalogoCampos>("/plantillas-documento/campos") });
}

export function usePlantillas(empresaId: string | undefined) {
  return useQuery({
    queryKey: ["plantillas", empresaId],
    queryFn: () => api<PlantillaDocumento[]>("/plantillas-documento", { query: { empresa_id: empresaId } }),
    enabled: !!empresaId,
  });
}

/** `otro_ciudad_firma` → «Ciudad firma» */
export function nombreLibre(campo: string) {
  const texto = campo.replace(/^otro_/, "").replaceAll("_", " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

function bajar(ruta: string, query?: Record<string, string>) {
  descargar(ruta, query).catch((e) => toast.error(mensajeError(e)));
}

function SubirPlantilla({ anterior, alCerrar }: { anterior?: PlantillaDocumento; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const [nombre, setNombre] = useState(anterior?.nombre ?? "");
  const [clase, setClase] = useState<ClasePlantilla>(anterior?.clase ?? "contrato");
  const [tipo, setTipo] = useState(anterior?.tipo_contrato ?? "");
  const [archivo, setArchivo] = useState<File | null>(null);
  const subir = useAccion(
    () => {
      const f = new FormData();
      f.append("archivo", archivo!);
      f.append("empresa_id", empresa!.id);
      f.append("nombre", nombre);
      f.append("clase", clase);
      if (tipo) f.append("tipo_contrato", tipo);
      return subirArchivo<PlantillaDocumento>("/plantillas-documento", f);
    },
    { invalidar: [["plantillas"]] },
  );
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    subir.mutate(undefined, {
      onSuccess: (p) => {
        toast.success(`Plantilla guardada (versión ${p.numero_version}) con ${p.campos.length} campos`);
        alCerrar();
      },
    });
  };
  return (
    <form onSubmit={enviar} className="space-y-3">
      <Campo etiqueta="Nombre" ayuda={anterior ? undefined : "Si ya existe una con este nombre, se crea su versión siguiente."}>
        <Entrada required minLength={3} maxLength={120} disabled={!!anterior} value={nombre} onChange={(e) => setNombre(e.target.value)} />
      </Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Documento">
          <Seleccion disabled={!!anterior} value={clase} onChange={(e) => setClase(e.target.value as ClasePlantilla)}>
            <option value="contrato">Contrato</option>
            <option value="otrosi">Otrosí</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Tipo de contrato">
          <Seleccion value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <option value="">Cualquiera</option>
            {TIPOS_CONTRATO.map((t) => <option key={t} value={t}>{ETIQUETAS[t]}</option>)}
          </Seleccion>
        </Campo>
      </div>
      <Campo etiqueta="Archivo de Word" ayuda="Formato .docx sin macros, con los campos entre llaves dobles: {{nombre_completo}}.">
        <Entrada type="file" required accept=".docx" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} className="h-auto! py-1.5!" />
      </Campo>
      <AlertaError error={subir.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={subir.isPending} disabled={!archivo || !empresa}><ArrowUploadRegular /> Revisar y guardar</Boton>
      </PieFormulario>
    </form>
  );
}

function ValoresFijos({ plantilla, alCerrar }: { plantilla: PlantillaDocumento; alCerrar: () => void }) {
  const libres = plantilla.campos.filter((c) => c.startsWith("otro_"));
  const [valores, setValores] = useState(plantilla.valores_defecto);
  const guardar = useAccion(() => api(`/plantillas-documento/${plantilla.id}/valores`, { method: "PUT", body: { valores } }), {
    exito: "Valores guardados",
    invalidar: [["plantillas"]],
  });
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        guardar.mutate(undefined, { onSuccess: alCerrar });
      }}
    >
      {libres.map((c) => (
        <Campo key={c} etiqueta={nombreLibre(c)}>
          <Entrada value={valores[c] ?? ""} maxLength={2000} onChange={(e) => setValores({ ...valores, [c]: e.target.value })} />
        </Campo>
      ))}
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={guardar.isPending}>Guardar</Boton>
      </PieFormulario>
    </form>
  );
}

function ListaCampos({ catalogo }: { catalogo: CatalogoCampos | undefined }) {
  const grupos = [...new Set(catalogo?.campos.map((c) => c.grupo))];
  const copiar = (campo: string) =>
    navigator.clipboard.writeText(`{{${campo}}}`).then(
      () => toast.success(`Copiado: {{${campo}}}`),
      () => toast.error("El navegador no permitió copiar"),
    );
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-600">
        Escriba cada campo en el Word tal como aparece aquí. Para un dato que la plataforma no tiene, invente uno que empiece por{" "}
        <code className="rounded bg-slate-100 px-1">otro_</code>, por ejemplo <code className="rounded bg-slate-100 px-1">{"{{otro_ciudad_firma}}"}</code>: se pide al generar.
      </p>
      {grupos.map((g) => (
        <Tarjeta key={g}>
          <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">{g}{g === "Otrosí" && " (solo en plantillas de otrosí)"}</h2>
          <ul className="grid gap-x-6 p-3 sm:grid-cols-2">
            {catalogo!.campos.filter((c) => c.grupo === g).map((c) => (
              <li key={c.campo} className="flex items-center justify-between gap-2 py-1">
                <div className="min-w-0">
                  <p className="truncate font-mono text-xs">{`{{${c.campo}}}`}</p>
                  <p className="text-xs text-slate-500">{c.descripcion}</p>
                </div>
                <Boton tamano="sm" variante="fantasma" aria-label={`Copiar ${c.campo}`} onClick={() => copiar(c.campo)}><CopyRegular /></Boton>
              </li>
            ))}
          </ul>
        </Tarjeta>
      ))}
    </div>
  );
}

export function Plantillas() {
  const { empresa } = useEmpresa();
  const plantillas = usePlantillas(empresa?.id);
  const catalogo = useCatalogoCampos();
  const [subir, setSubir] = useState<PlantillaDocumento | true | null>(null);
  const [valores, setValores] = useState<PlantillaDocumento | null>(null);
  const retirar = useAccion((id: string) => api(`/plantillas-documento/${id}`, { method: "DELETE" }), { exito: "Plantilla retirada", invalidar: [["plantillas"]] });

  return (
    <>
      <EncabezadoPagina
        titulo="Plantillas de contratos"
        descripcion="Suba el modelo en Word con los campos marcados y genere los documentos desde cada contrato. Las cláusulas las aprueba el área jurídica."
        acciones={<Boton onClick={() => setSubir(true)}><AddRegular /> Subir plantilla</Boton>}
      />
      {catalogo.data && !catalogo.data.convierte_a_pdf && (
        <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          Este servidor no tiene LibreOffice, así que no convierte a PDF. Puede generar y descargar el Word, guardarlo como PDF y subirlo desde el contrato.
        </div>
      )}
      <AlertaError error={retirar.error} />
      <Pestanas
        pestanas={[
          {
            id: "plantillas",
            titulo: "Plantillas",
            contenido: (
              <Tarjeta>
                <div className="flex flex-wrap items-center justify-end gap-2 border-b border-slate-100 p-3">
                  <span className="text-sm text-slate-500">¿Empieza de cero? Descargue un ejemplo:</span>
                  <Boton tamano="sm" variante="secundario" onClick={() => bajar("/plantillas-documento/ejemplo", { clase: "contrato" })}><ArrowDownloadRegular /> Contrato</Boton>
                  <Boton tamano="sm" variante="secundario" onClick={() => bajar("/plantillas-documento/ejemplo", { clase: "otrosi" })}><ArrowDownloadRegular /> Otrosí</Boton>
                </div>
                <Tabla
                  filas={plantillas.data}
                  cargando={plantillas.isLoading}
                  clave={(p) => p.id}
                  vacio="Aún no hay plantillas."
                  columnas={[
                    { titulo: "Plantilla", celda: (p) => (<><p className="font-medium">{p.nombre}</p><p className="text-xs text-slate-500">{p.nombre_original}</p></>) },
                    { titulo: "Documento", celda: (p) => <Insignia>{CLASES[p.clase]}</Insignia> },
                    { titulo: "Tipo de contrato", celda: (p) => (p.tipo_contrato ? ETIQUETAS[p.tipo_contrato] : "Cualquiera") },
                    { titulo: "Versión", celda: (p) => p.numero_version },
                    { titulo: "Campos", celda: (p) => p.campos.length },
                    {
                      titulo: "",
                      className: "text-right whitespace-nowrap",
                      celda: (p) => (
                        <>
                          {p.campos.some((c) => c.startsWith("otro_")) && <Boton tamano="sm" variante="fantasma" onClick={() => setValores(p)}><EditRegular /> Valores fijos</Boton>}
                          <Boton tamano="sm" variante="fantasma" onClick={() => setSubir(p)}><ArrowUploadRegular /> Nueva versión</Boton>
                          <Boton tamano="sm" variante="fantasma" aria-label={`Descargar ${p.nombre}`} onClick={() => bajar(`/plantillas-documento/${p.id}/archivo`)}><ArrowDownloadRegular /></Boton>
                          <Boton
                            tamano="sm"
                            variante="fantasma"
                            aria-label={`Retirar ${p.nombre}`}
                            onClick={async () => {
                              if (await confirmar({ titulo: `Retirar «${p.nombre}»`, mensaje: "Ya no se podrá usar. Los documentos generados con ella no cambian.", accion: "Retirar", peligro: true })) retirar.mutate(p.id);
                            }}
                          >
                            <DeleteRegular />
                          </Boton>
                        </>
                      ),
                    },
                  ]}
                />
              </Tarjeta>
            ),
          },
          { id: "campos", titulo: "Campos disponibles", contenido: <ListaCampos catalogo={catalogo.data} /> },
        ]}
      />
      <Dialogo abierto={!!subir} alCambiar={() => setSubir(null)} titulo={subir && subir !== true ? `Nueva versión de «${subir.nombre}»` : "Subir plantilla"} descripcion="Antes de guardarla se revisa que todos los campos existan.">
        <SubirPlantilla anterior={subir && subir !== true ? subir : undefined} alCerrar={() => setSubir(null)} />
      </Dialogo>
      <Dialogo abierto={!!valores} alCambiar={() => setValores(null)} titulo="Valores fijos" descripcion="Se escriben solos en cada documento, por ejemplo el representante legal. Al generar se pueden cambiar.">
        {valores && <ValoresFijos plantilla={valores} alCerrar={() => setValores(null)} />}
      </Dialogo>
    </>
  );
}
