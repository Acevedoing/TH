import { useQuery } from "@tanstack/react-query";
import { CalendarAddRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertasCriticas } from "@/components/AlertasCriticas";
import { BarraSegmentada, EnlaceTarjeta, ESTADO, GraficoLinea, segmentos, TarjetaResumen } from "@/components/graficos";
import { PilaAvatares } from "@/components/Iniciales";
import { ListaPendientes, usePendientes } from "@/components/Pendientes";
import { Boton, BotonEnlace, Cargando, EncabezadoPagina, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, contar, fecha, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { AlertaVencimiento, CuotaSena, EstadoConfiguracion, Pagina, SaldoVacaciones, TableroAnalitica } from "@/lib/tipos";
import { BotonCertificadoLaboral } from "./colaboradores/CertificadoLaboral";
import { COLORES, useAusencias } from "./tiempos/Calendario";

function Bloque({ titulo, enlace, children, className }: { titulo: string; enlace?: { a: string; texto?: string }; children: ReactNode; className?: string }) {
  return (
    <Tarjeta className={className}>
      <div className="flex min-h-7 items-center justify-between gap-2 px-4 pt-4 sm:px-5">
        <h2 className="text-sm font-semibold">{titulo}</h2>
        {enlace && <EnlaceTarjeta a={enlace.a} de={titulo}>{enlace.texto}</EnlaceTarjeta>}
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

/** Siguiente paso para dejar la plataforma lista; desaparece cuando todo está hecho (o al ocultarlo). */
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
  const falta = e.pasos.find((p) => !p.hecho);
  return (
    <Tarjeta className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-5">
      <h2 className="text-sm font-semibold">Configuración</h2>
      <div className="flex w-32 gap-0.5" role="img" aria-label={`${e.completos} de ${e.total} pasos`}>
        {e.pasos.map((p) => <span key={p.clave} title={p.titulo} className={cn("h-2 flex-1 first:rounded-l-full last:rounded-r-full", p.hecho ? "bg-marca-600" : "bg-slate-200")} />)}
      </div>
      <span className="text-xs tabular-nums text-slate-500">{e.completos}/{e.total}</span>
      {falta && <Link to={falta.enlace} className="text-sm font-medium text-marca-700 hover:underline">{falta.titulo}</Link>}
      <Boton type="button" tamano="sm" variante="fantasma" className="ml-auto!" onClick={() => { try { localStorage.setItem("th-config-oculta", empresa?.id ?? ""); } catch { /* sin almacenamiento */ } setOculta(true); }}>Ocultar</Boton>
    </Tarjeta>
  );
}

function MiTiempo({ colaboradorId }: { colaboradorId: string }) {
  const saldo = useQuery({ queryKey: ["saldo", colaboradorId], queryFn: () => api<SaldoVacaciones>(`/tiempos/vacaciones/${colaboradorId}/saldo`), retry: false });
  return (
    <Bloque titulo="Mi espacio" enlace={{ a: `/colaboradores/${colaboradorId}`, texto: "Expediente" }}>
      <div className="space-y-4 p-4 sm:px-5">
        {saldo.isLoading ? <Cargando /> : saldo.data ? (
          <div>
            <p className="text-3xl font-semibold tabular-nums">{Number(saldo.data.saldo_disponible).toLocaleString("es-CO")}<span className="ml-1 text-sm font-normal text-slate-500">días de vacaciones</span></p>
            {Number(saldo.data.pendientes) > 0 && <p className="text-xs text-slate-500">{Number(saldo.data.pendientes).toLocaleString("es-CO")} días por aprobar</p>}
          </div>
        ) : <p className="text-sm text-slate-500">Sin contrato registrado</p>}
        <div className="flex flex-wrap gap-2">
          <BotonEnlace a="/novedades"><CalendarAddRegular /> Solicitar</BotonEnlace>
          <BotonCertificadoLaboral colaboradorId={colaboradorId} />
        </div>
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
  const fila = (a: (typeof hoyFuera)[number], texto: string) => (
    <li key={`${a.colaborador_id}-${a.desde}`} className="flex items-center gap-2.5">
      <span className={cn("size-2 shrink-0 rounded-full", COLORES[a.clase])} />
      <span className="min-w-0 flex-1 truncate">{a.colaborador_nombre}</span>
      <span className="shrink-0 text-xs text-slate-500">{texto}</span>
    </li>
  );
  return (
    <Bloque titulo="Quién no está" enlace={{ a: "/calendario", texto: "Calendario" }}>
      {ausencias.isLoading ? <Cargando /> : (
        <div className="space-y-4 p-4 text-sm sm:px-5">
          <div className="flex min-h-9 items-center justify-between gap-3">
            <p className="text-3xl font-semibold tabular-nums">{hoyFuera.length}<span className="ml-1.5 text-sm font-normal text-slate-500">hoy</span></p>
            <PilaAvatares nombres={[...new Set(hoyFuera.map((a) => a.colaborador_nombre))]} />
          </div>
          {hoyFuera.length > 0 && <ul className="space-y-2">{hoyFuera.slice(0, 4).map((a) => fila(a, `hasta ${fecha(a.hasta)}`))}</ul>}
          {proximas.length > 0 && (
            <div>
              <p className="mb-2 text-xs font-medium text-slate-500">Próximos 7 días</p>
              <ul className="space-y-2">{proximas.slice(0, 4).map((a) => fila(a, `${fecha(a.desde)}${a.pendiente ? " · por aprobar" : ""}`))}</ul>
            </div>
          )}
        </div>
      )}
    </Bloque>
  );
}

const TENDENCIAS = {
  planta: { titulo: "Planta", sufijo: "", enteros: true, valor: (m: TableroAnalitica["tendencia"][number]) => m.planta },
  ir: { titulo: "Rotación", sufijo: " %", enteros: false, valor: (m: TableroAnalitica["tendencia"][number]) => (m.ir === null ? null : Number(m.ir)) },
  ia: { titulo: "Ausentismo", sufijo: " %", enteros: false, valor: (m: TableroAnalitica["tendencia"][number]) => (m.ia === null ? null : Number(m.ia)) },
} as const;

function Tendencia({ tablero }: { tablero: TableroAnalitica | undefined }) {
  const [serie, setSerie] = useState<keyof typeof TENDENCIAS>("planta");
  const t = TENDENCIAS[serie];
  return (
    <Tarjeta className="p-4 sm:p-5 lg:col-span-2">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Últimos 12 meses</h2>
        <div className="flex rounded-lg bg-gray-100 p-0.5" role="group" aria-label="Indicador">
          {(Object.keys(TENDENCIAS) as (keyof typeof TENDENCIAS)[]).map((k) => (
            <button key={k} type="button" aria-pressed={serie === k} onClick={() => setSerie(k)} className={cn("cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium max-lg:py-2.5", serie === k ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900")}>{TENDENCIAS[k].titulo}</button>
          ))}
        </div>
      </div>
      {tablero ? <GraficoLinea nombre={t.titulo} sufijo={t.sufijo} enteros={t.enteros} puntos={tablero.tendencia.map((m) => ({ etiqueta: m.etiqueta, valor: t.valor(m) }))} /> : <Cargando />}
    </Tarjeta>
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
  const verEquipo = puede("novedades:leer", "equipo") && (verPersonal || gestionaPersonal);
  const verTablero = puede("analitica:ver", "empresa");

  const hoy = hoyISO();
  const activos = useTotal("activo", verPersonal && !verTablero, empresa?.id);
  const tablero = useQuery({
    queryKey: ["tablero", empresa?.id, "inicio", hoy],
    queryFn: () => api<TableroAnalitica>("/analitica/tablero", { query: { empresa_id: empresa!.id, desde: `${hoy.slice(0, 4)}-01-01`, hasta: hoy } }),
    enabled: verTablero && !!empresa,
  }).data;
  const alertas = useQuery({ queryKey: ["contratos", "alertas", 45], queryFn: () => api<AlertaVencimiento[]>("/contratos/alertas", { query: { dias: 45 } }), enabled: verContratos }).data;
  const cuota = useQuery({
    queryKey: ["contratos", "cuota-sena", empresa?.id],
    queryFn: () => api<CuotaSena>("/contratos/cuota-sena", { query: { empresa_id: empresa!.id, fecha: hoy } }),
    enabled: gestionaContratos && !!empresa,
  }).data;

  const lista = pendientes.data ?? [];
  const urgentes = lista.filter((p) => p.urgente).length;
  const notificados = alertas?.filter((a) => a.preaviso_notificado_el).length ?? 0;
  const vencidos = alertas?.filter((a) => !a.preaviso_notificado_el && a.fecha_limite_preaviso < hoy).length ?? 0;
  const formacion = tablero?.formacion;

  const bandeja = (
    <Bloque titulo="Mis pendientes" enlace={lista.length > 5 ? { a: "/pendientes", texto: "Ver todos" } : undefined} className={verTablero ? "lg:col-span-3" : "lg:col-span-2"}>
      <div className="pt-1 pb-2"><ListaPendientes limite={5} /></div>
    </Bloque>
  );
  const miTiempo = me?.colaborador_id && <MiTiempo colaboradorId={me.colaborador_id} />;

  return (
    <>
      <EncabezadoPagina
        titulo={`Hola, ${me?.nombre.split(" ")[0]}`}
        descripcion={!verPersonal && lista.length ? `${contar(lista.length, "pendiente")}${urgentes ? `, ${contar(urgentes, "urgente")}` : ""}` : undefined}
      />
      <AlertasCriticas contratos={verContratos ? alertas : undefined} cuota={cuota} />

      {verPersonal && (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-[repeat(auto-fit,minmax(220px,1fr))]">
          {verTablero
            ? <TarjetaResumen titulo="Planta" ayuda="Personas con contrato vigente hoy, sin los que ya pasaron su fecha de fin." valor={tablero?.planta.activos ?? "—"} enlace={{ a: "/colaboradores" }}><BarraSegmentada datos={segmentos(tablero?.planta.por_area ?? {})} /></TarjetaResumen>
            : <TarjetaResumen titulo="Colaboradores" valor={activos ?? "—"} enlace={{ a: "/colaboradores" }} />}
          <TarjetaResumen titulo="Pendientes" valor={pendientes.data ? lista.length : "—"} enlace={{ a: "/pendientes" }}>
            <BarraSegmentada datos={[{ etiqueta: "Urgentes", valor: urgentes, color: ESTADO.mal }, { etiqueta: "Otros", valor: lista.length - urgentes, color: ESTADO.neutro }]} />
          </TarjetaResumen>
          {verContratos && (
            <TarjetaResumen titulo="Contratos por vencer" valor={alertas?.length ?? "—"} unidad="en 45 días" enlace={{ a: "/contratos/vencimientos" }}>
              <BarraSegmentada datos={[{ etiqueta: "Preaviso vencido", valor: vencidos, color: ESTADO.mal }, { etiqueta: "Por decidir", valor: (alertas?.length ?? 0) - vencidos - notificados, color: ESTADO.aviso }, { etiqueta: "Notificado", valor: notificados, color: ESTADO.bien }]} />
            </TarjetaResumen>
          )}
          {formacion && (
            <TarjetaResumen titulo="Formación al día" valor={formacion.cumplimiento === null ? "—" : `${Number(formacion.cumplimiento).toLocaleString("es-CO", { maximumFractionDigits: 1 })} %`} enlace={{ a: "/formacion" }}>
              <BarraSegmentada datos={[{ etiqueta: "Al día", valor: formacion.al_dia, color: ESTADO.bien }, { etiqueta: "Vencidos", valor: formacion.vencidos, color: ESTADO.mal }, { etiqueta: "Pendientes", valor: Math.max(0, formacion.requisitos - formacion.al_dia - formacion.vencidos), color: ESTADO.neutro }]} />
            </TarjetaResumen>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        {verTablero ? (
          <>
            <Tendencia tablero={tablero} />
            <div className="space-y-4">
              {verEquipo && <QuienNoEsta />}
              {miTiempo}
              {gestionaPersonal && <ConfiguracionGuiada />}
            </div>
            {bandeja}
          </>
        ) : (
          <>
            {bandeja}
            <div className="space-y-4">
              {miTiempo}
              {verEquipo && <QuienNoEsta />}
              {gestionaPersonal && <ConfiguracionGuiada />}
            </div>
          </>
        )}
      </div>
      {!me?.colaborador_id && !verPersonal && (
        <Tarjeta className="mt-4 p-5 text-sm text-slate-600">Usuario sin colaborador vinculado</Tarjeta>
      )}
    </>
  );
}

export function MisPendientes() {
  return (
    <>
      <EncabezadoPagina titulo="Mis pendientes" />
      <Tarjeta><ListaPendientes agrupar /></Tarjeta>
    </>
  );
}
