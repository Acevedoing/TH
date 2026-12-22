import { useQueryClient } from "@tanstack/react-query";
import { ArrowDownloadRegular, ArrowLeftRegular, ArrowUploadRegular, CheckmarkCircleRegular, DismissCircleRegular, DocumentTableRegular, WarningRegular } from "@fluentui/react-icons";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AlertaError, Boton, EncabezadoPagina, Insignia, Tarjeta } from "@/components/ui";
import { ApiError, descargar, subirArchivo } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn } from "@/lib/formato";
import type { ResultadoImportacion } from "@/lib/tipos";

function Paso({ n, titulo, activo, children }: { n: number; titulo: string; activo: boolean; children: React.ReactNode }) {
  return (
    <Tarjeta className={cn("p-5", !activo && "opacity-60")}>
      <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
        <span className="grid size-6 place-items-center rounded-full bg-marca-700 text-xs text-white">{n}</span>
        {titulo}
      </h2>
      {children}
    </Tarjeta>
  );
}

export function ImportarColaboradores() {
  const { empresa } = useEmpresa();
  const cliente = useQueryClient();
  const entrada = useRef<HTMLInputElement>(null);
  const [archivo, setArchivo] = useState<File | null>(null);
  const [previa, setPrevia] = useState<ResultadoImportacion | null>(null);
  const [hecho, setHecho] = useState<ResultadoImportacion | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [cargando, setCargando] = useState<"plantilla" | "previa" | "importar" | null>(null);
  const [soloErrores, setSoloErrores] = useState(true);

  const formulario = (f: File) => {
    const datos = new FormData();
    datos.append("empresa_id", empresa!.id);
    datos.append("archivo", f);
    return datos;
  };
  const ejecutar = async (tipo: "plantilla" | "previa" | "importar", accion: () => Promise<void>) => {
    setError(null);
    setCargando(tipo);
    try {
      await accion();
    } catch (e) {
      setError(e);
    } finally {
      setCargando(null);
    }
  };
  const elegir = (f: File | null) => {
    setArchivo(f);
    setPrevia(null);
    setHecho(null);
    if (f) void ejecutar("previa", async () => setPrevia(await subirArchivo<ResultadoImportacion>("/importacion/colaboradores/vista-previa", formulario(f))));
  };
  const importar = () =>
    ejecutar("importar", async () => {
      try {
        setHecho(await subirArchivo<ResultadoImportacion>("/importacion/colaboradores", formulario(archivo!)));
        setPrevia(null);
        await cliente.invalidateQueries({ queryKey: ["colaboradores"] });
        await cliente.invalidateQueries({ queryKey: ["directorio"] });
      } catch (e) {
        if (e instanceof ApiError && e.codigo === "importacion_con_errores") setPrevia(e.detalle as ResultadoImportacion);
        throw e;
      }
    });

  if (!empresa) return <p className="text-sm text-slate-500">Seleccione una empresa.</p>;
  const filas = (previa?.filas ?? []).filter((f) => !soloErrores || f.errores.length || f.advertencias.length);

  return (
    <>
      <Link to="/colaboradores" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
        <ArrowLeftRegular className="size-4" /> Colaboradores
      </Link>
      <EncabezadoPagina titulo="Carga masiva de colaboradores" descripcion={`Registre la planta de ${empresa.razon_social} desde Excel, con contrato y afiliaciones si las tiene.`} />
      <div className="space-y-4">
        <Paso n={1} titulo="Descargue la plantilla" activo>
          <p className="mb-3 text-sm text-slate-600">Trae las instrucciones de cada columna y las listas de cargos, áreas, sedes y entidades de seguridad social que ya existen en la plataforma.</p>
          <Boton variante="secundario" cargando={cargando === "plantilla"} onClick={() => ejecutar("plantilla", () => descargar("/importacion/colaboradores/plantilla", { empresa_id: empresa.id }))}>
            <ArrowDownloadRegular className="size-4" /> Descargar plantilla
          </Boton>
        </Paso>

        <Paso n={2} titulo="Cargue el archivo diligenciado" activo>
          <p className="mb-3 text-sm text-slate-600">Se revisa todo antes de guardar: verá los errores por fila. Si una sola fila tiene errores no se importa nada.</p>
          <input ref={entrada} type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" className="hidden" onChange={(e) => { elegir(e.target.files?.[0] ?? null); e.target.value = ""; }} />
          <div className="flex flex-wrap items-center gap-3">
            <Boton variante="secundario" cargando={cargando === "previa"} onClick={() => entrada.current?.click()}><ArrowUploadRegular className="size-4" /> Elegir archivo .xlsx</Boton>
            {archivo && <span className="flex items-center gap-1.5 text-sm text-slate-600"><DocumentTableRegular className="size-4 text-emerald-700" /> {archivo.name}</span>}
          </div>
        </Paso>

        <AlertaError error={error} />

        {previa && (
          <Paso n={3} titulo="Revise e importe" activo>
            <div className="mb-4 flex flex-wrap gap-2 text-sm">
              <Insignia tono="neutro">{previa.total} filas</Insignia>
              <Insignia tono="exito">{previa.validas} listas</Insignia>
              {previa.con_errores > 0 && <Insignia tono="peligro">{previa.con_errores} con errores</Insignia>}
              <label className="ml-auto flex items-center gap-1.5 text-xs text-slate-600">
                <input type="checkbox" checked={soloErrores} onChange={(e) => setSoloErrores(e.target.checked)} /> Solo filas con observaciones
              </label>
            </div>
            {filas.length > 0 && (
              <div className="mb-4 max-h-[28rem] overflow-y-auto rounded-md border border-slate-200">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 bg-slate-50 text-left text-xs text-slate-500">
                    <tr><th className="px-3 py-2">Fila</th><th className="px-3 py-2">Colaborador</th><th className="px-3 py-2">Incluye</th><th className="px-3 py-2">Observaciones</th></tr>
                  </thead>
                  <tbody>
                    {filas.map((f) => (
                      <tr key={f.fila} className="border-t border-slate-100 align-top">
                        <td className="px-3 py-2 tabular-nums text-slate-500">{f.fila}</td>
                        <td className="px-3 py-2 font-medium">
                          <span className="flex items-center gap-1.5">
                            {f.errores.length ? <DismissCircleRegular className="size-4 shrink-0 text-red-600" aria-label="Con errores" /> : <CheckmarkCircleRegular className="size-4 shrink-0 text-emerald-600" aria-label="Lista" />}
                            {f.nombre ?? "—"}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-xs text-slate-600">{[f.con_contrato && "Contrato", f.afiliaciones && `${f.afiliaciones} afiliaciones`].filter(Boolean).join(" · ") || "Solo datos"}</td>
                        <td className="px-3 py-2 text-xs">
                          {f.errores.map((e) => <p key={e} className="text-red-700">{e}</p>)}
                          {f.advertencias.map((a) => <p key={a} className="flex gap-1 text-amber-700"><WarningRegular className="mt-0.5 size-3 shrink-0" />{a}</p>)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {previa.con_errores > 0 ? (
              <p className="text-sm text-slate-600">Corrija las filas marcadas en el Excel y vuelva a cargarlo.</p>
            ) : (
              <Boton cargando={cargando === "importar"} onClick={importar}>Importar {previa.total} colaboradores</Boton>
            )}
          </Paso>
        )}

        {hecho && (
          <Tarjeta className="flex items-start gap-3 border-emerald-200 bg-emerald-50 p-5">
            <CheckmarkCircleRegular className="size-6 shrink-0 text-emerald-600" />
            <div className="text-sm">
              <p className="font-semibold text-emerald-900">Se importaron {hecho.importadas} colaboradores.</p>
              <p className="text-emerald-800">Los que tenían contrato quedaron activos y con su proceso de ingreso abierto en «Ingresos y retiros».</p>
              <Link to="/colaboradores" className="mt-2 inline-block font-medium text-emerald-900 underline">Ver colaboradores</Link>
            </div>
          </Tarjeta>
        )}
      </div>
    </>
  );
}
