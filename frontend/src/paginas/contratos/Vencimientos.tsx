import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Campo, EncabezadoPagina, Entrada, Insignia, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { conFechas, fecha, hoyISO } from "@/lib/formato";
import type { AlertaVencimiento } from "@/lib/tipos";

function semaforo(a: AlertaVencimiento, hoy: string) {
  if (a.preaviso_oportuno) return <Insignia tono="exito">Preaviso notificado</Insignia>;
  if (a.fecha_fin_vigente < hoy) return <Insignia tono="peligro">Vencido</Insignia>;
  if (a.fecha_limite_preaviso < hoy) return <Insignia tono="peligro">Plazo de preaviso vencido</Insignia>;
  return <Insignia tono={a.dias_para_vencer <= 40 ? "aviso" : "info"}>Pendiente de decisión</Insignia>;
}

export function Vencimientos() {
  const [dias, setDias] = useState(60);
  const [hoy, setHoy] = useState(hoyISO());
  const navegar = useNavigate();
  const alertas = useQuery({
    queryKey: ["contratos", "alertas", dias, hoy],
    queryFn: () => api<AlertaVencimiento[]>("/contratos/alertas", { query: { dias, hoy } }),
  });

  return (
    <>
      <EncabezadoPagina
        titulo="Vencimientos de contratos a término fijo"
        descripcion="Sin preaviso escrito de 30 días, el contrato se prorroga automáticamente por un periodo igual (CST art. 46). Con prórrogas, el total no puede superar 4 años (Ley 2466/2025)."
      />
      <Tarjeta>
        <div className="flex flex-wrap items-end gap-3 border-b border-slate-100 p-3">
          <Campo etiqueta="Horizonte">
            <Seleccion value={dias} onChange={(e) => setDias(Number(e.target.value))}>
              {[30, 45, 60, 90, 180].map((d) => <option key={d} value={d}>{d} días</option>)}
            </Seleccion>
          </Campo>
          <Campo etiqueta="Fecha de corte">
            <Entrada type="date" value={hoy} onChange={(e) => setHoy(e.target.value)} />
          </Campo>
        </div>
        <Tabla
          filas={alertas.data}
          cargando={alertas.isLoading}
          clave={(a) => a.contrato_id}
          alSeleccionar={(a) => navegar(`/contratos/${a.contrato_id}`)}
          vacio="No hay contratos a término fijo que venzan en ese horizonte."
          columnas={[
            { titulo: "Colaborador", celda: (a) => (<><p className="font-medium">{a.colaborador_nombre ?? "—"}</p><p className="text-xs whitespace-nowrap text-slate-500">{a.numero}</p></>) },
            { titulo: "Vence", celda: (a) => (<><p>{fecha(a.fecha_fin_vigente)}</p><p className="text-xs text-slate-500">{a.dias_para_vencer >= 0 ? `en ${a.dias_para_vencer} días` : `hace ${-a.dias_para_vencer} días`}</p></>) },
            { titulo: "Límite de preaviso", celda: (a) => fecha(a.fecha_limite_preaviso) },
            { titulo: "Prórrogas", className: "text-center", celda: (a) => a.prorrogas_realizadas },
            { titulo: "Estado", celda: (a) => semaforo(a, hoy) },
            { titulo: "Acción sugerida", celda: (a) => (<><p className="text-xs">{conFechas(a.accion_sugerida)}</p>{a.sin_preaviso_pasaria_a_indefinido && <Insignia tono="aviso" className="mt-1!">Tope de 4 años</Insignia>}</>) },
          ]}
        />
      </Tarjeta>
    </>
  );
}
