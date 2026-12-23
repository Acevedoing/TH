import {
  Field,
  Label,
  makeStyles,
  mergeClasses,
  renderInput_unstable,
  renderTextarea_unstable,
  Select,
  tokens,
  useFieldControlProps_unstable,
  useInput_unstable,
  useInputStyles_unstable,
  useTextarea_unstable,
  useTextareaStyles_unstable,
  type InputProps,
  type LabelProps,
  type TextareaProps,
} from "@fluentui/react-components";
import { forwardRef, type ComponentProps, type ReactNode } from "react";
import { Ayuda } from "./ayuda";

const MOVIL = "@media (max-width: 1023px)";

const useEstilos = makeStyles({
  control: { width: "100%", fontVariantNumeric: "tabular-nums", [MOVIL]: { minHeight: "44px" } },
  seleccion: { width: "100%", minWidth: "0", "& select": { minWidth: "0", textOverflow: "ellipsis", [MOVIL]: { height: "44px" } } },
  area: { width: "100%", minHeight: "80px", "& textarea": { maxHeight: "none", flexGrow: 1 } },
  oculta: { position: "absolute", width: "1px", height: "1px", overflow: "hidden", clipPath: "inset(50%)", whiteSpace: "nowrap" },
  rotulo: { display: "flex", alignItems: "center", columnGap: "2px" },
  etiqueta: { fontWeight: tokens.fontWeightMedium },
  campo: { alignContent: "start", gridTemplateColumns: "minmax(0, 1fr)" },
  archivo: {
    width: "100%",
    boxSizing: "border-box",
    minHeight: "32px",
    padding: "4px",
    border: `1px solid ${tokens.colorNeutralStroke1}`,
    borderRadius: tokens.borderRadiusMedium,
    fontFamily: tokens.fontFamilyBase,
    fontSize: tokens.fontSizeBase300,
  },
  casilla: { display: "flex", alignItems: "center", columnGap: "8px", fontSize: tokens.fontSizeBase300, cursor: "pointer", [MOVIL]: { minHeight: "44px" } },
  cuadro: { flexShrink: 0, width: "16px", height: "16px", accentColor: tokens.colorBrandBackground },
});

type EntradaProps = Omit<ComponentProps<"input">, "ref" | "size"> & { antes?: ReactNode };

/**
 * Los campos de Fluent guardan su propio valor cuando no reciben `value`, y así borrarían los valores
 * que react-hook-form escribe con register() o reset(). Sin `value`, aquí manda el elemento nativo.
 */
const EntradaFluent = forwardRef<HTMLInputElement, EntradaProps>(({ className, antes, autoFocus, ...props }, ref) => {
  const e = useEstilos();
  const estado = useInput_unstable(
    { ...props, autoFocus, contentBefore: antes, className: mergeClasses(e.control, className), "data-autofoco": autoFocus || undefined } as InputProps,
    ref,
  );
  if (props.value === undefined) {
    estado.input.value = undefined;
    estado.input.defaultValue = props.defaultValue;
  }
  useInputStyles_unstable(estado);
  return renderInput_unstable(estado);
});

const EntradaArchivo = forwardRef<HTMLInputElement, EntradaProps>(({ className, antes: _antes, ...props }, ref) => {
  const e = useEstilos();
  const control = useFieldControlProps_unstable(props, { supportsLabelFor: true, supportsRequired: true });
  return <input ref={ref} className={mergeClasses(e.archivo, className)} {...control} />;
});

/** `antes`: ícono o texto dentro del campo, a la izquierda. */
export const Entrada = forwardRef<HTMLInputElement, EntradaProps>((props, ref) =>
  props.type === "file" ? <EntradaArchivo ref={ref} {...props} /> : <EntradaFluent ref={ref} {...props} />,
);

/** Lista nativa con aspecto de Fluent: conserva el selector del celular. */
export const Seleccion = forwardRef<HTMLSelectElement, Omit<ComponentProps<"select">, "ref" | "size">>(({ className, ...props }, ref) => {
  const e = useEstilos();
  return <Select ref={ref} className={mergeClasses(e.seleccion, className)} {...props} />;
});

export const AreaTexto = forwardRef<HTMLTextAreaElement, Omit<ComponentProps<"textarea">, "ref">>(({ className, autoFocus, ...props }, ref) => {
  const e = useEstilos();
  const estado = useTextarea_unstable(
    { resize: "vertical", ...props, autoFocus, className: mergeClasses(e.area, className), "data-autofoco": autoFocus || undefined } as TextareaProps,
    ref,
  );
  if (props.value === undefined) {
    estado.textarea.value = undefined;
    estado.textarea.defaultValue = props.defaultValue;
  }
  useTextareaStyles_unstable(estado);
  return renderTextarea_unstable(estado);
});

/** `ayuda` queda tras el ícono «?»; los lectores de pantalla la leen con el campo. Usarla solo si el dato no se entiende sin ella. */
export function Campo({ etiqueta, error, ayuda, children, className }: { etiqueta: string; error?: string; ayuda?: string; children: ReactNode; className?: string }) {
  const e = useEstilos();
  return (
    <Field
      label={
        ayuda
          ? { children: (_: unknown, props: LabelProps) => <div className={e.rotulo}><Label {...props} className={mergeClasses(props.className, e.etiqueta)}>{etiqueta}</Label><Ayuda>{ayuda}</Ayuda></div> }
          : { children: etiqueta, className: e.etiqueta }
      }
      validationState={error ? "error" : "none"}
      validationMessage={error}
      hint={error || !ayuda ? undefined : { children: ayuda, className: e.oculta }}
      className={mergeClasses(e.campo, className)}
    >
      {children}
    </Field>
  );
}

/** Casilla nativa con el color de marca: funciona igual con register() y con `checked`. */
export const Casilla = forwardRef<HTMLInputElement, Omit<ComponentProps<"input">, "ref"> & { etiqueta: string }>(({ etiqueta, className, ...props }, ref) => {
  const e = useEstilos();
  return (
    <label className={mergeClasses(e.casilla, className)}>
      <input ref={ref} type="checkbox" className={e.cuadro} {...props} />
      {etiqueta}
    </label>
  );
});
