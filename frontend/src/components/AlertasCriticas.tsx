import { Button, makeStyles, MessageBar, MessageBarActions, MessageBarBody, MessageBarTitle } from "@fluentui/react-components";
import { DismissRegular } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { BotonEnlace } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertasSst, AlertaVencimiento } from "@/lib/tipos";

/** Margen de práctica para avisar de un preaviso próximo a su límite; no es un valor legal. */
const DIAS_PREAVISO = 7;

// El texto se parte en varias líneas: en el celular no cabe junto a los botones.
const useEstilos = makeStyles({ barra: { minWidth: 0, whiteSpace: "normal", paddingTop: "6px", paddingBottom: "6px" } });

interface Alerta {
  clave: string;
  intencion: "error" | "warning";
  titulo: string;
  detalle: string;
  enlace: string;
}

function sumarDias(iso: string, dias: number) {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + dias);
  return d.toISOString().slice(0, 10);
}

const nombres = (lista: (string | null)[]) => {
  const n = [...new Set(lista.filter((x): x is string => !!x))];
  return n.length > 3 ? `${n.slice(0, 3).join(", ")} y ${n.length - 3} más` : n.join(", ");
};

function leer(clave: string): string[] {
  try {
    return JSON.parse(localStorage.getItem(clave) ?? "[]") as string[];
  } catch {
    return [];
  }
}

/** Avisos que no dan espera, según los permisos. Al cerrarlos vuelven al día siguiente, o antes si aparece un caso nuevo. */
export function AlertasCriticas({ contratos }: { contratos?: AlertaVencimiento[] }) {
  const e = useEstilos();
  const { me, puede } = useSesion();
  const { empresa } = useEmpresa();
  const almacen = `th.alertas.${me?.id}`;
  const [cerradas, setCerradas] = useState(() => leer(almacen));
  const sst = useQuery({
    queryKey: ["alertas-sst", empresa?.id],
    queryFn: () => api<AlertasSst>("/sst/alertas", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa && puede("examenes_medicos:gestionar", "empresa"),
  });

  const hoy = hoyISO();
  const sinPreaviso = (contratos ?? []).filter((a) => !a.preaviso_notificado_el);
  const vencidos = sinPreaviso.filter((a) => a.fecha_limite_preaviso < hoy);
  const proximos = sinPreaviso.filter((a) => a.fecha_limite_preaviso >= hoy && a.fecha_limite_preaviso <= sumarDias(hoy, DIAS_PREAVISO));
  const examenes = sst.data?.ordenes_vencidas ?? [];
  const firma = (tipo: string, ids: string[]) => `${hoy}|${tipo}|${[...ids].sort().join(",")}`;

  const alertas: Alerta[] = [
    ...(vencidos.length
      ? [{
          clave: firma("preaviso-vencido", vencidos.map((a) => a.contrato_id)),
          intencion: "error" as const,
          titulo: vencidos.length === 1 ? "Venció el plazo de preaviso de un contrato" : `Venció el plazo de preaviso de ${vencidos.length} contratos`,
          detalle: nombres(vencidos.map((a) => a.colaborador_nombre)),
          enlace: "/contratos/vencimientos",
        }]
      : []),
    ...(proximos.length
      ? [{
          clave: firma("preaviso-proximo", proximos.map((a) => a.contrato_id)),
          intencion: "warning" as const,
          titulo: `${proximos.length === 1 ? "Un contrato necesita" : `${proximos.length} contratos necesitan`} decisión de preaviso esta semana`,
          detalle: nombres(proximos.map((a) => a.colaborador_nombre)),
          enlace: "/contratos/vencimientos",
        }]
      : []),
    ...(examenes.length
      ? [{
          clave: firma("examenes", examenes.map((o) => o.id)),
          intencion: "error" as const,
          titulo: examenes.length === 1 ? "Un examen médico ocupacional está vencido" : `${examenes.length} exámenes médicos ocupacionales están vencidos`,
          detalle: "Pasó la fecha límite sin registrar el resultado",
          enlace: "/sst",
        }]
      : []),
  ].filter((a) => !cerradas.includes(a.clave));

  const cerrar = (clave: string) => {
    const nuevas = [...cerradas.filter((c) => c.startsWith(hoy)), clave];
    setCerradas(nuevas);
    try {
      localStorage.setItem(almacen, JSON.stringify(nuevas));
    } catch {
      /* preferencia opcional */
    }
  };

  if (!alertas.length) return null;
  return (
    <section aria-label="Alertas críticas" className="mb-4 space-y-2">
      {alertas.map((a) => (
        <MessageBar key={a.clave} intent={a.intencion} layout="singleline" className={e.barra}>
          <MessageBarBody>
            <MessageBarTitle>{a.titulo}.</MessageBarTitle> {a.detalle}
          </MessageBarBody>
          <MessageBarActions containerAction={<Button appearance="transparent" size="small" icon={<DismissRegular />} aria-label={`Cerrar aviso: ${a.titulo}`} onClick={() => cerrar(a.clave)} />}>
            <BotonEnlace a={a.enlace} tamano="sm" variante="secundario">Revisar</BotonEnlace>
          </MessageBarActions>
        </MessageBar>
      ))}
    </section>
  );
}
