import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { AlertaError, Boton, EncabezadoPagina, Entrada, Insignia, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { contar, fechaHora } from "@/lib/formato";
import type { Cambio, Pagina } from "@/lib/tipos";

const TONO: Record<string, "exito" | "info" | "aviso" | "peligro"> = { INSERT: "exito", UPDATE: "info", SOFT_DELETE: "aviso", DELETE: "peligro" };
const OPERACION: Record<string, string> = { INSERT: "Creación", UPDATE: "Cambio", SOFT_DELETE: "Eliminación", DELETE: "Borrado físico" };

const valor = (v: unknown) => (v === null || v === undefined || v === "" ? "vacío" : typeof v === "object" ? JSON.stringify(v) : String(v));

function Diferencias({ c }: { c: Cambio }) {
  const claves = Object.keys(c.despues ?? c.antes ?? {});
  return (
    <>
    <dl className="grid max-w-xl grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-xs">
      {claves.slice(0, 8).map((k) => (
        <div key={k} className="contents">
          <dt className="font-mono text-slate-500">{k}</dt>
          <dd className="break-words md:truncate" title={valor((c.despues ?? c.antes)?.[k])}>
            {c.operacion === "UPDATE" && valor(c.antes?.[k]) !== "vacío" && <span className="text-red-600 line-through">{valor(c.antes?.[k])}</span>}{" "}
            <span>{valor((c.despues ?? c.antes)?.[k])}</span>
          </dd>
        </div>
      ))}
    </dl>
    {claves.length > 8 && <p className="text-xs text-slate-500">y {contar(claves.length - 8, "campo")} más</p>}
    </>
  );
}

export function Auditoria() {
  const [tabla, setTabla] = useState("");
  const [pagina, setPagina] = useState(1);
  const cambios = useQuery({
    queryKey: ["auditoria", tabla, pagina],
    queryFn: () => api<Pagina<Cambio>>("/auditoria", { query: { tabla, pagina, tamano: 50 } }),
  });
  const total = cambios.data?.total ?? 0;

  return (
    <>
      <EncabezadoPagina titulo="Auditoría" descripcion="Registro de todos los cambios. Los datos cifrados y las contraseñas aparecen enmascarados." />
      <Tarjeta>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-3">
          <Entrada
            className="sm:max-w-xs!"
            aria-label="Filtrar por tabla"
            placeholder="Tabla (p. ej. contratos.contrato)"
            value={tabla}
            onChange={(e) => {
              setTabla(e.target.value);
              setPagina(1);
            }}
          />
          <span className="ml-auto text-xs text-slate-500">{contar(total, "registro")}</span>
          <Boton tamano="sm" variante="secundario" disabled={pagina === 1} onClick={() => setPagina((p) => p - 1)}>Anterior</Boton>
          <Boton tamano="sm" variante="secundario" disabled={pagina * 50 >= total} onClick={() => setPagina((p) => p + 1)}>Siguiente</Boton>
        </div>
        <AlertaError error={cambios.error} />
        <Tabla
          filas={cambios.data?.items}
          cargando={cambios.isLoading}
          clave={(c) => c.id}
          columnas={[
            { titulo: "Fecha", className: "whitespace-nowrap", celda: (c) => fechaHora(c.ocurrido_at) },
            { titulo: "Operación", celda: (c) => <Insignia tono={TONO[c.operacion]}>{OPERACION[c.operacion] ?? c.operacion}</Insignia> },
            { titulo: "Tabla", celda: (c) => <span className="font-mono text-xs">{c.tabla}</span> },
            { titulo: "Cambios", celda: (c) => <Diferencias c={c} /> },
            { titulo: "Usuario / IP", celda: (c) => <span className="font-mono text-xs text-slate-500">{c.usuario_id?.slice(0, 8) ?? "Sistema"}{c.ip && ` · ${c.ip}`}</span> },
          ]}
        />
      </Tarjeta>
    </>
  );
}
