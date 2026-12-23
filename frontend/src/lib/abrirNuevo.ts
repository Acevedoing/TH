import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

/** Estado del diálogo «Nuevo…» de una pantalla: también se abre al llegar desde un acceso de Inicio (`state: { nuevo: true }`). */
export function useAbrirNuevo() {
  const { state, search } = useLocation();
  const navegar = useNavigate();
  const pedido = !!(state as { nuevo?: boolean } | null)?.nuevo;
  const [abierto, setAbierto] = useState(pedido);
  // Se consume una sola vez: al recargar o volver atrás el diálogo no se abre de nuevo.
  useEffect(() => {
    if (pedido) navegar({ search }, { replace: true, state: null });
  }, [pedido, navegar, search]);
  return [abierto, setAbierto] as const;
}
