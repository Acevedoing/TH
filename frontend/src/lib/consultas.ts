import { useMutation, useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, ApiError } from "./api";
import type { Area, Cargo, CentroCosto, EntidadSS, Sede } from "./tipos";

/** Mutación con aviso de éxito/error e invalidación de las consultas afectadas. */
export function useAccion<V, R = unknown>(
  fn: (variables: V) => Promise<R>,
  { exito, invalidar = [] }: { exito?: string; invalidar?: QueryKey[] } = {},
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: async () => {
      await Promise.all(invalidar.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
      if (exito) toast.success(exito);
    },
  });
}

export function mensajeError(error: unknown) {
  return error instanceof Error ? error.message : "Error inesperado";
}

/** Detalle de reglas incumplidas que devuelve el backend (p. ej. validación normativa del contrato). */
export function detallesError(error: unknown): string[] {
  if (error instanceof ApiError && Array.isArray(error.detalle) && error.detalle.every((d) => typeof d === "string")) {
    return error.detalle as string[];
  }
  return [];
}

export function useCatalogoOrganizacion(empresaId: string | undefined) {
  const opciones = <T,>(ruta: string) => ({
    queryKey: [ruta, empresaId],
    queryFn: () => api<T[]>(ruta, { query: { empresa_id: empresaId } }),
    enabled: !!empresaId,
  });
  const sedes = useQuery(opciones<Sede>("/organizacion/sedes"));
  const areas = useQuery(opciones<Area>("/organizacion/areas"));
  const centros = useQuery(opciones<CentroCosto>("/organizacion/centros-costo"));
  const cargos = useQuery(opciones<Cargo>("/organizacion/cargos"));
  return {
    sedes: sedes.data ?? [],
    areas: areas.data ?? [],
    centros: centros.data ?? [],
    cargos: cargos.data ?? [],
  };
}

export function useEntidades() {
  return useQuery({ queryKey: ["entidades-ss"], queryFn: () => api<EntidadSS[]>("/entidades-ss") }).data ?? [];
}

export function nombrePor<T extends { id: string }>(lista: T[], id: string | null | undefined, campo: keyof T) {
  if (!id) return "—";
  const item = lista.find((x) => x.id === id);
  return item ? String(item[campo]) : "—";
}
