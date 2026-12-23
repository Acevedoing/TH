import { makeStyles, mergeClasses, MessageBar, MessageBarBody, MessageBarTitle, shorthands, Skeleton, SkeletonItem, tokens } from "@fluentui/react-components";
import type { ComponentProps, ReactNode } from "react";
import { detallesError, mensajeError } from "@/lib/consultas";
import { cn } from "@/lib/formato";
import { Ayuda } from "./ayuda";

const useEstilos = makeStyles({
  insignia: {
    display: "inline-flex",
    alignItems: "center",
    minHeight: "20px",
    padding: "0 8px",
    borderRadius: tokens.borderRadiusCircular,
    border: "1px solid transparent",
    fontSize: tokens.fontSizeBase200,
    lineHeight: tokens.lineHeightBase200,
    fontWeight: tokens.fontWeightMedium,
    whiteSpace: "nowrap",
  },
  neutro: { color: tokens.colorNeutralForeground2, backgroundColor: tokens.colorNeutralBackground4 },
  exito: { color: tokens.colorStatusSuccessForeground1, backgroundColor: tokens.colorStatusSuccessBackground1, ...shorthands.borderColor(tokens.colorStatusSuccessBorder1) },
  aviso: { color: tokens.colorStatusWarningForeground1, backgroundColor: tokens.colorStatusWarningBackground1, ...shorthands.borderColor(tokens.colorStatusWarningBorder1) },
  peligro: { color: tokens.colorStatusDangerForeground1, backgroundColor: tokens.colorStatusDangerBackground1, ...shorthands.borderColor(tokens.colorStatusDangerBorder1) },
  info: { color: tokens.colorBrandForeground2, backgroundColor: tokens.colorBrandBackground2, ...shorthands.borderColor(tokens.colorBrandStroke2) },
  lista: { margin: "4px 0 0", paddingLeft: "16px", listStyleType: "disc" },
  datoTitulo: { color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, fontWeight: tokens.fontWeightMedium },
  dato: { margin: "2px 0 0", fontSize: tokens.fontSizeBase300, fontVariantNumeric: "tabular-nums" },
});

/** Superficie blanca de borde fino y sombra mínima. Es un contenedor: admite clases de estructura. */
export function Tarjeta({ className, ...props }: ComponentProps<"div">) {
  return <div className={cn("rounded-xl border border-gray-200/70 bg-white shadow-[0_1px_2px_rgb(0_0_0/0.04)]", className)} {...props} />;
}

/** `descripcion` es solo para datos (fechas, cantidades), nunca para explicar la pantalla; lo técnico va en `ayuda`. */
export function EncabezadoPagina({ titulo, descripcion, ayuda, acciones }: { titulo: string; descripcion?: string; ayuda?: string; acciones?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3 lg:flex-nowrap">
      <div className="min-w-0">
        <div className="flex items-center gap-1">
          <h1 className="text-xl text-slate-900">{titulo}</h1>
          {ayuda && <Ayuda>{ayuda}</Ayuda>}
        </div>
        {descripcion && <p className="mt-0.5 text-sm text-slate-600">{descripcion}</p>}
      </div>
      {acciones && <div className="flex flex-wrap items-center gap-2 lg:shrink-0">{acciones}</div>}
    </div>
  );
}

type Tono = "neutro" | "exito" | "aviso" | "peligro" | "info";

/** Etiqueta de estado. Es un <span> para poder ir dentro de un párrafo (Badge de Fluent es un <div>). */
export function Insignia({ tono, className, ...props }: ComponentProps<"span"> & { tono?: Tono | null }) {
  const e = useEstilos();
  return <span className={mergeClasses(e.insignia, e[tono ?? "neutro"], className)} {...props} />;
}

export function AlertaError({ error }: { error: unknown }) {
  const e = useEstilos();
  if (!error) return null;
  const detalles = detallesError(error);
  return (
    <MessageBar intent="error" layout="multiline" role="alert">
      <MessageBarBody>
        <MessageBarTitle>{mensajeError(error)}</MessageBarTitle>
        {detalles.length > 0 && (
          <ul className={e.lista}>
            {detalles.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        )}
      </MessageBarBody>
    </MessageBar>
  );
}

/** Mensaje fijo en la pantalla: advertencia, información o confirmación (los errores van en AlertaError). */
export function Aviso({ tono = "aviso", children }: { tono?: "aviso" | "info" | "exito"; children: ReactNode }) {
  return (
    <MessageBar intent={tono === "aviso" ? "warning" : tono === "exito" ? "success" : "info"} layout="multiline">
      <MessageBarBody>{children}</MessageBarBody>
    </MessageBar>
  );
}

/** Silueta de carga para una pantalla o tarjeta. */
export function Cargando({ texto = "Cargando…" }: { texto?: string }) {
  return (
    <Skeleton aria-label={texto}>
      <div className="space-y-3 p-6">
        <SkeletonItem size={20} style={{ width: "35%" }} />
        <SkeletonItem />
        <SkeletonItem />
        <SkeletonItem style={{ width: "70%" }} />
      </div>
    </Skeleton>
  );
}

export function PieFormulario({ children }: { children: ReactNode }) {
  return <div className="mt-5 flex flex-wrap justify-end gap-2">{children}</div>;
}

export function Dato({ titulo, children }: { titulo: string; children: ReactNode }) {
  const e = useEstilos();
  return (
    <div>
      <dt className={e.datoTitulo}>{titulo}</dt>
      <dd className={e.dato}>{children || "—"}</dd>
    </div>
  );
}
