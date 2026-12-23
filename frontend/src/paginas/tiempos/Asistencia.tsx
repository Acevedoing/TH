import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, ArrowEnterRegular, CheckmarkCircleRegular, CheckmarkRegular, ClockRegular, DeleteRegular, DesktopRegular, FingerprintRegular, LocationRegular, MyLocationRegular, QrCodeRegular, SignOutRegular } from "@fluentui/react-icons";
import { Spinner } from "@fluentui/react-components";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CeldaPersona } from "@/components/Iniciales";
import { confirmar } from "@/components/Dialogos";
import { AlertaError, Aviso, Boton, BotonAprobar, Campo, Cargando, Dialogo, EncabezadoPagina, Entrada, Insignia, Pestanas, PieFormulario, Seleccion, Tabla, Tarjeta, Vacio } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, fecha, hoyISO, hoyLargo, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { EstadoMarcacion, JornadaMarcada, Marcacion, PuntoMarcacion } from "@/lib/tipos";
import { useDirectorio } from "../personas/Personas";

const METODOS: Record<Marcacion["metodo"], string> = { qr: "Código QR", gps: "Ubicación", manual: "Manual" };

function haceDias(n: number) {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function ubicacion(): Promise<GeolocationPosition> {
  return new Promise((resolver, rechazar) => {
    if (!navigator.geolocation) return rechazar(new Error("Este dispositivo no permite obtener la ubicación"));
    navigator.geolocation.getCurrentPosition(resolver, () => rechazar(new Error("No se pudo obtener la ubicación: active el GPS y conceda el permiso al navegador")), {
      enableHighAccuracy: true,
      timeout: 15_000,
    });
  });
}

// ---------- marcar (colaborador, pensado para el teléfono) ----------

/** Hora de Colombia, la misma con que se registra la marca. */
function Reloj() {
  const [ahora, setAhora] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setAhora(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <>
      <p className="text-5xl font-semibold tracking-tight tabular-nums">{ahora.toLocaleTimeString("es-CO", { timeZone: "America/Bogota", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })}</p>
      <p className="mt-1 text-sm text-slate-500">{hoyLargo()}</p>
    </>
  );
}

export function Marcar() {
  const cliente = useQueryClient();
  const [parametros, setParametros] = useSearchParams();
  const punto = parametros.get("p");
  const token = parametros.get("t");
  const hoy = hoyISO();
  const estado = useQuery({ queryKey: ["mis-marcas", hoy], queryFn: () => api<EstadoMarcacion>("/tiempos/marcaciones/mias", { query: { desde: hoy, hasta: hoy } }) });
  const [error, setError] = useState<unknown>(null);
  const [enviando, setEnviando] = useState<"qr" | "gps" | null>(null);
  const [hecha, setHecha] = useState<Marcacion | null>(null);
  const [confirmando, setConfirmando] = useState(false);

  const enviar = async (metodo: "qr" | "gps") => {
    setError(null);
    setEnviando(metodo);
    try {
      const cuerpo: Record<string, unknown> = { metodo };
      if (metodo === "qr") Object.assign(cuerpo, { punto_id: punto, token });
      else {
        const pos = await ubicacion();
        Object.assign(cuerpo, { latitud: pos.coords.latitude, longitud: pos.coords.longitude });
      }
      setHecha(await api<Marcacion>("/tiempos/marcaciones", { method: "POST", body: cuerpo }));
      navigator.vibrate?.(40);
      if (metodo === "qr") setParametros({}, { replace: true }); // el enlace del QR no se reutiliza
      await cliente.invalidateQueries({ queryKey: ["mis-marcas"] });
    } catch (e) {
      setError(e);
    } finally {
      setEnviando(null);
    }
  };

  // El botón confirma un momento antes de ofrecer la marca contraria: un segundo toque no registra la salida.
  useEffect(() => {
    if (!hecha) return;
    setConfirmando(true);
    const t = setTimeout(() => setConfirmando(false), 4000);
    return () => clearTimeout(t);
  }, [hecha]);

  const siguiente = estado.data?.siguiente ?? "entrada";
  const conQr = !!punto && !!token;
  const Icono = confirmando ? CheckmarkRegular : enviando ? null : conQr ? QrCodeRegular : FingerprintRegular;
  const ultimaEntrada = estado.data?.marcas.filter((m) => m.tipo === "entrada" && !m.anulada).at(-1);
  return (
    <div className="mx-auto max-w-md">
      <EncabezadoPagina titulo="Marcar asistencia" />
      <Tarjeta className="mb-4 px-6 pt-5 pb-6 text-center">
        {estado.isLoading ? <Cargando /> : (
          <>
            <Reloj />
            <p className="mt-3 flex justify-center"><Insignia tono={estado.data?.dentro ? "exito" : "neutro"}>{estado.data?.dentro ? (ultimaEntrada ? `Dentro desde ${ultimaEntrada.hora_local.slice(11)}` : "Dentro") : "Fuera"}</Insignia></p>
            <button
              type="button"
              disabled={!!enviando || confirmando}
              aria-busy={!!enviando}
              onClick={() => void enviar(conQr ? "qr" : "gps")}
              className={cn(
                "relative mx-auto my-6 grid size-44 touch-manipulation place-content-center place-items-center gap-1.5 rounded-full text-base font-semibold text-white transition-[background-color,scale] duration-200 outline-offset-4 focus-visible:outline-3 focus-visible:outline-marca-700 enabled:cursor-pointer enabled:active:scale-95 motion-reduce:transition-none",
                confirmando ? "bg-emerald-700" : "bg-marca-700 enabled:hover:bg-marca-800",
              )}
            >
              {Icono ? <Icono className={cn("size-12", confirmando && "confirma")} /> : <Spinner size="large" appearance="inverted" />}
              <span>{confirmando && hecha ? `${hecha.tipo === "entrada" ? "Entrada" : "Salida"} ${hecha.hora_local.slice(11)}` : enviando ? "Registrando" : `Marcar ${siguiente}`}</span>
              {confirmando && <span aria-hidden className="onda" />}
            </button>
            <p className="text-xs text-slate-500">
              {conQr ? "Código válido por 2 minutos" : "Con su ubicación o el QR del punto"} · Sus coordenadas no se guardan
            </p>
          </>
        )}
        {hecha && (
          <p role="status" className="mt-4 flex items-center justify-center gap-1.5 rounded-md bg-emerald-50 p-2 text-sm text-emerald-800">
            <CheckmarkCircleRegular className="size-4" /> {hecha.tipo === "entrada" ? "Entrada" : "Salida"} registrada: {hecha.hora_local.slice(11)}{hecha.punto && ` · ${hecha.punto}`}
          </p>
        )}
        <div className="mt-3 text-left"><AlertaError error={error} /></div>
      </Tarjeta>
      <Tarjeta className="p-4">
        <h2 className="mb-2 text-sm font-semibold">Marcas de hoy</h2>
        {!estado.data?.marcas.length ? <Vacio ilustracion="calendario" compacto>Sin marcas</Vacio> : (
          <ul className="divide-y divide-slate-100 text-sm">
            {estado.data.marcas.map((m) => (
              <li key={m.id} className={cn("flex items-center gap-2 py-2", m.anulada && "text-slate-500 line-through")}>
                {m.tipo === "entrada" ? <ArrowEnterRegular className="size-4 text-emerald-600" /> : <SignOutRegular className="size-4 text-slate-500" />}
                <span className="font-medium tabular-nums">{m.hora_local.slice(11)}</span>
                <span className="flex-1 capitalize">{m.tipo}</span>
                <span className="text-xs text-slate-500">{METODOS[m.metodo]}{m.punto ? ` · ${m.punto}` : ""}</span>
              </li>
            ))}
          </ul>
        )}
      </Tarjeta>
    </div>
  );
}

// ---------- jornadas (jefe y Talento Humano) ----------

function MarcaManual({ alCerrar }: { alCerrar: () => void }) {
  const personas = useDirectorio();
  const [colaborador, setColaborador] = useState("");
  const [tipo, setTipo] = useState<"entrada" | "salida">("entrada");
  const [dia, setDia] = useState(haceDias(1));
  const [hora, setHora] = useState("07:00");
  const [motivo, setMotivo] = useState("");
  const registrar = useAccion(
    () => api("/tiempos/marcaciones/manual", { method: "POST", body: { colaborador_id: colaborador, tipo, instante: `${dia}T${hora}:00`, motivo } }),
    { exito: "Marca registrada", invalidar: [["jornadas"]] },
  );
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); registrar.mutate(undefined, { onSuccess: alCerrar }); }}>
      <Campo etiqueta="Colaborador">
        <Seleccion required value={colaborador} onChange={(e) => setColaborador(e.target.value)}>
          <option value="">Seleccione…</option>
          {(personas.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
        </Seleccion>
      </Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Tipo"><Seleccion value={tipo} onChange={(e) => setTipo(e.target.value as "entrada" | "salida")}><option value="entrada">Entrada</option><option value="salida">Salida</option></Seleccion></Campo>
        <Campo etiqueta="Día"><Entrada type="date" required max={hoyISO()} value={dia} onChange={(e) => setDia(e.target.value)} /></Campo>
        <Campo etiqueta="Hora"><Entrada type="time" required value={hora} onChange={(e) => setHora(e.target.value)} /></Campo>
      </div>
      <Campo etiqueta="Motivo"><Entrada required minLength={5} value={motivo} onChange={(e) => setMotivo(e.target.value)} placeholder="Olvidó marcar la salida" /></Campo>
      <AlertaError error={registrar.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={registrar.isPending}>Registrar</Boton></PieFormulario>
    </form>
  );
}

function ListaJornadas() {
  const cliente = useQueryClient();
  const { puede, me } = useSesion();
  const [desde, setDesde] = useState(haceDias(7));
  const [hasta, setHasta] = useState(hoyISO());
  const [manual, setManual] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const lista = useQuery({ queryKey: ["jornadas", desde, hasta], queryFn: () => api<JornadaMarcada[]>("/tiempos/jornadas", { query: { desde, hasta } }) });
  const aprueba = puede("horas:registrar", "equipo");

  const [aprobando, setAprobando] = useState<JornadaMarcada | null>(null);
  const [enviando, setEnviando] = useState(false);
  const aprobar = async (j: JornadaMarcada, incluir: boolean) => {
    setError(null);
    setEnviando(true);
    try {
      await api("/tiempos/jornadas/aprobar", { method: "POST", body: { colaborador_id: j.colaborador_id, fecha: j.fecha, incluir_extra: incluir } });
      setAprobando(null);
      await Promise.all([cliente.invalidateQueries({ queryKey: ["jornadas"] }), cliente.invalidateQueries({ queryKey: ["pendientes"] }), cliente.invalidateQueries({ queryKey: ["horas"] })]);
    } catch (e) {
      setError(e);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="mb-3 flex flex-wrap items-end gap-2">
        <Campo etiqueta="Desde"><Entrada type="date" value={desde} max={hasta} onChange={(e) => setDesde(e.target.value)} /></Campo>
        <Campo etiqueta="Hasta"><Entrada type="date" value={hasta} min={desde} max={hoyISO()} onChange={(e) => setHasta(e.target.value)} /></Campo>
        {aprueba && <Boton className="ml-auto!" variante="secundario" onClick={() => setManual(true)}><AddRegular className="size-4" /> Marca manual</Boton>}
      </div>
      <AlertaError error={error ?? lista.error} />
      <Tarjeta>
        <Tabla
          filas={lista.data}
          cargando={lista.isLoading}
          clave={(j) => j.colaborador_id + j.fecha}
          vacio="Sin marcas" ilustracion="calendario"
          columnas={[
            { titulo: "Colaborador", celda: (j) => <CeldaPersona nombre={j.colaborador_nombre} /> },
            { titulo: "Fecha", celda: (j) => fecha(j.fecha) },
            { titulo: "Tramos", celda: (j) => j.intervalos.length ? <div className="flex flex-wrap gap-x-3">{j.intervalos.map(([a, b]) => <span key={a} className="whitespace-nowrap">{a}–{b}</span>)}</div> : "—" },
            { titulo: "Horas", className: "md:whitespace-nowrap", celda: (j) => <span className="tabular-nums">{Number(j.horas).toLocaleString("es-CO")}{j.ordinarias && <span className="text-xs text-slate-500"> / {Number(j.ordinarias).toLocaleString("es-CO")}</span>}</span> },
            { titulo: "Por encima", celda: (j) => (Number(j.extra) > 0 ? <span className="font-medium tabular-nums text-amber-700">{Number(j.extra).toLocaleString("es-CO")} h</span> : "—") },
            {
              titulo: "Estado",
              celda: (j) =>
                j.incompleta || j.ordinarias === null ? (
                  <><Insignia tono="peligro">{j.incompleta ? "Incompleta" : "Sin contrato vigente"}</Insignia>{j.observaciones.length > 0 && <p className="mt-1 text-xs text-slate-500">{j.observaciones.join(" · ")}</p>}</>
                ) : j.aprobada ? (
                  <Insignia tono="exito">{j.extra_autorizada === false && Number(j.extra) > 0 ? "Aprobada sin extras" : "Aprobada"}</Insignia>
                ) : <Insignia tono="aviso">Por aprobar</Insignia>,
            },
            {
              titulo: "",
              celda: (j) => aprueba && !j.aprobada && !j.incompleta && j.ordinarias !== null && j.colaborador_id !== me?.colaborador_id && <BotonAprobar tamano="sm" onClick={() => { setError(null); setAprobando(j); }}>Aprobar</BotonAprobar>,
            },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={!!aprobando} alCambiar={(a) => !a && setAprobando(null)} titulo="Aprobar jornada">
        {aprobando && (
          <div className="space-y-3 text-sm">
            <p><span className="font-medium">{aprobando.colaborador_nombre}</span> · {fecha(aprobando.fecha)}</p>
            <p>{aprobando.intervalos.map(([a, b]) => `${a}–${b}`).join(", ")}: {Number(aprobando.horas).toLocaleString("es-CO")} h trabajadas{aprobando.ordinarias && ` de ${Number(aprobando.ordinarias).toLocaleString("es-CO")} h pactadas`}.</p>
            {Number(aprobando.extra) > 0 && (
              <Aviso>{numero(aprobando.extra)} h por encima de la jornada. Se pagan solo si las autoriza.</Aviso>
            )}
            <AlertaError error={error} />
            <PieFormulario>
              {Number(aprobando.extra) > 0 ? (
                <>
                  <Boton variante="secundario" disabled={enviando} onClick={() => void aprobar(aprobando, false)}>Solo la jornada ordinaria</Boton>
                  <BotonAprobar cargando={enviando} onClick={() => void aprobar(aprobando, true)}>Autorizar horas extra</BotonAprobar>
                </>
              ) : <BotonAprobar cargando={enviando} onClick={() => void aprobar(aprobando, true)}>Aprobar</BotonAprobar>}
            </PieFormulario>
          </div>
        )}
      </Dialogo>
      <Dialogo abierto={manual} alCambiar={setManual} titulo="Registrar marca manual">{manual && <MarcaManual alCerrar={() => setManual(false)} />}</Dialogo>
    </>
  );
}

function NuevoPunto({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { sedes } = useCatalogoOrganizacion(empresa?.id);
  const [nombre, setNombre] = useState("");
  const [sede, setSede] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [radio, setRadio] = useState("100");
  const [error, setError] = useState<unknown>(null);
  const crear = useAccion(
    () => api("/tiempos/puntos-marcacion", { method: "POST", body: { empresa_id: empresa!.id, nombre, sede_id: sede || null, latitud: lat || null, longitud: lon || null, radio_m: lat ? Number(radio) : null } }),
    { exito: "Punto creado", invalidar: [["puntos-marcacion"]] },
  );
  const aqui = async () => {
    setError(null);
    try {
      const p = await ubicacion();
      setLat(p.coords.latitude.toFixed(6));
      setLon(p.coords.longitude.toFixed(6));
    } catch (e) {
      setError(e);
    }
  };
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); crear.mutate(undefined, { onSuccess: alCerrar }); }}>
      <Campo etiqueta="Nombre"><Entrada required minLength={2} value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Portería principal" /></Campo>
      <Campo etiqueta="Sede (opcional)"><Seleccion value={sede} onChange={(e) => setSede(e.target.value)}><option value="">—</option>{sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}</Seleccion></Campo>
      <fieldset className="space-y-2 rounded-md border border-slate-200 p-3">
        <legend className="px-1 text-sm font-medium">Geocerca (opcional)</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          <Campo etiqueta="Latitud"><Entrada inputMode="decimal" value={lat} onChange={(e) => setLat(e.target.value)} /></Campo>
          <Campo etiqueta="Longitud"><Entrada inputMode="decimal" value={lon} onChange={(e) => setLon(e.target.value)} /></Campo>
          <Campo etiqueta="Radio (m)"><Entrada type="number" min={20} max={2000} value={radio} onChange={(e) => setRadio(e.target.value)} /></Campo>
        </div>
        <Boton type="button" tamano="sm" variante="secundario" onClick={() => void aqui()}><MyLocationRegular className="size-4" /> Usar mi ubicación actual</Boton>
      </fieldset>
      <AlertaError error={error ?? crear.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={crear.isPending}>Crear</Boton></PieFormulario>
    </form>
  );
}

function Puntos() {
  const { empresa } = useEmpresa();
  const [nuevo, setNuevo] = useState(false);
  const puntos = useQuery({ queryKey: ["puntos-marcacion", empresa?.id], queryFn: () => api<PuntoMarcacion[]>("/tiempos/puntos-marcacion", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const retirar = useAccion((id: string) => api(`/tiempos/puntos-marcacion/${id}`, { method: "DELETE" }), { invalidar: [["puntos-marcacion"]] });
  return (
    <>
      <div className="mb-3 flex justify-end"><Boton onClick={() => setNuevo(true)}><AddRegular className="size-4" /> Nuevo punto</Boton></div>
      <Tarjeta>
        <Tabla
          filas={puntos.data}
          cargando={puntos.isLoading}
          clave={(p) => p.id}
          vacio="Sin puntos" ilustracion="lupa" accion={<Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}>Crear punto</Boton>}
          columnas={[
            { titulo: "Punto", celda: (p) => <span className="font-medium">{p.nombre}</span> },
            { titulo: "Marcación", celda: (p) => (p.radio_m ? <span className="inline-flex items-center gap-1 text-sm"><LocationRegular className="size-3.5" /> QR y ubicación ({p.radio_m} m)</span> : "Solo QR") },
            { titulo: "", className: "text-right", celda: (p) => <div className="flex items-center justify-end gap-2 max-md:justify-between"><Link to={`/puntos-marcacion/${p.id}/pantalla`} target="_blank" className="inline-flex items-center gap-1 text-sm font-medium text-marca-700 hover:underline"><DesktopRegular className="size-4" /> Abrir pantalla del QR</Link>
              <Boton type="button" tamano="icono" variante="fantasma" aria-label={`Retirar ${p.nombre}`} onClick={() => void confirmar({ titulo: `¿Retirar «${p.nombre}»?`, mensaje: "Las marcas se conservan.", accion: "Retirar", peligro: true }).then((ok) => ok && retirar.mutate(p.id))}><DeleteRegular /></Boton></div> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo punto" ancho="xl">{nuevo && <NuevoPunto alCerrar={() => setNuevo(false)} />}</Dialogo>
    </>
  );
}

export function Jornadas() {
  const { puede } = useSesion();
  return (
    <>
      <EncabezadoPagina titulo="Asistencia" ayuda="Al aprobar una jornada, sus recargos y horas extra pasan a Horas extra." />
      {puede("asistencia:gestionar", "empresa") ? (
        <Pestanas parametro="ver" pestanas={[{ id: "jornadas", titulo: "Jornadas", contenido: <ListaJornadas /> }, { id: "puntos", titulo: "Puntos de marcación", contenido: <Puntos /> }]} />
      ) : <ListaJornadas />}
    </>
  );
}

/** Pantalla para el televisor o la tableta del punto: QR que cambia cada 2 minutos y reloj. */
export function PantallaPunto() {
  const { id = "" } = useParams();
  const [ahora, setAhora] = useState(new Date());
  const qr = useQuery({
    queryKey: ["qr-punto", id],
    queryFn: () => api<{ token: string; url: string; expira_en_segundos: number }>(`/tiempos/puntos-marcacion/${id}/qr`),
    refetchInterval: (q) => Math.max((q.state.data?.expira_en_segundos ?? 30) * 1000, 5000),
    retry: (n, e) => !(e instanceof ApiError && e.status < 500) && n < 3,
  });
  useEffect(() => {
    const t = setInterval(() => setAhora(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="flex min-h-[80vh] flex-col items-center justify-center gap-5 text-center">
      <p className="flex items-center gap-2 text-5xl font-semibold tabular-nums"><ClockRegular className="size-10 text-marca-700" />{ahora.toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit" })}</p>
      <p className="text-lg text-slate-600">Escanee para marcar</p>
      <AlertaError error={qr.error} />
      {qr.data && <div className="rounded-2xl bg-white p-6 shadow-lg"><QRCodeSVG value={qr.data.url} size={340} level="M" /></div>}
    </div>
  );
}
