import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useEntidades } from "@/lib/consultas";
import { fecha, hoyISO } from "@/lib/formato";
import type { EntidadSS, Politica, TipoEntidad } from "@/lib/tipos";

const TIPOS: TipoEntidad[] = ["EPS", "AFP", "ARL", "CCF", "CESANTIAS"];

function NuevaPolitica({ alCerrar }: { alCerrar: () => void }) {
  const { register, handleSubmit } = useForm<{ numero_version: string; texto: string; vigente_desde: string }>({
    defaultValues: { vigente_desde: hoyISO() },
  });
  const crear = useAccion((d: object) => api("/habeas-data/politicas", { method: "POST", body: d }), {
    exito: "Política publicada",
    invalidar: [["politicas"]],
  });
  return (
    <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <Aviso>
        Al publicar una versión nueva, las autorizaciones de la versión anterior dejan de habilitar el registro de datos sensibles: cada colaborador debe autorizar de nuevo.
      </Aviso>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Versión"><Entrada required placeholder="1.0" {...register("numero_version")} /></Campo>
        <Campo etiqueta="Vigente desde"><Entrada type="date" required {...register("vigente_desde")} /></Campo>
      </div>
      <Campo etiqueta="Texto de la política" ayuda="Se guarda una huella SHA-256 como prueba de lo que el titular aceptó.">
        <AreaTexto required minLength={50} rows={10} {...register("texto")} />
      </Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Publicar</Boton>
      </PieFormulario>
    </form>
  );
}

function NuevaEntidad({ alCerrar }: { alCerrar: () => void }) {
  const { register, handleSubmit } = useForm<{ tipo: TipoEntidad; nit: string; nombre: string; codigo: string }>({ defaultValues: { tipo: "EPS" } });
  const crear = useAccion((d: { codigo: string }) => api("/entidades-ss", { method: "POST", body: { ...d, codigo: d.codigo || null } }), {
    exito: "Entidad registrada",
    invalidar: [["entidades-ss"]],
  });
  return (
    <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Tipo">
          <Seleccion {...register("tipo")}>{TIPOS.map((t) => <option key={t}>{t}</option>)}</Seleccion>
        </Campo>
        <Campo etiqueta="NIT"><Entrada required inputMode="numeric" {...register("nit")} /></Campo>
      </div>
      <Campo etiqueta="Nombre"><Entrada required {...register("nombre")} /></Campo>
      <Campo etiqueta="Código PILA (opcional)"><Entrada {...register("codigo")} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

export function HabeasData() {
  const [politica, setPolitica] = useState(false);
  const [entidad, setEntidad] = useState(false);
  const politicas = useQuery({ queryKey: ["politicas"], queryFn: () => api<Politica[]>("/habeas-data/politicas") });
  const entidades = useEntidades();
  const hoy = hoyISO();
  const vigente = [...(politicas.data ?? [])].filter((p) => p.vigente_desde <= hoy).sort((a, b) => b.vigente_desde.localeCompare(a.vigente_desde))[0];

  return (
    <>
      <EncabezadoPagina titulo="Habeas data y entidades" descripcion="Política de tratamiento de datos (Ley 1581/2012) y entidades de seguridad social." />
      {politicas.data && !vigente && (
        <div className="mb-4"><Aviso>No hay una política vigente: mientras tanto no se pueden registrar autorizaciones.</Aviso></div>
      )}
      <Pestanas
        parametro="ver"
        pestanas={[
          {
            id: "politicas",
            titulo: "Política de datos",
            contenido: (
              <Tarjeta>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 p-3">
                  <p className="text-sm text-slate-600">
                    {vigente ? <>Versión vigente: <strong>{vigente.numero_version}</strong></> : "Sin versión vigente"}
                  </p>
                  <Boton tamano="sm" onClick={() => setPolitica(true)}><AddRegular /> Nueva versión</Boton>
                </div>
                <Tabla
                  filas={politicas.data}
                  cargando={politicas.isLoading}
                  clave={(p) => p.id}
                  columnas={[
                    { titulo: "Versión", celda: (p) => <span className="font-medium">Versión {p.numero_version}</span> },
                    { titulo: "Vigente desde", celda: (p) => fecha(p.vigente_desde) },
                    { titulo: "Estado", celda: (p) => (p.id === vigente?.id ? <Insignia tono="exito">Vigente</Insignia> : p.vigente_desde > hoy ? <Insignia tono="info">Programada</Insignia> : <Insignia>Reemplazada</Insignia>) },
                    { titulo: "Huella (SHA-256)", celda: (p) => <span className="font-mono text-xs text-slate-500">{p.hash.slice(0, 16)}…</span> },
                  ]}
                />
              </Tarjeta>
            ),
          },
          {
            id: "entidades",
            titulo: "Entidades de seguridad social",
            contenido: (
              <Tarjeta>
                <div className="flex justify-end border-b border-slate-100 p-3">
                  <Boton tamano="sm" onClick={() => setEntidad(true)}><AddRegular /> Nueva entidad</Boton>
                </div>
                <Tabla<EntidadSS>
                  filas={entidades}
                  clave={(x) => x.id}
                  columnas={[
                    { titulo: "Entidad", celda: (x) => <span className="font-medium">{x.nombre}</span> },
                    { titulo: "Tipo", celda: (x) => <Insignia tono="info">{x.tipo === "CESANTIAS" ? "Cesantías" : x.tipo}</Insignia> },
                    { titulo: "NIT", celda: (x) => x.nit },
                    { titulo: "Código PILA", celda: (x) => x.codigo ?? "—" },
                  ]}
                />
              </Tarjeta>
            ),
          },
        ]}
      />
      <Dialogo abierto={politica} alCambiar={setPolitica} titulo="Nueva versión de la política" ancho="2xl">
        <NuevaPolitica alCerrar={() => setPolitica(false)} />
      </Dialogo>
      <Dialogo abierto={entidad} alCambiar={setEntidad} titulo="Nueva entidad">
        <NuevaEntidad alCerrar={() => setEntidad(false)} />
      </Dialogo>
    </>
  );
}
