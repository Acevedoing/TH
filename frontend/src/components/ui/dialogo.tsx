import { Button, Dialog, DialogBody, DialogContent, DialogSurface, DialogTitle, makeStyles, Tab, TabList, Text, tokens } from "@fluentui/react-components";
import { DismissRegular } from "@fluentui/react-icons";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { Ayuda } from "./ayuda";
import { Seleccion } from "./campos";
import { movimientoDialogo } from "./movimiento";

const useEstilos = makeStyles({
  superficie: { "@media (max-width: 479px)": { padding: "16px" } },
  titulo: { fontFamily: "var(--font-titulo)", fontWeight: tokens.fontWeightBold, fontSize: tokens.fontSizeBase500 },
  descripcion: { display: "block", marginBottom: "12px", color: tokens.colorNeutralForeground3 },
  pestana: { whiteSpace: "nowrap", "@media (max-width: 1023px)": { minHeight: "44px" } },
});

const ANCHOS = { md: 448, lg: 512, xl: 576, "2xl": 672, "3xl": 768 } as const;

export function Dialogo({
  abierto,
  alCambiar,
  titulo,
  descripcion,
  ayuda,
  children,
  ancho = "lg",
}: {
  abierto: boolean;
  alCambiar: (abierto: boolean) => void;
  titulo: string;
  /** Solo datos o una consecuencia que no se puede deshacer. */
  descripcion?: string;
  /** Aclaración tras el ícono «?». */
  ayuda?: string;
  children: ReactNode;
  ancho?: keyof typeof ANCHOS;
}) {
  const e = useEstilos();
  const superficie = useRef<HTMLDivElement>(null);
  // Fluent enfoca el primer elemento (el botón Cerrar); se respeta el que pidió autoFocus.
  useEffect(() => {
    if (abierto) superficie.current?.querySelector<HTMLElement>("[data-autofoco]")?.focus();
  }, [abierto]);
  // Al cerrar, el foco vuelve a donde estaba. Fluent solo lo hace con `DialogTrigger`; sin esto, un diálogo abierto debajo queda oculto para los lectores de pantalla.
  const origen = useRef<HTMLElement | null>(null);
  if (abierto && !origen.current) origen.current = document.activeElement as HTMLElement | null;
  useEffect(() => {
    if (abierto || !origen.current) return;
    const previo = origen.current;
    origen.current = null;
    // Después de la animación de salida, y solo si nadie más tomó el foco.
    const t = setTimeout(() => {
      if (previo.isConnected && (!document.activeElement || document.activeElement === document.body)) previo.focus();
    }, 180);
    return () => clearTimeout(t);
  }, [abierto]);
  return (
    <Dialog surfaceMotion={movimientoDialogo} open={abierto} onOpenChange={(_, d) => alCambiar(d.open)}>
      <DialogSurface ref={superficie} className={e.superficie} style={{ maxWidth: ANCHOS[ancho] }}>
        <DialogBody>
          <DialogTitle className={e.titulo} action={<>{ayuda && <Ayuda>{ayuda}</Ayuda>}<Button appearance="subtle" aria-label="Cerrar" icon={<DismissRegular />} onClick={() => alCambiar(false)} /></>}>
            {titulo}
          </DialogTitle>
          <DialogContent>
            {descripcion && <Text className={e.descripcion}>{descripcion}</Text>}
            {children}
          </DialogContent>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

interface Pestana {
  id: string;
  titulo: string;
  contenido: ReactNode;
}

/**
 * `lateral`: para muchas secciones; menú vertical en escritorio y lista desplegable en el celular.
 * `parametro`: guarda la pestaña en la dirección, para volver a ella con «Atrás» o compartir el enlace.
 */
export function Pestanas({ pestanas, inicial, lateral = false, parametro }: { pestanas: Pestana[]; inicial?: string; lateral?: boolean; parametro?: string }) {
  const e = useEstilos();
  const base = useId();
  const [parametros, setParametros] = useSearchParams();
  const [local, setLocal] = useState(inicial ?? pestanas[0]?.id);
  const elegida = (parametro && parametros.get(parametro)) || local;
  const actual = pestanas.find((p) => p.id === elegida) ?? pestanas[0];
  const barra = useRef<HTMLDivElement>(null);
  const activa = actual?.id;
  // En el celular la pestaña abierta desde un enlace puede quedar fuera de la vista.
  useEffect(() => {
    const caja = barra.current;
    const tab = caja?.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
    if (!caja || !tab) return;
    const c = caja.getBoundingClientRect();
    const t = tab.getBoundingClientRect();
    if (t.right > c.right) caja.scrollLeft += t.right - c.right;
    else if (t.left < c.left) caja.scrollLeft -= c.left - t.left;
  }, [activa]);
  if (!actual) return null;
  if (pestanas.length === 1) return <>{actual.contenido}</>;
  const elegir = (id: string) => {
    setLocal(id);
    if (!parametro) return;
    setParametros(
      (previos) => {
        const nuevos = new URLSearchParams(previos);
        nuevos.set(parametro, id);
        return nuevos;
      },
      { replace: true },
    );
  };
  const lista = (
    <TabList vertical={lateral} selectedValue={actual.id} onTabSelect={(_, d) => elegir(String(d.value))}>
      {pestanas.map((p) => (
        <Tab key={p.id} id={`${base}-${p.id}`} value={p.id} className={e.pestana} aria-controls={p.id === actual.id ? `${base}-panel` : undefined}>
          {p.titulo}
        </Tab>
      ))}
    </TabList>
  );
  const panel = (
    <div key={actual.id} role="tabpanel" id={`${base}-panel`} aria-label={actual.titulo} className="min-w-0 flex-1">
      {actual.contenido}
    </div>
  );
  if (lateral) {
    return (
      <div className="lg:flex lg:gap-6">
        <div className="hidden w-44 shrink-0 lg:block">
          <div className="sticky top-16">{lista}</div>
        </div>
        <div className="mb-4 lg:hidden">
          <Seleccion value={actual.id} onChange={(ev) => elegir(ev.target.value)} aria-label="Sección">
            {pestanas.map((p) => (
              <option key={p.id} value={p.id}>
                {p.titulo}
              </option>
            ))}
          </Seleccion>
        </div>
        {panel}
      </div>
    );
  }
  return (
    <>
      <div ref={barra} className="mb-4 overflow-x-auto border-b border-[#e0e0e0]">{lista}</div>
      {panel}
    </>
  );
}
