import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { alExpirar, api, establecerToken, refrescarSesion } from "./api";
import type { Alcance, Me, TokenOut } from "./tipos";

const ORDEN: Record<Alcance, number> = { propio: 0, equipo: 1, area: 2, sede: 3, empresa: 4 };

interface Sesion {
  me: Me | null;
  cargando: boolean;
  iniciar: (email: string, password: string) => Promise<Me>;
  cerrar: () => Promise<void>;
  recargar: () => Promise<Me>;
  /** Mismo criterio que el backend: el permiso con al menos ese alcance. */
  puede: (permiso: string, alcance?: Alcance) => boolean;
}

const Contexto = createContext<Sesion | null>(null);

export function ProveedorSesion({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [cargando, setCargando] = useState(true);
  const queryClient = useQueryClient();

  const recargar = useCallback(async () => {
    const datos = await api<Me>("/auth/me");
    setMe(datos);
    return datos;
  }, []);

  useEffect(() => {
    alExpirar(() => {
      establecerToken(null);
      setMe(null);
      queryClient.clear();
    });
    // Al abrir la app se intenta recuperar la sesión con la cookie de refresh.
    refrescarSesion()
      .then((ok) => (ok ? recargar() : null))
      .catch(() => null)
      .finally(() => setCargando(false));
  }, [queryClient, recargar]);

  const iniciar = useCallback(
    async (email: string, password: string) => {
      const token = await api<TokenOut>("/auth/login", { method: "POST", body: { email, password } });
      establecerToken(token.access_token);
      return recargar();
    },
    [recargar],
  );

  const cerrar = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      establecerToken(null);
      setMe(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const puede = useCallback(
    (permiso: string, alcance: Alcance = "propio") =>
      (me?.permisos[permiso] ?? []).some((a) => ORDEN[a] >= ORDEN[alcance]),
    [me],
  );

  const valor = useMemo(
    () => ({ me, cargando, iniciar, cerrar, recargar, puede }),
    [me, cargando, iniciar, cerrar, recargar, puede],
  );
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useSesion() {
  const ctx = useContext(Contexto);
  if (!ctx) throw new Error("useSesion debe usarse dentro de ProveedorSesion");
  return ctx;
}
