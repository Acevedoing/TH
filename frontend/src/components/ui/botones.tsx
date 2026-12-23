import { Button, makeStyles, mergeClasses, Spinner, tokens } from "@fluentui/react-components";
import { forwardRef, type ComponentProps, type ReactNode } from "react";
import { useHref, useLinkClickHandler } from "react-router-dom";

const MOVIL = "@media (max-width: 1023px)";

const useEstilos = makeStyles({
  base: {
    flexShrink: 0,
    columnGap: "6px",
    fontWeight: tokens.fontWeightMedium,
    whiteSpace: "nowrap",
    "& svg": { width: "16px", height: "16px", flexShrink: 0 },
    // Área táctil mínima en el celular.
    [MOVIL]: { minHeight: "44px" },
  },
  md: { minWidth: "72px" },
  sm: { minWidth: "auto", minHeight: "28px", fontWeight: tokens.fontWeightMedium },
  icono: { minWidth: "32px", minHeight: "32px", padding: "0", [MOVIL]: { minWidth: "44px" } },
  peligro: {
    color: tokens.colorNeutralForegroundOnBrand,
    backgroundColor: "#B10E1C",
    ":hover": { color: tokens.colorNeutralForegroundOnBrand, backgroundColor: "#960B18" },
    ":hover:active": { color: tokens.colorNeutralForegroundOnBrand, backgroundColor: "#6E0811" },
  },
  aprobar: {
    color: "#FFFFFF",
    backgroundColor: "#007A3D",
    ":hover": { color: "#FFFFFF", backgroundColor: "#006632" },
    ":hover:active": { color: "#FFFFFF", backgroundColor: "#005228" },
  },
});

const APARIENCIA = { primario: "primary", secundario: "secondary", fantasma: "subtle", peligro: "primary", aprobar: "primary" } as const;

interface BotonProps extends Omit<ComponentProps<"button">, "ref"> {
  /** `aprobar` (verde) es exclusivo de aprobar permisos, vacaciones, jornadas o nómina: use BotonAprobar. */
  variante?: keyof typeof APARIENCIA;
  tamano?: "md" | "sm" | "icono";
  cargando?: boolean;
}

export const Boton = forwardRef<HTMLButtonElement, BotonProps>(
  ({ className, variante = "primario", tamano = "md", cargando, children, disabled, type = "submit", autoFocus, ...props }, ref) => {
    const e = useEstilos();
    const inactivo = disabled || cargando;
    return (
      <Button
        ref={ref}
        // Como en HTML: dentro de un formulario envía, salvo que se indique type="button".
        type={type}
        appearance={APARIENCIA[variante]}
        size={tamano === "sm" ? "small" : "medium"}
        disabled={inactivo}
        autoFocus={autoFocus}
        data-autofoco={autoFocus || undefined}
        className={mergeClasses(
          tamano === "md" && e.md,
          e.base,
          tamano === "sm" && e.sm,
          tamano === "icono" && e.icono,
          !inactivo && variante === "peligro" && e.peligro,
          !inactivo && variante === "aprobar" && e.aprobar,
          className,
        )}
        {...props}
      >
        {cargando && <Spinner size="extra-tiny" aria-hidden />}
        {children}
      </Button>
    );
  },
);

/** Botón verde para aprobar permisos, vacaciones, jornadas o nómina. */
export const BotonAprobar = forwardRef<HTMLButtonElement, Omit<BotonProps, "variante">>((props, ref) => <Boton ref={ref} variante="aprobar" {...props} />);

interface BotonEnlaceProps {
  a: string;
  /** Estado de la navegación, por ejemplo `{ nuevo: true }`. */
  estado?: unknown;
  variante?: "primario" | "secundario" | "fantasma";
  tamano?: "md" | "sm";
  /** Abre en otra pestaña (por ejemplo, el portal público). */
  nuevaPestana?: boolean;
  /** Nombre para lectores de pantalla y globo del navegador, si el enlace solo lleva un ícono. */
  nombre?: string;
  children: ReactNode;
  className?: string;
}

/** Enlace con aspecto de botón: navega dentro de la aplicación, o abre `mailto:` y direcciones externas. */
export function BotonEnlace({ a, estado, variante = "primario", tamano = "md", nuevaPestana, nombre, children, className }: BotonEnlaceProps) {
  const e = useEstilos();
  const externo = /^[a-z]+:/i.test(a);
  const interno = useHref(externo ? "/" : a);
  const navegar = useLinkClickHandler<HTMLAnchorElement>(externo ? "/" : a, { state: estado });
  return (
    <Button
      as="a"
      aria-label={nombre}
      title={nombre}
      href={externo ? a : interno}
      target={nuevaPestana ? "_blank" : undefined}
      rel={nuevaPestana ? "noreferrer" : undefined}
      onClick={externo || nuevaPestana ? undefined : (navegar as unknown as ComponentProps<"a">["onClick"])}
      appearance={APARIENCIA[variante]}
      size={tamano === "sm" ? "small" : "medium"}
      className={mergeClasses(e.md, e.base, tamano === "sm" && e.sm, className)}
    >
      {children}
    </Button>
  );
}
