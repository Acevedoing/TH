import { AddRegular, EditRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { useForm, type UseFormRegister } from "react-hook-form";
import { useQuery } from "@tanstack/react-query";
import { AlertaError, Boton, Campo, Casilla, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta, type Columna } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import type { Area, Cargo, CentroCosto, Empresa, Sede } from "@/lib/tipos";

const RIESGOS = ["I", "II", "III", "IV", "V"];

type Registro = { id: string };
type Campos = Record<string, string | boolean | number | null>;

/** Lista + diálogo de creación/edición para una entidad organizacional. */
function Catalogo<T extends Registro>({
  ruta,
  titulo,
  filas,
  cargando,
  columnas,
  formulario,
  valoresIniciales,
  aEnviar,
  invalidar,
}: {
  ruta: string;
  titulo: string;
  filas: T[] | undefined;
  cargando?: boolean;
  columnas: Columna<T>[];
  formulario: (register: UseFormRegister<Campos>, editando: T | null) => ReactNode;
  valoresIniciales: (fila: T | null) => Campos;
  aEnviar: (datos: Campos, editando: T | null) => Record<string, unknown>;
  invalidar: string[][];
}) {
  const [editando, setEditando] = useState<T | null>(null);
  const [abierto, setAbierto] = useState(false);
  const { register, handleSubmit, reset } = useForm<Campos>();

  const guardar = useAccion(
    (datos: Campos) =>
      editando
        ? api(`${ruta}/${editando.id}`, { method: "PATCH", body: aEnviar(datos, editando) })
        : api(ruta, { method: "POST", body: aEnviar(datos, null) }),
    { exito: "Guardado", invalidar },
  );

  const abrir = (fila: T | null) => {
    setEditando(fila);
    reset(valoresIniciales(fila));
    guardar.reset();
    setAbierto(true);
  };

  return (
    <Tarjeta>
      <div className="flex justify-end border-b border-slate-100 p-3">
        <Boton tamano="sm" onClick={() => abrir(null)}>
          <AddRegular /> Agregar
        </Boton>
      </div>
      <Tabla
        filas={filas}
        cargando={cargando}
        clave={(f) => f.id}
        columnas={[
          ...columnas,
          {
            titulo: "",
            className: "w-10 text-right",
            celda: (f) => (
              <Boton tamano="icono" variante="fantasma" onClick={() => abrir(f)} aria-label={`Editar ${titulo}`}>
                <EditRegular />
              </Boton>
            ),
          },
        ]}
      />
      <Dialogo abierto={abierto} alCambiar={setAbierto} titulo={`${editando ? "Editar" : "Agregar"} ${titulo}`}>
        <form onSubmit={handleSubmit((d) => guardar.mutate(d, { onSuccess: () => setAbierto(false) }))} className="space-y-3">
          {formulario(register, editando)}
          <AlertaError error={guardar.error} />
          <PieFormulario>
            <Boton type="button" variante="secundario" onClick={() => setAbierto(false)}>
              Cancelar
            </Boton>
            <Boton type="submit" cargando={guardar.isPending}>
              Guardar
            </Boton>
          </PieFormulario>
        </form>
      </Dialogo>
    </Tarjeta>
  );
}

const nulo = (v: unknown) => (v === "" ? null : v);

export function Organizacion() {
  const { empresa } = useEmpresa();
  const empresas = useQuery({ queryKey: ["empresas"], queryFn: () => api<Empresa[]>("/organizacion/empresas") });
  const { sedes, areas, centros, cargos } = useCatalogoOrganizacion(empresa?.id);
  const e = empresa?.id;
  const inv = (ruta: string) => [[ruta, e as string]];

  const pestanaEmpresas = (
    <Catalogo<Empresa>
      ruta="/organizacion/empresas"
      titulo="empresa"
      filas={empresas.data}
      cargando={empresas.isLoading}
      invalidar={[["empresas"]]}
      columnas={[
        { titulo: "Razón social", celda: (x) => <span className="font-medium">{x.razon_social}</span> },
        { titulo: "NIT", celda: (x) => `${x.nit}-${x.dv}` },
        { titulo: "CIIU", celda: (x) => x.ciiu ?? "—" },
      ]}
      valoresIniciales={(x) => ({ nit: x?.nit ?? "", dv: x?.dv ?? "", razon_social: x?.razon_social ?? "", ciiu: x?.ciiu ?? "" })}
      aEnviar={(d, editando) =>
        editando ? { razon_social: d.razon_social, ciiu: nulo(d.ciiu) } : { nit: d.nit, dv: d.dv, razon_social: d.razon_social, ciiu: nulo(d.ciiu) }
      }
      formulario={(register, editando) => (
        <>
          <div className="grid grid-cols-[minmax(0,1fr)_5rem] gap-3">
            <Campo etiqueta="NIT (sin DV)">
              <Entrada required disabled={!!editando} inputMode="numeric" {...register("nit")} />
            </Campo>
            <Campo etiqueta="DV">
              <Entrada required disabled={!!editando} maxLength={1} {...register("dv")} />
            </Campo>
          </div>
          <Campo etiqueta="Razón social">
            <Entrada required {...register("razon_social")} />
          </Campo>
          <Campo etiqueta="Actividad económica (CIIU)">
            <Entrada {...register("ciiu")} />
          </Campo>
        </>
      )}
    />
  );

  if (!e) {
    return (
      <>
        <EncabezadoPagina titulo="Organización" descripcion="Registre la primera empresa para comenzar." />
        {pestanaEmpresas}
      </>
    );
  }

  return (
    <>
      <EncabezadoPagina titulo="Organización" descripcion={`Estructura de ${empresa?.razon_social}`} />
      <Pestanas
        parametro="ver"
        pestanas={[
          {
            id: "cargos",
            titulo: "Cargos",
            contenido: (
              <Catalogo<Cargo>
                ruta="/organizacion/cargos"
                titulo="cargo"
                filas={cargos}
                invalidar={inv("/organizacion/cargos")}
                columnas={[
                  { titulo: "Cargo", celda: (x) => <span className="font-medium">{x.nombre}</span> },
                  { titulo: "Área", celda: (x) => nombrePor(areas, x.area_id, "nombre") },
                  { titulo: "Nivel", celda: (x) => x.nivel ?? "—" },
                  { titulo: "Riesgo ARL", celda: (x) => <Insignia tono={x.nivel_riesgo_arl >= 4 ? "peligro" : "neutro"}>{RIESGOS[x.nivel_riesgo_arl - 1]}</Insignia> },
                  {
                    titulo: "Marcas",
                    celda: (x) => (x.es_critico || x.requiere_dotacion) && (
                      <div className="flex flex-wrap gap-1">
                        {x.es_critico && <Insignia tono="aviso">Crítico</Insignia>}
                        {x.requiere_dotacion && <Insignia>Dotación</Insignia>}
                      </div>
                    ),
                  },
                ]}
                valoresIniciales={(x) => ({
                  nombre: x?.nombre ?? "",
                  area_id: x?.area_id ?? "",
                  nivel: x?.nivel ?? "",
                  nivel_riesgo_arl: String(x?.nivel_riesgo_arl ?? 1),
                  requiere_dotacion: x?.requiere_dotacion ?? false,
                  es_critico: x?.es_critico ?? false,
                })}
                aEnviar={(d, editando) => ({
                  ...(editando ? {} : { empresa_id: e }),
                  nombre: d.nombre,
                  area_id: nulo(d.area_id),
                  nivel: nulo(d.nivel),
                  nivel_riesgo_arl: Number(d.nivel_riesgo_arl),
                  requiere_dotacion: d.requiere_dotacion,
                  es_critico: d.es_critico,
                })}
                formulario={(register) => (
                  <>
                    <Campo etiqueta="Nombre del cargo">
                      <Entrada required {...register("nombre")} />
                    </Campo>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Campo etiqueta="Área">
                        <Seleccion {...register("area_id")}>
                          <option value="">Sin área</option>
                          {areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}
                        </Seleccion>
                      </Campo>
                      <Campo etiqueta="Nivel">
                        <Entrada placeholder="Operativo, táctico…" {...register("nivel")} />
                      </Campo>
                    </div>
                    <Campo etiqueta="Nivel de riesgo ARL" ayuda="Clasificación del Decreto 1072/2015 (I a V).">
                      <Seleccion {...register("nivel_riesgo_arl")}>
                        {RIESGOS.map((r, i) => <option key={r} value={i + 1}>Riesgo {r}</option>)}
                      </Seleccion>
                    </Campo>
                    <div className="flex flex-wrap gap-x-6 gap-y-2">
                      <Casilla etiqueta="Cargo crítico" {...register("es_critico")} />
                      <Casilla etiqueta="Requiere dotación" {...register("requiere_dotacion")} />
                    </div>
                  </>
                )}
              />
            ),
          },
          {
            id: "areas",
            titulo: "Áreas",
            contenido: (
              <Catalogo<Area>
                ruta="/organizacion/areas"
                titulo="área"
                filas={areas}
                invalidar={inv("/organizacion/areas")}
                columnas={[
                  { titulo: "Área", celda: (x) => <span className="font-medium">{x.nombre}</span> },
                  { titulo: "Depende de", celda: (x) => nombrePor(areas, x.padre_id, "nombre") },
                ]}
                valoresIniciales={(x) => ({ nombre: x?.nombre ?? "", padre_id: x?.padre_id ?? "" })}
                aEnviar={(d, editando) => ({ ...(editando ? {} : { empresa_id: e }), nombre: d.nombre, padre_id: nulo(d.padre_id) })}
                formulario={(register, editando) => (
                  <>
                    <Campo etiqueta="Nombre">
                      <Entrada required {...register("nombre")} />
                    </Campo>
                    <Campo etiqueta="Depende de">
                      <Seleccion {...register("padre_id")}>
                        <option value="">Ninguna (nivel superior)</option>
                        {areas.filter((a) => a.id !== editando?.id).map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}
                      </Seleccion>
                    </Campo>
                  </>
                )}
              />
            ),
          },
          {
            id: "sedes",
            titulo: "Sedes",
            contenido: (
              <Catalogo<Sede>
                ruta="/organizacion/sedes"
                titulo="sede"
                filas={sedes}
                invalidar={inv("/organizacion/sedes")}
                columnas={[
                  { titulo: "Sede", celda: (x) => <span className="font-medium">{x.nombre}</span> },
                  { titulo: "Municipio (DANE)", celda: (x) => x.municipio_dane },
                  { titulo: "Dirección", celda: (x) => x.direccion ?? "—" },
                ]}
                valoresIniciales={(x) => ({ nombre: x?.nombre ?? "", municipio_dane: x?.municipio_dane ?? "", direccion: x?.direccion ?? "" })}
                aEnviar={(d, editando) => ({ ...(editando ? {} : { empresa_id: e }), nombre: d.nombre, municipio_dane: d.municipio_dane, direccion: nulo(d.direccion) })}
                formulario={(register) => (
                  <>
                    <Campo etiqueta="Nombre">
                      <Entrada required {...register("nombre")} />
                    </Campo>
                    <Campo etiqueta="Código DANE del municipio" ayuda="5 dígitos, p. ej. 11001 para Bogotá.">
                      <Entrada required pattern="\d{5}" {...register("municipio_dane")} />
                    </Campo>
                    <Campo etiqueta="Dirección">
                      <Entrada {...register("direccion")} />
                    </Campo>
                  </>
                )}
              />
            ),
          },
          {
            id: "centros",
            titulo: "Centros de costo",
            contenido: (
              <Catalogo<CentroCosto>
                ruta="/organizacion/centros-costo"
                titulo="centro de costo"
                filas={centros}
                invalidar={inv("/organizacion/centros-costo")}
                columnas={[
                  { titulo: "Centro de costo", celda: (x) => <span className="font-medium">{x.nombre}</span> },
                  { titulo: "Código", celda: (x) => <span className="font-mono">{x.codigo}</span> },
                ]}
                valoresIniciales={(x) => ({ codigo: x?.codigo ?? "", nombre: x?.nombre ?? "" })}
                aEnviar={(d, editando) => (editando ? { nombre: d.nombre } : { empresa_id: e, codigo: d.codigo, nombre: d.nombre })}
                formulario={(register, editando) => (
                  <>
                    <Campo etiqueta="Código contable">
                      <Entrada required disabled={!!editando} {...register("codigo")} />
                    </Campo>
                    <Campo etiqueta="Nombre">
                      <Entrada required {...register("nombre")} />
                    </Campo>
                  </>
                )}
              />
            ),
          },
          { id: "empresas", titulo: "Empresas", contenido: pestanaEmpresas },
        ]}
      />
    </>
  );
}
