import { useQuery } from "@tanstack/react-query";
import { BellRing, GraduationCap, UserCheck, UserPlus, UserX } from "lucide-react";
import type { ComponentType } from "react";
import { Link } from "react-router-dom";
import { Cargando, EncabezadoPagina, Insignia, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertaVencimiento, CuotaSena, Pagina } from "@/lib/tipos";

function Indicador({ titulo, valor, icono: Icono, a }: { titulo: string; valor: number | string | undefined; icono: ComponentType<{ className?: string }>; a?: string }) {
  const contenido = (
    <Tarjeta className="flex items-center gap-3 p-4 transition-colors hover:border-marca-500">
      <div className="grid size-10 place-items-center rounded-lg bg-marca-50 text-marca-700">
        <Icono className="size-5" />
      </div>
      <div>
        <p className="text-2xl font-semibold tabular-nums">{valor ?? "—"}</p>
        <p className="text-xs text-slate-500">{titulo}</p>
      </div>
    </Tarjeta>
  );
  return a ? <Link to={a}>{contenido}</Link> : contenido;
}

function useTotal(estado: string, habilitado: boolean, empresaId?: string) {
  return useQuery({
    queryKey: ["colaboradores", "total", estado, empresaId],
    queryFn: () => api<Pagina<unknown>>("/colaboradores", { query: { estado, tamano: 1, empresa_id: empresaId } }),
    enabled: habilitado,
    select: (p) => p.total,
  }).data;
}

export function Inicio() {
  const { me, puede } = useSesion();
  const { empresa } = useEmpresa();
  const verPersonal = puede("colaboradores:leer", "equipo");
  const verContratos = puede("contratos:leer", "equipo");
  const gestionaContratos = puede("contratos:gestionar", "empresa");

  const activos = useTotal("activo", verPersonal, empresa?.id);
  const aspirantes = useTotal("aspirante", verPersonal, empresa?.id);
  const retirados = useTotal("retirado", verPersonal, empresa?.id);

  const alertas = useQuery({
    queryKey: ["contratos", "alertas", 45],
    queryFn: () => api<AlertaVencimiento[]>("/contratos/alertas", { query: { dias: 45 } }),
    enabled: verContratos,
  });
  const cuota = useQuery({
    queryKey: ["contratos", "cuota-sena", empresa?.id],
    queryFn: () => api<CuotaSena>("/contratos/cuota-sena", { query: { empresa_id: empresa!.id, fecha: hoyISO() } }),
    enabled: gestionaContratos && !!empresa,
  });

  return (
    <>
      <EncabezadoPagina titulo={`Hola, ${me?.nombre.split(" ")[0]}`} descripcion={empresa?.razon_social} />

      {verPersonal && (
        <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Indicador titulo="Colaboradores activos" valor={activos} icono={UserCheck} a="/colaboradores" />
          <Indicador titulo="Aspirantes" valor={aspirantes} icono={UserPlus} a="/colaboradores" />
          <Indicador titulo="Retirados" valor={retirados} icono={UserX} />
          {verContratos && <Indicador titulo="Contratos fijos por vencer (45 días)" valor={alertas.data?.length} icono={BellRing} a="/contratos/vencimientos" />}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        {verContratos && (
          <Tarjeta className="lg:col-span-2">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold">Próximos vencimientos</h2>
              <Link to="/contratos/vencimientos" className="text-xs font-medium text-marca-700 hover:underline">
                Ver todos
              </Link>
            </div>
            {alertas.isLoading ? (
              <Cargando />
            ) : alertas.data?.length ? (
              <ul className="divide-y divide-slate-100">
                {alertas.data.slice(0, 6).map((a) => (
                  <li key={a.contrato_id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm">
                    <Link to={`/contratos/${a.contrato_id}`} className="font-medium hover:text-marca-700">
                      {a.colaborador_nombre ?? a.numero}
                    </Link>
                    <span className="text-slate-500">vence {fecha(a.fecha_fin_vigente)}</span>
                    <Insignia tono={a.preaviso_oportuno ? "exito" : a.dias_para_vencer < 30 ? "peligro" : "aviso"}>
                      {a.preaviso_oportuno ? "Preaviso notificado" : `Preaviso hasta ${fecha(a.fecha_limite_preaviso)}`}
                    </Insignia>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="p-4 text-sm text-slate-500">No hay contratos a término fijo por vencer en los próximos 45 días.</p>
            )}
          </Tarjeta>
        )}

        {cuota.data && (
          <Tarjeta className="p-4">
            <div className="mb-3 flex items-center gap-2">
              <GraduationCap className="size-4 text-marca-700" />
              <h2 className="text-sm font-semibold">Cuota de aprendices SENA</h2>
            </div>
            <p className="text-3xl font-semibold tabular-nums">
              {cuota.data.aprendices_vinculados}
              <span className="text-base font-normal text-slate-500"> / {cuota.data.aprendices_requeridos}</span>
            </p>
            <p className="mt-1 text-sm text-slate-600">
              {cuota.data.faltantes > 0 ? (
                <Insignia tono="peligro">Faltan {cuota.data.faltantes}</Insignia>
              ) : (
                <Insignia tono="exito">Cuota cumplida</Insignia>
              )}
            </p>
            <p className="mt-3 text-xs text-slate-500">
              Base: {cuota.data.trabajadores_base} trabajadores. {cuota.data.criterio}.
            </p>
          </Tarjeta>
        )}
      </div>

      {!verPersonal && !verContratos && (
        <Tarjeta className="p-5 text-sm text-slate-600">
          {me?.colaborador_id ? (
            <>
              Consulte su información en <Link className="font-medium text-marca-700 hover:underline" to={`/colaboradores/${me.colaborador_id}`}>Mi expediente</Link>.
            </>
          ) : (
            "Su usuario aún no está vinculado a un colaborador. Contacte a Talento Humano."
          )}
        </Tarjeta>
      )}
    </>
  );
}
