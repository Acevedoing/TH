import { useEffect, useState } from "react";
import { AreaTexto, Boton, Campo, Dialogo, Entrada, PieFormulario } from "./ui";

/**
 * Diálogos propios en lugar de window.confirm / window.prompt: mismo estilo que la plataforma,
 * validación de campos y accesibles con teclado. Se usan de forma imperativa:
 *
 *   if (await confirmar({ titulo: "¿Anular?", peligro: true })) anular.mutate(id);
 *   const datos = await pedir({ titulo: "Evidencia", campos: [{ nombre: "evidencia", etiqueta: "Evidencia" }] });
 */

export interface CampoPedido {
  nombre: string;
  etiqueta: string;
  tipo?: "texto" | "numero" | "area";
  requerido?: boolean;
  ayuda?: string;
  min?: number;
  max?: number;
  valor?: string;
}

interface Peticion {
  titulo: string;
  mensaje?: string;
  campos: CampoPedido[];
  accion: string;
  peligro: boolean;
  resolver: (valores: Record<string, string> | null) => void;
}

let abrir: ((p: Peticion) => void) | null = null;

export function confirmar(o: { titulo: string; mensaje?: string; accion?: string; peligro?: boolean }): Promise<boolean> {
  return new Promise((resolver) => {
    if (!abrir) return resolver(window.confirm(o.titulo));
    abrir({ titulo: o.titulo, mensaje: o.mensaje, campos: [], accion: o.accion ?? "Confirmar", peligro: !!o.peligro, resolver: (v) => resolver(v !== null) });
  });
}

export function pedir(o: { titulo: string; mensaje?: string; campos: CampoPedido[]; accion?: string }): Promise<Record<string, string> | null> {
  return new Promise((resolver) => {
    if (!abrir) return resolver(null);
    abrir({ titulo: o.titulo, mensaje: o.mensaje, campos: o.campos, accion: o.accion ?? "Guardar", peligro: false, resolver });
  });
}

function Contenido({ p, alTerminar }: { p: Peticion; alTerminar: (v: Record<string, string> | null) => void }) {
  const [valores, setValores] = useState<Record<string, string>>(() => Object.fromEntries(p.campos.map((c) => [c.nombre, c.valor ?? ""])));
  const invalido = p.campos.some((c) => {
    const v = (valores[c.nombre] ?? "").trim();
    if ((c.requerido ?? true) && !v) return true;
    if (c.tipo === "numero" && v) {
      const n = Number(v);
      return Number.isNaN(n) || (c.min !== undefined && n < c.min) || (c.max !== undefined && n > c.max);
    }
    return false;
  });
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!invalido) alTerminar(valores);
      }}
      className="space-y-3"
    >
      {p.mensaje && <p className="text-sm text-slate-600">{p.mensaje}</p>}
      {p.campos.map((c, i) => (
        <Campo key={c.nombre} etiqueta={c.etiqueta} ayuda={c.ayuda}>
          {c.tipo === "area" ? (
            <AreaTexto autoFocus={i === 0} value={valores[c.nombre]} onChange={(e) => setValores({ ...valores, [c.nombre]: e.target.value })} />
          ) : (
            <Entrada
              autoFocus={i === 0}
              type={c.tipo === "numero" ? "number" : "text"}
              min={c.min}
              max={c.max}
              step="any"
              value={valores[c.nombre]}
              onChange={(e) => setValores({ ...valores, [c.nombre]: e.target.value })}
            />
          )}
        </Campo>
      ))}
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={() => alTerminar(null)}>Cancelar</Boton>
        <Boton type="submit" variante={p.peligro ? "peligro" : "primario"} disabled={invalido} autoFocus={!p.campos.length}>{p.accion}</Boton>
      </PieFormulario>
    </form>
  );
}

/** Se monta una vez en la aplicación; atiende las llamadas a confirmar() y pedir(). */
export function ProveedorDialogos() {
  const [peticion, setPeticion] = useState<Peticion | null>(null);
  useEffect(() => {
    abrir = setPeticion;
    return () => {
      abrir = null;
    };
  }, []);
  const terminar = (v: Record<string, string> | null) => {
    peticion?.resolver(v);
    setPeticion(null);
  };
  return (
    <Dialogo abierto={!!peticion} alCambiar={(abierto) => !abierto && terminar(null)} titulo={peticion?.titulo ?? ""} ancho="max-w-md">
      {peticion && <Contenido key={peticion.titulo} p={peticion} alTerminar={terminar} />}
    </Dialogo>
  );
}
