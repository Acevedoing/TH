import { useSyncExternalStore } from "react";
import { Toaster } from "sonner";

const consulta = window.matchMedia("(min-width: 1024px)");
const suscribir = (cb: () => void) => {
  consulta.addEventListener("change", cb);
  return () => consulta.removeEventListener("change", cb);
};

/** Avisos breves: abajo a la derecha en escritorio; arriba en el celular, para no tapar la barra inferior. */
export function Avisos() {
  const escritorio = useSyncExternalStore(suscribir, () => consulta.matches);
  return (
    <Toaster
      position={escritorio ? "bottom-right" : "top-center"}
      toastOptions={{ style: { fontFamily: "var(--fontFamilyBase)", border: "1px solid #E0E0E0" } }}
    />
  );
}
