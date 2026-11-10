import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import { useSesion } from "./sesion";
import type { Empresa } from "./tipos";

const CLAVE = "th.empresa";

interface EmpresaActiva {
  empresas: Empresa[];
  empresa: Empresa | null;
  seleccionar: (id: string) => void;
}

const Contexto = createContext<EmpresaActiva | null>(null);

function leerGuardada() {
  try {
    return localStorage.getItem(CLAVE);
  } catch {
    return null;
  }
}

/** Empresa (razón social) sobre la que se trabaja; casi todas las pantallas filtran por ella. */
export function ProveedorEmpresa({ children }: { children: ReactNode }) {
  const { puede } = useSesion();
  const { data: empresas = [] } = useQuery({
    queryKey: ["empresas"],
    queryFn: () => api<Empresa[]>("/organizacion/empresas"),
    enabled: puede("colaboradores:leer"),
  });
  const [id, setId] = useState<string | null>(leerGuardada);

  useEffect(() => {
    if (empresas.length && !empresas.some((e) => e.id === id)) setId(empresas[0].id);
  }, [empresas, id]);

  const seleccionar = (nuevo: string) => {
    setId(nuevo);
    try {
      localStorage.setItem(CLAVE, nuevo);
    } catch {
      /* sin almacenamiento: la selección dura solo esta pestaña */
    }
  };

  const empresa = empresas.find((e) => e.id === id) ?? null;
  return <Contexto.Provider value={{ empresas, empresa, seleccionar }}>{children}</Contexto.Provider>;
}

export function useEmpresa() {
  const ctx = useContext(Contexto);
  if (!ctx) throw new Error("useEmpresa debe usarse dentro de ProveedorEmpresa");
  return ctx;
}
