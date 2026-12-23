import { useQuery } from "@tanstack/react-query";
import { CalendarAddRegular, DocumentSignatureRegular, FingerprintRegular, MegaphoneRegular, PersonAddRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertasCriticas } from "@/components/AlertasCriticas";
import { BarraSegmentada, EnlaceTarjeta, ESTADO, GraficoLinea, segmentos, TarjetaResumen } from "@/components/graficos";
import { categoria } from "@/components/menu";
import { PilaAvatares } from "@/components/Iniciales";
import { ListaPendientes, usePendientes } from "@/components/Pendientes";
import { Anillo, Portada, useBotonesPortada } from "@/components/Portada";
import { Boton, BotonEnlace, Cargando, EncabezadoPagina, Filtro, Tarjeta, Vacio } from "@/components/ui";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, hoyISO, hoyLargo, numero } from "@/lib/formato";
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

const useSaldo = (colaboradorId: string) => useQuery({ queryKey: ["saldo", colaboradorId], queryFn: () => api<SaldoVacaciones>(`/tiempos/vacaciones/${colaboradorId}/saldo`), retry: false });

/** Vacaciones disponibles en la portada del colaborador. */
function MisVacaciones({ colaboradorId }: { colaboradorId: string }) {
  const saldo = useSaldo(colaboradorId).data;
  if (!saldo) return null;
  const disponible = Number(saldo.saldo_disponible);
  const corto = disponible.toLocaleString("es-CO", { maximumFractionDigits: 1 });
  return (
    <div className="flex items-center gap-4">
      <Anillo valor={disponible} total={Number(saldo.causados)} texto={corto} etiqueta={`${numero(disponible)} días de vacaciones disponibles de ${numero(saldo.causados)} causados`} />
      <div className="text-sm">
        <p className="font-semibold">Días de vacaciones</p>
        <p className="text-[13px]">{numero(saldo.causados)} causados</p>
        {Number(saldo.pendientes) > 0 && <p className="text-[13px]">{numero(saldo.pendientes)} por aprobar</p>}
      </div>
    </div>
  );
}

function MiTiempo({ colaboradorId }: { colaboradorId: string }) {
  const saldo = useSaldo(colaboradorId);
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
    <Bloque titulo="Quién no está" className="flex grow flex-col" enlace={{ a: "/calendario", texto: "Calendario" }}>
      {ausencias.isLoading ? <Cargando /> : !hoyFuera.length && !proximas.length ? (
        <Vacio ilustracion="calendario" className="grow">Equipo completo</Vacio>
      ) : (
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
    <Tarjeta className="col-span-2 flex flex-col p-4 sm:p-5 lg:col-start-3 lg:row-span-2 lg:row-start-1">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Últimos 12 meses</h2>
        <Filtro etiqueta="Indicador" valor={serie} alCambiar={setSerie} opciones={(Object.keys(TENDENCIAS) as (keyof typeof TENDENCIAS)[]).map((k) => ({ valor: k, etiqueta: TENDENCIAS[k].titulo }))} />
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

  const boton = useBotonesPortada();
  // Quien solo se gestiona a sí mismo ve lo suyo en la portada; los demás, sus accesos de gestión.
  const propio = !verPersonal ? me?.colaborador_id : null;
  const comunica = puede("comunicados:gestionar", "empresa");
  const gestion = empresa && (gestionaPersonal || gestionaContratos || comunica) && (
    <div className="flex flex-wrap gap-2">
      {gestionaPersonal && <BotonEnlace a="/colaboradores" estado={{ nuevo: true }} variante="secundario" className={boton.vidrio}><PersonAddRegular /> Colaborador</BotonEnlace>}
      {gestionaContratos && <BotonEnlace a="/contratos" estado={{ nuevo: true }} variante="secundario" className={boton.vidrio}><DocumentSignatureRegular /> Contrato</BotonEnlace>}
      {comunica && <BotonEnlace a="/comunicados?ver=gestion" estado={{ nuevo: true }} variante="secundario" className={boton.vidrio}><MegaphoneRegular /> Comunicado</BotonEnlace>}
    </div>
  );

  return (
    <>
      <Portada titulo={`Hola, ${me?.nombre.split(" ")[0]}`} sobre={hoyLargo()} lado={propio ? <MisVacaciones colaboradorId={propio} /> : gestion}>
        <AlertasCriticas contratos={verContratos ? alertas : undefined} cuota={cuota} />
        {propio && (
          <div className="mt-4 flex flex-wrap gap-2">
            {puede("asistencia:marcar") && <BotonEnlace a="/marcar" variante="secundario" className={boton.claro}><FingerprintRegular /> Marcar asistencia</BotonEnlace>}
            {puede("novedades:solicitar") && <BotonEnlace a="/novedades" variante="secundario" className={boton.vidrio}><CalendarAddRegular /> Vacaciones</BotonEnlace>}
            <BotonCertificadoLaboral colaboradorId={propio} texto="Certificado" className={boton.vidrio} />
          </div>
        )}
      </Portada>

      {/* Cuadrícula de piezas de distinto tamaño: cifras, tendencia (2 × 2), bandeja y equipo. */}
      <div className="escalonado grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {verPersonal && (verTablero ? (
          <TarjetaResumen titulo="Planta" seccion={categoria("Personas")} ayuda="Personas con contrato vigente hoy, sin los que ya pasaron su fecha de fin." valor={tablero?.planta.activos ?? "—"} enlace={{ a: "/colaboradores" }}><BarraSegmentada datos={segmentos(tablero?.planta.por_area ?? {})} /></TarjetaResumen>
        ) : (
          <TarjetaResumen titulo="Colaboradores" seccion={categoria("Personas")} valor={activos ?? "—"} enlace={{ a: "/colaboradores" }} />
        ))}
        {verPersonal && (
          <TarjetaResumen titulo="Pendientes" seccion={categoria("Mi espacio")} className={!verTablero && !verContratos ? "lg:col-span-2" : undefined} valor={pendientes.data ? lista.length : "—"} enlace={{ a: "/pendientes" }}>
            <BarraSegmentada datos={[{ etiqueta: "Urgentes", valor: urgentes, color: ESTADO.mal }, { etiqueta: "Otros", valor: lista.length - urgentes, color: ESTADO.neutro }]} />
          </TarjetaResumen>
        )}
        {verPersonal && verContratos && (
          <TarjetaResumen titulo="Contratos por vencer" seccion={categoria("Contratación")} className={verTablero ? undefined : "max-lg:col-span-2 lg:col-span-2"} valor={alertas?.length ?? "—"} unidad="en 45 días" enlace={{ a: "/contratos/vencimientos" }}>
              <BarraSegmentada datos={[{ etiqueta: "Preaviso vencido", valor: vencidos, color: ESTADO.mal }, { etiqueta: "Por decidir", valor: (alertas?.length ?? 0) - vencidos - notificados, color: ESTADO.aviso }, { etiqueta: "Notificado", valor: notificados, color: ESTADO.bien }]} />
            </TarjetaResumen>
        )}
        {verPersonal && verTablero && (
          <TarjetaResumen titulo="Formación al día" seccion={categoria("Desarrollo")} valor={!formacion || formacion.cumplimiento === null ? "—" : `${Number(formacion.cumplimiento).toLocaleString("es-CO", { maximumFractionDigits: 1 })} %`} enlace={{ a: "/formacion" }}>
              <BarraSegmentada datos={!formacion ? [] : [{ etiqueta: "Al día", valor: formacion.al_dia, color: ESTADO.bien }, { etiqueta: "Vencidos", valor: formacion.vencidos, color: ESTADO.mal }, { etiqueta: "Pendientes", valor: Math.max(0, formacion.requisitos - formacion.al_dia - formacion.vencidos), color: ESTADO.neutro }]} />
            </TarjetaResumen>
        )}
        {verTablero && <Tendencia tablero={tablero} />}
        <Bloque titulo="Mis pendientes" enlace={lista.length > 5 ? { a: "/pendientes", texto: "Ver todos" } : undefined} className={propio && !verEquipo ? "col-span-full" : "col-span-2"}>
          <div className="pt-1 pb-2"><ListaPendientes limite={5} /></div>
        </Bloque>
        <div className="col-span-2 flex flex-col gap-3 empty:hidden sm:gap-4">
          {me?.colaborador_id && !propio && <MiTiempo colaboradorId={me.colaborador_id} />}
          {verEquipo && <QuienNoEsta />}
          {gestionaPersonal && <ConfiguracionGuiada />}
        </div>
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
