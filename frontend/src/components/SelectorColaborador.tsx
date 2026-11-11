import { useQuery } from "@tanstack/react-query";
import { forwardRef, type ComponentProps } from "react";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import type { Colaborador, Pagina } from "@/lib/tipos";
import { Seleccion } from "./ui";

/** Lista de colaboradores activos de la empresa, dentro del alcance del usuario. */
export const SelectorColaborador = forwardRef<HTMLSelectElement, ComponentProps<"select">>((props, ref) => {
  const { empresa } = useEmpresa();
  const { data } = useQuery({
    queryKey: ["colaboradores", "selector", empresa?.id, "activo"],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, estado: "activo", tamano: 200 } }),
  });
  return (
    <Seleccion ref={ref} {...props}>
      <option value="">Seleccione…</option>
      {data?.items.map((c) => (
        <option key={c.id} value={c.id}>
          {c.apellidos} {c.nombres}
        </option>
      ))}
    </Seleccion>
  );
});

/** Colaboradores activos de la empresa (misma consulta que el selector) para listas de selección múltiple. */
export function useColaboradoresActivos() {
  const { empresa } = useEmpresa();
  const { data } = useQuery({
    queryKey: ["colaboradores", "selector", empresa?.id, "activo"],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, estado: "activo", tamano: 200 } }),
  });
  return data?.items ?? [];
}
