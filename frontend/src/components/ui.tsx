/** Componentes base (estilo shadcn/ui, sin dependencias de su CLI). */
import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { cva, type VariantProps } from "class-variance-authority";
import { AlertTriangle, Loader2, X } from "lucide-react";
import { forwardRef, type ComponentProps, type ReactNode } from "react";
import { detallesError, mensajeError } from "@/lib/consultas";
import { cn } from "@/lib/formato";

// ---------- botones y campos ----------

const variantesBoton = cva(
  "inline-flex items-center justify-center gap-1.5 rounded-md text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variante: {
        primario: "bg-marca-700 text-white hover:bg-marca-800",
        secundario: "border border-slate-300 bg-white text-slate-800 hover:bg-slate-100",
        fantasma: "text-slate-700 hover:bg-slate-100",
        peligro: "bg-red-600 text-white hover:bg-red-700",
      },
      tamano: { md: "h-9 px-3.5", sm: "h-8 px-2.5 text-xs", icono: "size-8" },
    },
    defaultVariants: { variante: "primario", tamano: "md" },
  },
);

export interface BotonProps extends ComponentProps<"button">, VariantProps<typeof variantesBoton> {
  cargando?: boolean;
}

export function Boton({ className, variante, tamano, cargando, children, disabled, ...props }: BotonProps) {
  return (
    <button
      className={cn(variantesBoton({ variante, tamano }), className)}
      disabled={disabled || cargando}
      {...props}
    >
      {cargando && <Loader2 className="animate-spin" />}
      {children}
    </button>
  );
}

const claseCampo =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-xs placeholder:text-slate-400 focus:border-marca-600 focus:outline-none focus:ring-2 focus:ring-marca-600/20 disabled:bg-slate-100 aria-invalid:border-red-500";

export const Entrada = forwardRef<HTMLInputElement, ComponentProps<"input">>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(claseCampo, "h-9", className)} {...props} />
));

export const Seleccion = forwardRef<HTMLSelectElement, ComponentProps<"select">>(({ className, ...props }, ref) => (
  <select ref={ref} className={cn(claseCampo, "h-9 pr-8", className)} {...props} />
));

export const AreaTexto = forwardRef<HTMLTextAreaElement, ComponentProps<"textarea">>(({ className, ...props }, ref) => (
  <textarea ref={ref} className={cn(claseCampo, "min-h-20", className)} {...props} />
));

export function Campo({
  etiqueta,
  error,
  ayuda,
  children,
  className,
}: {
  etiqueta: string;
  error?: string;
  ayuda?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("flex flex-col gap-1 text-sm", className)}>
      <span className="font-medium text-slate-700">{etiqueta}</span>
      {children}
      {error ? <span className="text-xs text-red-600">{error}</span> : ayuda && <span className="text-xs text-slate-500">{ayuda}</span>}
    </label>
  );
}

export function Casilla({ etiqueta, ...props }: ComponentProps<"input"> & { etiqueta: string }) {
  return (
    <label className="flex items-center gap-2 text-sm text-slate-700">
      <input type="checkbox" className="size-4 rounded border-slate-300 accent-marca-700" {...props} />
      {etiqueta}
    </label>
  );
}

// ---------- contenedores ----------

export function Tarjeta({ className, ...props }: ComponentProps<"div">) {
  return <div className={cn("rounded-lg border border-slate-200 bg-white shadow-xs", className)} {...props} />;
}

export function EncabezadoPagina({ titulo, descripcion, acciones }: { titulo: string; descripcion?: string; acciones?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">{titulo}</h1>
        {descripcion && <p className="mt-0.5 text-sm text-slate-500">{descripcion}</p>}
      </div>
      {acciones && <div className="flex flex-wrap gap-2">{acciones}</div>}
    </div>
  );
}

const variantesInsignia = cva("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap", {
  variants: {
    tono: {
      neutro: "bg-slate-100 text-slate-700",
      exito: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
      aviso: "bg-amber-50 text-amber-800 ring-1 ring-amber-200",
      peligro: "bg-red-50 text-red-700 ring-1 ring-red-200",
      info: "bg-marca-50 text-marca-800 ring-1 ring-marca-100",
    },
  },
  defaultVariants: { tono: "neutro" },
});

export function Insignia({ tono, className, ...props }: ComponentProps<"span"> & VariantProps<typeof variantesInsignia>) {
  return <span className={cn(variantesInsignia({ tono }), className)} {...props} />;
}

export function AlertaError({ error }: { error: unknown }) {
  if (!error) return null;
  const detalles = detallesError(error);
  return (
    <div role="alert" className="flex gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" />
      <div>
        <p className="font-medium">{mensajeError(error)}</p>
        {detalles.length > 0 && (
          <ul className="mt-1 list-disc pl-4">
            {detalles.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export function Cargando({ texto = "Cargando…" }: { texto?: string }) {
  return (
    <div className="flex items-center gap-2 p-6 text-sm text-slate-500">
      <Loader2 className="size-4 animate-spin" /> {texto}
    </div>
  );
}

// ---------- tabla densa ----------

export interface Columna<T> {
  titulo: string;
  celda: (fila: T) => ReactNode;
  className?: string;
}

export function Tabla<T>({
  columnas,
  filas,
  clave,
  cargando,
  vacio = "No hay registros.",
  alSeleccionar,
}: {
  columnas: Columna<T>[];
  filas: T[] | undefined;
  clave: (fila: T) => string;
  cargando?: boolean;
  vacio?: string;
  alSeleccionar?: (fila: T) => void;
}) {
  if (cargando) return <Cargando />;
  if (!filas?.length) return <p className="p-6 text-center text-sm text-slate-500">{vacio}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
            {columnas.map((c) => (
              <th key={c.titulo} className={cn("px-3 py-2", c.className)}>
                {c.titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {filas.map((fila) => (
            <tr
              key={clave(fila)}
              onClick={alSeleccionar ? () => alSeleccionar(fila) : undefined}
              className={cn(alSeleccionar && "cursor-pointer hover:bg-marca-50/60")}
            >
              {columnas.map((c) => (
                <td key={c.titulo} className={cn("px-3 py-2 align-top", c.className)}>
                  {c.celda(fila)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------- diálogo y pestañas ----------

export function Dialogo({
  abierto,
  alCambiar,
  titulo,
  descripcion,
  children,
  ancho = "max-w-lg",
}: {
  abierto: boolean;
  alCambiar: (abierto: boolean) => void;
  titulo: string;
  descripcion?: string;
  children: ReactNode;
  ancho?: string;
}) {
  return (
    <DialogPrimitive.Root open={abierto} onOpenChange={alCambiar}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-slate-900/40" />
        <DialogPrimitive.Content
          className={cn(
            "fixed left-1/2 top-1/2 z-50 max-h-[90vh] w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-lg bg-white p-5 shadow-xl",
            ancho,
          )}
        >
          <div className="mb-4 flex items-start justify-between gap-4">
            <div>
              <DialogPrimitive.Title className="text-base font-semibold">{titulo}</DialogPrimitive.Title>
              <DialogPrimitive.Description className={cn("text-sm text-slate-500", !descripcion && "sr-only")}>
                {descripcion ?? titulo}
              </DialogPrimitive.Description>
            </div>
            <DialogPrimitive.Close className="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Cerrar">
              <X className="size-4" />
            </DialogPrimitive.Close>
          </div>
          {children}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}

export function Pestanas({ pestanas, inicial }: { pestanas: { id: string; titulo: string; contenido: ReactNode }[]; inicial?: string }) {
  return (
    <TabsPrimitive.Root defaultValue={inicial ?? pestanas[0]?.id}>
      <TabsPrimitive.List className="mb-4 flex gap-1 overflow-x-auto border-b border-slate-200">
        {pestanas.map((p) => (
          <TabsPrimitive.Trigger
            key={p.id}
            value={p.id}
            className="-mb-px border-b-2 border-transparent px-3 py-2 text-sm font-medium whitespace-nowrap text-slate-500 hover:text-slate-800 data-[state=active]:border-marca-700 data-[state=active]:text-marca-800"
          >
            {p.titulo}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {pestanas.map((p) => (
        <TabsPrimitive.Content key={p.id} value={p.id}>
          {p.contenido}
        </TabsPrimitive.Content>
      ))}
    </TabsPrimitive.Root>
  );
}

export function PieFormulario({ children }: { children: ReactNode }) {
  return <div className="mt-5 flex justify-end gap-2">{children}</div>;
}

export function Dato({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{titulo}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{children || "—"}</dd>
    </div>
  );
}
