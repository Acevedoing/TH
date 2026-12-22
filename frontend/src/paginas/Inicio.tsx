import { ProgressBar } from "@fluentui/react-components";
import { useQuery } from "@tanstack/react-query";
import { AlertRegular, BeachRegular, CalendarAddRegular, CheckmarkCircleRegular, CircleRegular, HatGraduationRegular, MailInboxRegular, PeopleRegular, PersonAddRegular, PersonAvailableRegular, SettingsRegular } from "@fluentui/react-icons";
import { useState, type ComponentType, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertasCriticas } from "@/components/AlertasCriticas";
import { ListaPendientes, usePendientes } from "@/components/Pendientes";
import { Boton, BotonEnlace, Cargando, EncabezadoPagina, Insignia, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertaVencimiento, CuotaSena, EstadoConfiguracion, Pagina, SaldoVacaciones } from "@/lib/tipos";
import { BotonCertificadoLaboral } from "./colaboradores/CertificadoLaboral";
import { COLORES, useAusencias } from "./tiempos/Calendario";

function Indicador({ titulo, valor, icono: Icono, a }: { titulo: string; valor: number | string | undefined; icono: ComponentType<{ className?: string }>; a?: string }) {
  const contenido = (
    <Tarjeta className="flex items-center gap-3 p-4 transition-shadow hover:shadow-[var(--shadow8)]">
      <div className="grid size-10 place-items-center rounded-lg bg-marca-50 text-marca-700"><Icono className="size-5" /></div>
      <div>
        <p className="text-2xl font-semibold tabular-nums">{valor ?? "—"}</p>
        <p className="text-xs text-slate-500">{titulo}</p>
      </div>
    </Tarjeta>
  );
  return a ? <Link to={a}>{contenido}</Link> : contenido;
}

function Bloque({ titulo, icono: Icono, enlace, children, className }: { titulo: string; icono: ComponentType<{ className?: string }>; enlace?: { a: string; texto: string }; children: ReactNode; className?: string }) {
  return (
    <Tarjeta className={className}>
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <h2 className="flex items-center gap-2 text-sm font-semibold"><Icono className="size-4 text-marca-700" />{titulo}</h2>
        {enlace && <Link to={enlace.a} className="text-xs font-medium text-marca-700 hover:underline">{enlace.texto}</Link>}
      </div>
      {children}
    </Tarjeta>
  );
}

function useTotal(estado: string, habilitado: boolean, empresaId?: string) {
  return useQuery({
    queryKey: ["colaboradores", "total", estado, empresaId],
    queryFn: () => api<Pagina<unknown>>("/colaboradores", { query: { estado, tamano: 1, empresa_id: empresaId } }),
    enabled: habilitado,
    select: (p) => p.total,
  }).data;
}

/** Lista de pasos para dejar la plataforma lista; desaparece cuando todo está hecho (o al ocultarla). */
function ConfiguracionGuiada() {
  const { empresa } = useEmpresa();
  const [oculta, setOculta] = useState(() => localStorage.getItem("th-config-oculta") === empresa?.id);
  const estado = useQuery({
    queryKey: ["configuracion", empresa?.id],
    queryFn: () => api<EstadoConfiguracion>("/inicio/configuracion", { query: { empresa_id: empresa?.id } }),
    enabled: !!empresa,
  });
  const e = estado.data;
  if (!e || e.completos === e.total || oculta) return null;
  return (
    <Tarjeta className="mb-4 border-marca-100">
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
        <SettingsRegular className="size-4 text-marca-700" />
        <h2 className="text-sm font-semibold">Deje lista la plataforma</h2>
        <span className="text-xs text-slate-500">{e.completos} de {e.total} pasos</span>
        <div className="w-32"><ProgressBar value={e.completos} max={e.total} thickness="large" aria-label="Avance de la configuración" /></div>
        <Boton type="button" tamano="sm" variante="fantasma" className="ml-auto!" onClick={() => { try { localStorage.setItem("th-config-oculta", empresa?.id ?? ""); } catch { /* sin almacenamiento */ } setOculta(true); }}>Ocultar</Boton>
      </div>
      <ol className="grid gap-px overflow-hidden rounded-b-lg sm:grid-cols-2 lg:grid-cols-4">
        {e.pasos.map((p) => (
          <li key={p.clave} className="outline outline-1 outline-slate-100">
            <Link to={p.enlace} className="flex h-full gap-2.5 px-4 py-3 hover:bg-slate-50">
              {p.hecho ? <CheckmarkCircleRegular className="mt-0.5 size-4 shrink-0 text-emerald-600" /> : <CircleRegular className="mt-0.5 size-4 shrink-0 text-slate-300" />}
              <span>
                <span className={cn("block text-sm font-medium", p.hecho && "text-slate-500 line-through")}>{p.titulo}</span>
                <span className="block text-xs text-slate-500">{p.descripcion}</span>
              </span>
            </Link>
          </li>
        ))}
      </ol>
    </Tarjeta>
  );
}

function MiTiempo({ colaboradorId }: { colaboradorId: string }) {
  const saldo = useQuery({ queryKey: ["saldo", colaboradorId], queryFn: () => api<SaldoVacaciones>(`/tiempos/vacaciones/${colaboradorId}/saldo`), retry: false });
  return (
    <Bloque titulo="Mi espacio" icono={BeachRegular}>
      <div className="space-y-3 p-4">
        {saldo.isLoading ? <Cargando /> : saldo.data ? (
          <div>
            <p className="text-3xl font-semibold tabular-nums">{Number(saldo.data.saldo_disponible).toLocaleString("es-CO")}<span className="ml-1 text-sm font-normal text-slate-500">días de vacaciones disponibles</span></p>
            {Number(saldo.data.pendientes) > 0 && <p className="text-xs text-slate-500">{Number(saldo.data.pendientes).toLocaleString("es-CO")} días en solicitudes por aprobar</p>}
          </div>
        ) : <p className="text-sm text-slate-500">Su saldo de vacaciones aparecerá cuando tenga un contrato registrado.</p>}
        <div className="flex flex-wrap gap-2">
          <BotonEnlace a="/novedades"><CalendarAddRegular /> Solicitar vacaciones o permiso</BotonEnlace>
          <BotonCertificadoLaboral colaboradorId={colaboradorId} />
        </div>
        <Link to={`/colaboradores/${colaboradorId}`} className="block text-xs font-medium text-marca-700 hover:underline">Ver mi expediente</Link>
      </div>
    </Bloque>
  );
}

function QuienNoEsta() {
  const hoy = hoyISO();
  const fin = new Date();
  fin.setDate(fin.getDate() + 6);
  const hasta = `${fin.getFullYear()}-${String(fin.getMonth() + 1).padStart(2, "0")}-${String(fin.getDate()).padStart(2, "0")}`;
  const ausencias = useAusencias(hoy, hasta);
  const hoyFuera = (ausencias.data ?? []).filter((a) => a.desde <= hoy && a.hasta >= hoy && !a.pendiente);
  const proximas = (ausencias.data ?? []).filter((a) => a.desde > hoy);
  return (
    <Bloque titulo="Quién no está" icono={PeopleRegular} enlace={{ a: "/calendario", texto: "Calendario" }}>
      {ausencias.isLoading ? <Cargando /> : (
        <div className="space-y-3 p-4 text-sm">
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Hoy · {hoyFuera.length}</p>
            {hoyFuera.length ? (
              <ul className="space-y-1">{hoyFuera.map((a) => <li key={`${a.colaborador_id}-${a.desde}`} className="flex gap-2"><span className={cn("mt-1.5 size-2 shrink-0 rounded-full", COLORES[a.clase])} /><span>{a.colaborador_nombre}<span className="block text-xs text-slate-500">{a.nombre}, hasta {fecha(a.hasta)}</span></span></li>)}</ul>
            ) : <p className="text-slate-500">Todo el equipo está disponible.</p>}
          </div>
          {proximas.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Próximos 7 días</p>
              <ul className="space-y-1">{proximas.slice(0, 5).map((a) => <li key={`${a.colaborador_id}-${a.desde}`} className="pl-4">{a.colaborador_nombre} <span className="block text-xs text-slate-500">Desde {fecha(a.desde)}{a.pendiente && " (por aprobar)"}</span></li>)}</ul>
            </div>
          )}
        </div>
      )}
    </Bloque>
  );
}

export function Inicio() {
  const { me, puede } = useSesion();
  const { empresa } = useEmpresa();
  const pendientes = usePendientes();
  const verPersonal = puede("colaboradores:leer", "equipo");
  const verContratos = puede("contratos:leer", "equipo");
  const gestionaContratos = puede("contratos:gestionar", "empresa");
  const gestionaPersonal = puede("colaboradores:gestionar", "empresa");
  const verEquipo = puede("novedades:leer", "equipo");

  const activos = useTotal("activo", verPersonal, empresa?.id);
  const aspirantes = useTotal("aspirante", verPersonal, empresa?.id);
  const alertas = useQuery({ queryKey: ["contratos", "alertas", 45], queryFn: () => api<AlertaVencimiento[]>("/contratos/alertas", { query: { dias: 45 } }), enabled: verContratos });
  const cuota = useQuery({
    queryKey: ["contratos", "cuota-sena", empresa?.id],
    queryFn: () => api<CuotaSena>("/contratos/cuota-sena", { query: { empresa_id: empresa!.id, fecha: hoyISO() } }),
    enabled: gestionaContratos && !!empresa,
  });
  const nPendientes = pendientes.data?.length ?? 0;
  const urgentes = pendientes.data?.filter((p) => p.urgente).length ?? 0;

  return (
    <>
      <EncabezadoPagina
        titulo={`Hola, ${me?.nombre.split(" ")[0]}`}
        descripcion={nPendientes ? `Tiene ${nPendientes} pendiente${nPendientes === 1 ? "" : "s"}${urgentes ? `, ${urgentes} urgente${urgentes === 1 ? "" : "s"}` : ""}.` : "Está al día."}
      />
      <AlertasCriticas contratos={verContratos ? alertas.data : undefined} />
      {gestionaPersonal && <ConfiguracionGuiada />}

      <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Bloque titulo="Mis pendientes" icono={MailInboxRegular} enlace={nPendientes > 6 ? { a: "/pendientes", texto: `Ver los ${nPendientes}` } : undefined} className="lg:col-span-2">
          <ListaPendientes limite={6} />
        </Bloque>
        <div className="space-y-4">
          {me?.colaborador_id && <MiTiempo colaboradorId={me.colaborador_id} />}
          {verEquipo && (verPersonal || gestionaPersonal) && <QuienNoEsta />}
        </div>
      </div>

      {verPersonal && (
        <>
          <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Talento Humano</h2>
          <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Indicador titulo="Colaboradores activos" valor={activos} icono={PersonAvailableRegular} a="/colaboradores" />
            <Indicador titulo="Aspirantes" valor={aspirantes} icono={PersonAddRegular} a="/colaboradores" />
            {verContratos && <Indicador titulo="Contratos fijos por vencer (45 días)" valor={alertas.data?.length} icono={AlertRegular} a="/contratos/vencimientos" />}
            {cuota.data && <Indicador titulo={`Aprendices SENA (de ${cuota.data.aprendices_requeridos} requeridos)`} valor={cuota.data.aprendices_vinculados} icono={HatGraduationRegular} a="/contratos" />}
          </div>
          {verContratos && (alertas.data?.length ?? 0) > 0 && (
            <Bloque titulo="Próximos vencimientos de contratos" icono={AlertRegular} enlace={{ a: "/contratos/vencimientos", texto: "Ver todos" }}>
              <ul className="divide-y divide-slate-100">
                {alertas.data!.slice(0, 5).map((a) => (
                  <li key={a.contrato_id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm">
                    <Link to={`/contratos/${a.contrato_id}`} className="font-medium hover:text-marca-700">{a.colaborador_nombre ?? a.numero}</Link>
                    <span className="text-slate-500">vence {fecha(a.fecha_fin_vigente)}</span>
                    <Insignia tono={a.preaviso_oportuno ? "exito" : a.dias_para_vencer < 30 ? "peligro" : "aviso"}>{a.preaviso_oportuno ? "Preaviso notificado" : `Preaviso hasta ${fecha(a.fecha_limite_preaviso)}`}</Insignia>
                  </li>
                ))}
              </ul>
            </Bloque>
          )}
        </>
      )}

      {!me?.colaborador_id && !verPersonal && (
        <Tarjeta className="p-5 text-sm text-slate-600">Su usuario aún no está vinculado a un colaborador. Contacte a Talento Humano.</Tarjeta>
      )}
    </>
  );
}

export function MisPendientes() {
  return (
    <>
      <EncabezadoPagina titulo="Mis pendientes" descripcion="Todo lo que espera por usted en la plataforma: aprobaciones, firmas, encuestas, evaluaciones y tareas." />
      <Tarjeta><ListaPendientes agrupar /></Tarjeta>
    </>
  );
}
