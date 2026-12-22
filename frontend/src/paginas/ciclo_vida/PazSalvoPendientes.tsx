import { useQuery } from "@tanstack/react-query";
import { AlertaError, Cargando, EncabezadoPagina, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import type { PazSalvo } from "@/lib/tipos";
import { TarjetaPazSalvo } from "./DetalleProceso";

/** Paz y salvo que el usuario puede firmar: todos con alcance empresa; un líder, los de su equipo. */
export function PazSalvoPendientes() {
  const pendientes = useQuery({ queryKey: ["paz-salvo-pendientes"], queryFn: () => api<PazSalvo[]>("/ciclo-vida/paz-salvo/pendientes") });
  return (
    <>
      <EncabezadoPagina titulo="Paz y salvo por firmar" descripcion="Retiros en curso que esperan su firma." />
      <AlertaError error={pendientes.error} />
      {pendientes.isLoading ? (
        <Cargando />
      ) : pendientes.data?.length ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {pendientes.data.map((p) => <TarjetaPazSalvo key={p.id} paz={p} abierto mostrarColaborador />)}
        </div>
      ) : pendientes.data && (
        <Tarjeta className="p-5 text-sm text-slate-600">No tiene paz y salvo pendientes.</Tarjeta>
      )}
    </>
  );
}
