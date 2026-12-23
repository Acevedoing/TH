import { makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text, tokens } from "@fluentui/react-components";
import type { KeyboardEvent, ReactNode } from "react";
import { Vacio, type Ilustracion } from "./vacio";

const MOVIL = "@media (max-width: 767px)";

const useEstilos = makeStyles({
  tabla: { tableLayout: "auto", fontVariantNumeric: "tabular-nums", [MOVIL]: { display: "block" } },
  encabezado: {
    backgroundColor: tokens.colorNeutralBackground2,
    // En el celular el nombre de la columna va junto a cada dato; el encabezado queda para lectores de pantalla.
    [MOVIL]: { position: "absolute", width: "1px", height: "1px", overflow: "hidden", clipPath: "inset(50%)" },
  },
  titulo: { padding: "0 16px", color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, fontWeight: tokens.fontWeightSemibold, whiteSpace: "nowrap" },
  tituloBoton: { paddingLeft: "0", paddingRight: "0", minHeight: "36px" },
  derecha: { justifyContent: "flex-end" },
  centro: { justifyContent: "center" },
  cuerpo: { [MOVIL]: { display: "block" } },
  fila: { ...shorthands.borderColor("#f3f4f6"), [MOVIL]: { display: "block", padding: "10px 12px" } },
  seleccionable: {
    cursor: "pointer",
    ":focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: "-2px" },
  },
  celda: {
    height: "auto",
    padding: "13px 16px",
    verticalAlign: "middle",
    [MOVIL]: {
      display: "grid",
      gridTemplateColumns: "minmax(88px, 34%) minmax(0, 1fr)",
      columnGap: "12px",
      width: "auto",
      padding: "3px 0",
      textAlign: "left",
      whiteSpace: "normal",
      overflowWrap: "anywhere",
      "::before": { content: "attr(data-titulo)", color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, lineHeight: tokens.lineHeightBase300 },
    },
  },
  // Primera columna: título de la tarjeta. Columna sin nombre: acciones a todo el ancho.
  completa: { [MOVIL]: { gridTemplateColumns: "minmax(0, 1fr)", "::before": { display: "none" } } },
  vacia: { [MOVIL]: { display: "none" } },
  contenido: { display: "contents", [MOVIL]: { display: "block", minWidth: 0 } },
  mensaje: { display: "block", padding: "24px", textAlign: "center", color: tokens.colorNeutralForeground3 },
});

export interface Columna<T> {
  titulo: string;
  celda: (fila: T) => ReactNode;
  className?: string;
  /** Acciones secundarias: con mouse aparecen al pasar por la fila o al llegar con el teclado; en pantallas táctiles siempre se ven. */
  revelar?: boolean;
}

const alineacion = (className?: string) => (className?.includes("text-right") ? "derecha" : className?.includes("text-center") ? "centro" : undefined);

/** Primeras columnas que llevan `CeldaPersona`. */
const PERSONA = new Set(["Colaborador", "Miembro", "Firmante", "Usuario"]);

/** Silueta con las mismas columnas de la tabla que se está cargando. */
function SiluetaTabla({ columnas, persona, filas = 5 }: { columnas: number; persona: boolean; filas?: number }) {
  return (
    <Skeleton aria-label="Cargando…" className="silueta">
      <div className="space-y-4 p-4">
        {Array.from({ length: filas }, (_, f) => (
          <div key={f} className="flex items-center gap-6">
            {persona && <div className="-mr-3"><SkeletonItem shape="circle" size={32} /></div>}
            {Array.from({ length: Math.min(columnas, 6) }, (_, c) => (
              <div key={c} className={c > 1 ? "hidden flex-1 md:block" : "flex-1"}>
                <SkeletonItem style={{ width: c === 0 ? "85%" : "60%" }} />
              </div>
            ))}
          </div>
        ))}
      </div>
    </Skeleton>
  );
}

/** Tabla en pantallas anchas; por debajo de 768 px cada fila se muestra como tarjeta. */
export function Tabla<T>({
  columnas,
  filas,
  clave,
  cargando,
  vacio = "Sin registros",
  ilustracion = "documento",
  accion,
  compacto,
  alSeleccionar,
}: {
  columnas: Columna<T>[];
  filas: T[] | undefined;
  clave: (fila: T) => string;
  cargando?: boolean;
  vacio?: string;
  ilustracion?: Ilustracion;
  /** Lo que sigue cuando no hay filas; solo si la persona puede hacerlo. */
  accion?: ReactNode;
  /** Dibujo pequeño, para tablas dentro de una pantalla con más contenido. */
  compacto?: boolean;
  alSeleccionar?: (fila: T) => void;
}) {
  const e = useEstilos();
  if (cargando) return <SiluetaTabla columnas={columnas.length} persona={PERSONA.has(columnas[0]?.titulo)} />;
  // Sin respuesta (error o consulta en espera) no se invita a crear nada.
  if (!filas) return <Text className={e.mensaje}>{vacio}</Text>;
  if (!filas.length) return <Vacio ilustracion={ilustracion} accion={accion} compacto={compacto}>{vacio}</Vacio>;
  return (
    <div className="overflow-x-auto">
      {/* Los roles van explícitos: con display:block el navegador deja de anunciar la tabla. */}
      <Table role="table" size="small" className={e.tabla}>
        <TableHeader role="rowgroup" className={e.encabezado}>
          <TableRow role="row">
            {columnas.map((c) => {
              const lado = alineacion(c.className);
              return (
                <TableHeaderCell key={c.titulo} role="columnheader" className={e.titulo} button={{ className: mergeClasses(e.tituloBoton, lado && e[lado]) }}>
                  {c.titulo}
                </TableHeaderCell>
              );
            })}
          </TableRow>
        </TableHeader>
        <TableBody role="rowgroup" className={mergeClasses(e.cuerpo, "escalonado")}>
          {filas.map((fila) => (
            <TableRow
              key={clave(fila)}
              role="row"
              className={mergeClasses(e.fila, alSeleccionar && e.seleccionable)}
              onClick={alSeleccionar ? () => alSeleccionar(fila) : undefined}
              tabIndex={alSeleccionar ? 0 : undefined}
              onKeyDown={
                alSeleccionar
                  ? (ev: KeyboardEvent) => {
                      if (ev.key === "Enter" && ev.target === ev.currentTarget) alSeleccionar(fila);
                    }
                  : undefined
              }
            >
              {columnas.map((c, i) => {
                const contenido = c.celda(fila);
                const vacia = contenido === null || contenido === undefined || contenido === false || contenido === "";
                return (
                  <TableCell key={c.titulo} role="cell" data-titulo={c.titulo} className={mergeClasses(e.celda, (i === 0 || !c.titulo) && e.completa, vacia && e.vacia, c.className)}>
                    <div className={e.contenido}>{c.revelar ? <div className="revelar">{contenido}</div> : contenido}</div>
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
