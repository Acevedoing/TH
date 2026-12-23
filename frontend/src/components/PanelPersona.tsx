import { Button, DrawerBody, DrawerHeader, DrawerHeaderTitle, makeStyles, OverlayDrawer, tokens } from "@fluentui/react-components";
import { DismissRegular, MailRegular, OpenRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import { Link } from "react-router-dom";
import { Iniciales } from "@/components/Iniciales";
import { BotonEnlace, Cargando, Dato, Insignia, movimientoPanel } from "@/components/ui";
import { api } from "@/lib/api";
import { antiguedad, cop, etiqueta, fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Persona, ResumenColaborador } from "@/lib/tipos";

const useEstilos = makeStyles({
  panel: { width: "min(440px, 100vw)", maxWidth: "none" },
  titulo: { fontFamily: "var(--font-titulo)", fontWeight: tokens.fontWeightBold, lineHeight: tokens.lineHeightBase500 },
});

/** Datos del panel que ya tiene la lista desde la que se abre (el resto llega con el resumen). */
type PersonaPanel = Pick<Persona, "id" | "nombre"> & Partial<Persona> & { jefe?: string };

/**
 * Resumen de una persona sin salir de la lista. Si la persona está en el alcance del usuario muestra su
 * contrato y el acceso al expediente; si no, solo los datos corporativos del directorio.
 */
export function PanelPersona({ id, persona, rutaPersona, alCerrar }: { id: string | null; persona?: PersonaPanel; rutaPersona: (id: string) => string; alCerrar: () => void }) {
  const e = useEstilos();
  const { me, puede } = useSesion();
  // Conserva el contenido mientras el panel se desliza al cerrarse.
  const ultima = useRef<{ id: string; persona?: PersonaPanel } | null>(null);
  if (id) ultima.current = { id, persona };
  const actual = ultima.current;
  const alcance = !!actual && (me?.colaborador_id === actual.id || puede("colaboradores:leer", "equipo"));
  const resumen = useQuery({
    queryKey: ["resumen", actual?.id],
    queryFn: () => api<ResumenColaborador>(`/personas/${actual!.id}/resumen`),
    enabled: alcance && !!id,
    retry: false,
  });
  const r = resumen.data;
  const p = actual?.persona;
  const nombre = r?.nombre ?? p?.nombre ?? "Colaborador";
  const jefeId = r?.jefe_id ?? p?.jefe_id;
  const jefe = r?.jefe ?? p?.jefe;

  return (
    <OverlayDrawer surfaceMotion={movimientoPanel} open={!!id} onOpenChange={(_, d) => !d.open && alCerrar()} position="end" className={e.panel} aria-label={`Resumen de ${nombre}`}>
      <DrawerHeader>
        <DrawerHeaderTitle heading={{ as: "h2", className: e.titulo }} action={<Button appearance="subtle" icon={<DismissRegular />} aria-label="Cerrar" onClick={alCerrar} />}>
          {nombre}
        </DrawerHeaderTitle>
      </DrawerHeader>
      <DrawerBody data-persona>
        <div className="mb-5 flex items-center gap-3">
          <Iniciales nombre={nombre} tamano={56} />
          <div className="min-w-0 space-y-1 text-sm">
            <p>{r?.cargo ?? p?.cargo ?? "Sin contrato vigente"}</p>
            {r && <Insignia tono={r.estado === "activo" ? "exito" : r.estado === "aspirante" ? "info" : "neutro"}>{etiqueta(r.estado)}</Insignia>}
          </div>
        </div>
        {(r || p?.email_corporativo) && (
          <div className="mb-5 flex flex-wrap gap-2">
            {r && <BotonEnlace a={`/colaboradores/${r.id}`} conAvatar><OpenRegular /> Abrir expediente</BotonEnlace>}
            {p?.email_corporativo && <BotonEnlace a={`mailto:${p.email_corporativo}`} variante="secundario"><MailRegular /> Escribir</BotonEnlace>}
          </div>
        )}
        {resumen.isLoading ? <Cargando /> : (
          <dl className="grid grid-cols-2 gap-x-4 gap-y-4 pb-6">
            <Dato titulo="Área">{r?.area ?? p?.area}</Dato>
            <Dato titulo="Sede">{r?.sede ?? p?.sede}</Dato>
            <Dato titulo="Jefe inmediato">{jefe && jefeId ? <Link to={rutaPersona(jefeId)} className="text-marca-700 hover:underline">{jefe}</Link> : null}</Dato>
            {p?.email_corporativo && <div className="col-span-2 break-words"><Dato titulo="Correo corporativo">{p.email_corporativo}</Dato></div>}
            {r && (
              <>
                <Dato titulo="Antigüedad">{antiguedad(r.antiguedad_meses)}</Dato>
                <Dato titulo="Ingreso">{r.ingreso ? fecha(r.ingreso) : null}</Dato>
                {r.retiro && <Dato titulo="Retiro">{fecha(r.retiro)}</Dato>}
                <Dato titulo="Contrato">{r.tipo_contrato && `${r.tipo_contrato}${r.fin_contrato ? ` hasta ${fecha(r.fin_contrato)}` : ""}`}</Dato>
                {r.salario && <Dato titulo="Salario">{cop(r.salario)}</Dato>}
                {r.firmas_pendientes > 0 && <Dato titulo="Por firmar"><Insignia tono="aviso">{`${r.firmas_pendientes} documento${r.firmas_pendientes === 1 ? "" : "s"}`}</Insignia></Dato>}
                {r.certificados_formacion > 0 && <Dato titulo="Certificados de formación">{r.certificados_formacion}</Dato>}
              </>
            )}
          </dl>
        )}
      </DrawerBody>
    </OverlayDrawer>
  );
}
