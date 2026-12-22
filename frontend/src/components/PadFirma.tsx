import { EraserRegular } from "@fluentui/react-icons";
import { useEffect, useRef, useState } from "react";
import { Boton } from "./ui";

/** Lienzo para la firma manuscrita (mouse, lápiz o dedo). Devuelve un PNG en data URL o null si está vacío. */
export function PadFirma({ alCambiar }: { alCambiar: (png: string | null) => void }) {
  const lienzo = useRef<HTMLCanvasElement>(null);
  const dibujando = useRef(false);
  const tieneTrazo = useRef(false);
  const [vacio, setVacio] = useState(true);

  useEffect(() => {
    const c = lienzo.current!;
    const escala = window.devicePixelRatio || 1;
    c.width = c.offsetWidth * escala;
    c.height = c.offsetHeight * escala;
    const ctx = c.getContext("2d")!;
    ctx.scale(escala, escala);
    ctx.lineWidth = 2.2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#0f172a";
  }, []);

  const punto = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = e.currentTarget;
    const r = c.getBoundingClientRect();
    const escala = window.devicePixelRatio || 1;
    // El lienzo conserva su tamaño inicial: si el celular se gira, se ajusta el punto al ancho que se ve.
    return [((e.clientX - r.left) * c.width) / escala / r.width, ((e.clientY - r.top) * c.height) / escala / r.height] as const;
  };

  const iniciar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    dibujando.current = true;
    const ctx = e.currentTarget.getContext("2d")!;
    ctx.beginPath();
    ctx.moveTo(...punto(e));
  };

  const mover = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!dibujando.current) return;
    const ctx = e.currentTarget.getContext("2d")!;
    ctx.lineTo(...punto(e));
    ctx.stroke();
    tieneTrazo.current = true;
    setVacio(false);
  };

  const terminar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!dibujando.current) return;
    dibujando.current = false;
    // Ref y no estado: en el primer trazo el estado `vacio` de este render aún es true.
    if (tieneTrazo.current) alCambiar(e.currentTarget.toDataURL("image/png"));
  };

  const limpiar = () => {
    const c = lienzo.current!;
    c.getContext("2d")!.clearRect(0, 0, c.width, c.height);
    tieneTrazo.current = false;
    setVacio(true);
    alCambiar(null);
  };

  return (
    <div>
      <div className="relative rounded-md border-2 border-dashed border-slate-300 bg-white">
        <canvas
          ref={lienzo}
          className="h-40 w-full touch-none cursor-crosshair"
          onPointerDown={iniciar}
          onPointerMove={mover}
          onPointerUp={terminar}
          onPointerLeave={terminar}
          onPointerCancel={terminar}
          aria-label="Área para firmar"
        />
        {vacio && <span className="pointer-events-none absolute inset-0 grid place-items-center text-sm text-slate-500">Firme aquí con el dedo o el mouse</span>}
        <div className="pointer-events-none absolute inset-x-6 bottom-8 border-b border-slate-300" />
      </div>
      <Boton type="button" tamano="sm" variante="fantasma" className="mt-1!" onClick={limpiar} disabled={vacio}>
        <EraserRegular /> Borrar y repetir
      </Boton>
    </div>
  );
}
