import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { AlertaError, AreaTexto, Aviso, Boton, Campo, Cargando, Dato, Dialogo, Entrada, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { cn, cop, ETIQUETAS, etiqueta, fecha, hoyISO, numero } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Contrato, Otrosi } from "@/lib/tipos";
import { DocumentosContrato } from "./GenerarDocumento";
import { MODALIDADES } from "./NuevoContrato";

const CAUSALES = ["renuncia", "mutuo_acuerdo", "justa_causa_empleador", "sin_justa_causa", "vencimiento_plazo", "fin_obra", "periodo_prueba", "pension", "fallecimiento"];

const CAMPOS_OTROSI: Record<string, string> = {
  salario: "Salario",
  tipo_salario: "Tipo de salario",
  cargo_id: "Cargo",
  area_id: "Área",
  sede_id: "Sede",
  centro_costo_id: "Centro de costo",
  jefe_id: "Jefe inmediato",
  horas_semanales: "Jornada semanal",
  sabado_laboral: "Sábado laboral",
};

type Accion = "preaviso" | "prorroga" | "vencimiento" | "otrosi" | "terminar" | null;

/** Formulario simple de una acción sobre el contrato (preaviso, prórroga, terminación…). */
function FormAccion<T extends Record<string, unknown>>({
  ruta,
  exito,
  contratoId,
  valores,
  aCuerpo,
  alCerrar,
  boton,
  peligro,
  children,
}: {
  ruta: string;
  exito: string;
  contratoId: string;
  valores: T;
  aCuerpo?: (d: T) => unknown;
  alCerrar: () => void;
  boton: string;
  peligro?: boolean;
  children: (register: ReturnType<typeof useForm<T>>["register"]) => ReactNode;
}) {
  const { register, handleSubmit } = useForm<T>({ defaultValues: valores as never });
  const enviar = useAccion((d: T) => api(`/contratos/${contratoId}/${ruta}`, { method: "POST", body: aCuerpo ? aCuerpo(d) : d }), {
    exito,
    invalidar: [["contrato", contratoId], ["contratos"], ["otrosies", contratoId], ["colaborador"], ["colaboradores"]],
  });
  return (
    <form onSubmit={handleSubmit((d) => enviar.mutate(d as T, { onSuccess: alCerrar }))} className="space-y-3">
      {children(register)}
      <AlertaError error={enviar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" variante={peligro ? "peligro" : "primario"} cargando={enviar.isPending}>{boton}</Boton>
      </PieFormulario>
    </form>
  );
}

export function DetalleContrato() {
  const { id = "" } = useParams();
  const { puede } = useSesion();
  const [accion, setAccion] = useState<Accion>(null);
  const contrato = useQuery({ queryKey: ["contrato", id], queryFn: () => api<Contrato>(`/contratos/${id}`) });
  const otrosies = useQuery({ queryKey: ["otrosies", id], queryFn: () => api<Otrosi[]>(`/contratos/${id}/otrosies`) });
  const k = contrato.data;
  const { cargos, areas, sedes, centros } = useCatalogoOrganizacion(k?.empresa_id);

  const procesar = useAccion(() => api<Contrato>(`/contratos/${id}/procesar-vencimiento`, { method: "POST", query: { hoy: hoyISO() } }), {
    invalidar: [["contrato", id], ["contratos"], ["otrosies", id]],
  });

  if (contrato.isLoading) return <Cargando />;
  if (!k) return <AlertaError error={contrato.error ?? new Error("Contrato no encontrado")} />;

  const gestiona = puede("contratos:gestionar", "empresa") && k.estado === "vigente";
  const esFijo = k.tipo === "fijo";
  const vencido = !!k.fecha_fin_vigente && k.fecha_fin_vigente < hoyISO();
  const cerrar = () => setAccion(null);
  const lateral = !!k.terminacion || esFijo || k.prorrogas.length > 0;
  /** Valor de un otrosí como lo lee una persona: nombres en lugar de identificadores. */
  const valorCambio = (campo: string, v: unknown) => {
    if (v === null || v === undefined || v === "") return "sin dato";
    const s = String(v);
    if (campo === "cargo_id") return nombrePor(cargos, s, "nombre");
    if (campo === "area_id") return nombrePor(areas, s, "nombre");
    if (campo === "sede_id") return nombrePor(sedes, s, "nombre");
    if (campo === "centro_costo_id") return nombrePor(centros, s, "codigo");
    if (campo === "salario") return cop(s);
    if (campo === "horas_semanales") return `${numero(s)} h`;
    if (typeof v === "boolean") return v ? "Sí" : "No";
    if (campo.endsWith("_id")) return "registrado";
    return /^\d{4}-\d{2}-\d{2}$/.test(s) ? fecha(s) : etiqueta(s);
  };

  return (
    <>
      <Link to="/contratos" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
        <ArrowLeftRegular className="size-4" /> Contratos
      </Link>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold">{etiqueta(k.tipo)}</h1>
            <Insignia tono={k.estado === "vigente" ? "exito" : "neutro"}>{etiqueta(k.estado)}</Insignia>
          </div>
          <p className="text-sm text-slate-500">
            {k.numero} ·{" "}
            <Link className="font-medium text-marca-700 hover:underline" to={`/colaboradores/${k.colaborador_id}`}>{k.colaborador_nombre ?? "Ver colaborador"}</Link>
          </p>
        </div>
        {gestiona && (
          <div className="flex flex-wrap gap-2">
            {esFijo && <Boton variante="secundario" onClick={() => setAccion("preaviso")}>Registrar preaviso</Boton>}
            {esFijo && <Boton variante="secundario" onClick={() => setAccion("prorroga")}>Prórroga pactada</Boton>}
            {esFijo && vencido && (
              <Boton
                variante="secundario"
                cargando={procesar.isPending}
                onClick={() => procesar.mutate(undefined, { onSuccess: (r) => toast.success(r.tipo === "indefinido" ? "Superó el tope legal: el contrato pasó a término indefinido" : "Prórroga automática registrada") })}
              >
                Procesar vencimiento
              </Boton>
            )}
            <Boton variante="secundario" onClick={() => setAccion("otrosi")}>Otrosí</Boton>
            <Boton variante="peligro" onClick={() => setAccion("terminar")}>Terminar</Boton>
          </div>
        )}
      </div>
      <AlertaError error={procesar.error} />
      {k.advertencias.length > 0 && <div className="mb-4"><Aviso>{k.advertencias.join(" ")}</Aviso></div>}

      <div className="grid gap-4 lg:grid-cols-3">
        <Tarjeta className={cn("p-5", lateral ? "lg:col-span-2" : "lg:col-span-3")}>
          <h2 className="mb-4 text-sm font-semibold">Condiciones</h2>
          <dl className={cn("grid grid-cols-2 gap-4 sm:grid-cols-3", !lateral && "xl:grid-cols-5")}>
            <Dato titulo="Cargo">{nombrePor(cargos, k.cargo_id, "nombre")}</Dato>
            <Dato titulo="Área">{nombrePor(areas, k.area_id, "nombre")}</Dato>
            <Dato titulo="Sede">{nombrePor(sedes, k.sede_id, "nombre")}</Dato>
            <Dato titulo="Centro de costo">{nombrePor(centros, k.centro_costo_id, "codigo")}</Dato>
            <Dato titulo="Salario">{`${cop(k.salario)} · ${etiqueta(k.tipo_salario)}`}</Dato>
            <Dato titulo="Jornada">{`${numero(k.horas_semanales)} h/semana`}</Dato>
            <Dato titulo="Modalidad">{etiqueta(k.modalidad)}</Dato>
            <Dato titulo="Sábado">{k.sabado_laboral ? "Laboral" : "No laboral"}</Dato>
            <Dato titulo="Inicio">{fecha(k.fecha_inicio)}</Dato>
            <Dato titulo="Periodo de prueba">{k.periodo_prueba_dias ? `${k.periodo_prueba_dias} días` : "Sin periodo de prueba"}</Dato>
            {k.fecha_fin_pactada && <Dato titulo="Fin pactado">{fecha(k.fecha_fin_pactada)}</Dato>}
            {k.fecha_fin_vigente && <Dato titulo="Vence (con prórrogas)">{fecha(k.fecha_fin_vigente)}</Dato>}
            {esFijo && <Dato titulo="Preaviso notificado">{k.preaviso_notificado_el ? fecha(k.preaviso_notificado_el) : "No"}</Dato>}
          </dl>
          {k.descripcion_obra && (
            <div className="mt-4">
              <Dato titulo="Obra o labor contratada">{k.descripcion_obra}</Dato>
            </div>
          )}
        </Tarjeta>

        {lateral && <div className="space-y-4">
          {k.terminacion && (
            <Tarjeta className="border-slate-300 p-5">
              <h2 className="mb-3 text-sm font-semibold">Terminación</h2>
              <dl className="space-y-3">
                <Dato titulo="Fecha">{fecha(k.terminacion.fecha)}</Dato>
                <Dato titulo="Causal">{etiqueta(k.terminacion.causal)}</Dato>
                <Dato titulo="Clasificación del retiro"><Insignia>{etiqueta(k.terminacion.clasificacion)}</Insignia></Dato>
                {k.terminacion.observaciones && <Dato titulo="Observaciones">{k.terminacion.observaciones}</Dato>}
              </dl>
            </Tarjeta>
          )}
          {esFijo || k.prorrogas.length ? (
            <Tarjeta>
              <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Prórrogas</h2>
              <Tabla
                filas={k.prorrogas}
                clave={(p) => String(p.numero)}
                vacio="Sin prórrogas."
                columnas={[
                  { titulo: "N.º", celda: (p) => p.numero },
                  { titulo: "Periodo", celda: (p) => `${fecha(p.fecha_inicio)} – ${fecha(p.fecha_fin)}` },
                  { titulo: "Origen", celda: (p) => <Insignia tono={p.origen === "automatica" ? "aviso" : "neutro"}>{p.origen === "automatica" ? "Automática" : "Pactada"}</Insignia> },
                ]}
              />
            </Tarjeta>
          ) : null}
        </div>}
      </div>

      <Tarjeta className="mt-4">
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Otrosíes</h2>
        <Tabla
          filas={otrosies.data}
          cargando={otrosies.isLoading}
          clave={(o) => o.id}
          vacio="Sin modificaciones."
          columnas={[
            { titulo: "Vigente desde", celda: (o) => fecha(o.vigente_desde) },
            { titulo: "Descripción", celda: (o) => o.descripcion },
            {
              titulo: "Cambios",
              celda: (o) => (
                <ul className="text-xs">
                  {Object.keys(o.valor_nuevo).map((campo) => (
                    <li key={campo}>
                      <span className="text-slate-500">{CAMPOS_OTROSI[campo] ?? etiqueta(campo)}:</span> <s className="text-slate-500">{valorCambio(campo, o.valor_anterior[campo])}</s> → <span className="font-medium">{valorCambio(campo, o.valor_nuevo[campo])}</span>
                    </li>
                  ))}
                </ul>
              ),
            },
          ]}
        />
      </Tarjeta>

      {puede("contratos:gestionar", "empresa") && k.estado !== "anulado" && <DocumentosContrato contrato={k} otrosies={otrosies.data ?? []} />}

      <Dialogo abierto={accion === "preaviso"} alCambiar={cerrar} titulo="Registrar preaviso de no prórroga" descripcion={`Debe notificarse por escrito al menos 30 días antes del vencimiento (${fecha(k.fecha_fin_vigente)}).`}>
        <FormAccion ruta="preaviso" exito="Preaviso registrado" contratoId={id} valores={{ fecha_notificacion: hoyISO() }} alCerrar={cerrar} boton="Registrar">
          {(register) => <Campo etiqueta="Fecha de notificación"><Entrada type="date" required {...register("fecha_notificacion")} /></Campo>}
        </FormAccion>
      </Dialogo>

      <Dialogo abierto={accion === "prorroga"} alCambiar={cerrar} titulo="Prórroga pactada" descripcion="Si el término inicial es menor a un año: hasta 3 prórrogas iguales o inferiores; desde la cuarta, mínimo un año. Tope acumulado: 4 años.">
        <FormAccion ruta="prorrogas" exito="Prórroga registrada" contratoId={id} valores={{ fecha_fin: "" }} alCerrar={cerrar} boton="Prorrogar">
          {(register) => <Campo etiqueta="Nueva fecha de terminación"><Entrada type="date" required {...register("fecha_fin")} /></Campo>}
        </FormAccion>
      </Dialogo>

      <Dialogo abierto={accion === "otrosi"} alCambiar={cerrar} titulo="Otrosí" descripcion="Solo se envían los campos que cambian. Las condiciones se vuelven a validar contra la norma vigente." ancho="2xl">
        <FormAccion
          ruta="otrosies"
          exito="Otrosí registrado"
          contratoId={id}
          alCerrar={cerrar}
          boton="Registrar otrosí"
          valores={{ vigente_desde: hoyISO(), descripcion: "", salario: k.salario, cargo_id: k.cargo_id, area_id: k.area_id ?? "", sede_id: k.sede_id ?? "", centro_costo_id: k.centro_costo_id ?? "", horas_semanales: k.horas_semanales, modalidad: k.modalidad }}
          aCuerpo={(d) => {
            const actuales: Record<string, unknown> = { salario: k.salario, cargo_id: k.cargo_id, area_id: k.area_id ?? "", sede_id: k.sede_id ?? "", centro_costo_id: k.centro_costo_id ?? "", horas_semanales: k.horas_semanales, modalidad: k.modalidad };
            const cambios = Object.fromEntries(Object.entries(d).filter(([c, v]) => c in actuales && String(v) !== String(actuales[c])).map(([c, v]) => [c, v === "" ? null : v]));
            return { vigente_desde: d.vigente_desde, descripcion: d.descripcion, ...cambios };
          }}
        >
          {(register) => (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <Campo etiqueta="Vigente desde"><Entrada type="date" required {...register("vigente_desde")} /></Campo>
                <Campo etiqueta="Salario"><Entrada inputMode="decimal" {...register("salario")} /></Campo>
                <Campo etiqueta="Cargo"><Seleccion {...register("cargo_id")}>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion></Campo>
                <Campo etiqueta="Horas semanales"><Entrada inputMode="decimal" {...register("horas_semanales")} /></Campo>
                <Campo etiqueta="Área"><Seleccion {...register("area_id")}><option value="">—</option>{areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}</Seleccion></Campo>
                <Campo etiqueta="Sede"><Seleccion {...register("sede_id")}><option value="">—</option>{sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}</Seleccion></Campo>
                <Campo etiqueta="Centro de costo"><Seleccion {...register("centro_costo_id")}><option value="">—</option>{centros.map((c) => <option key={c.id} value={c.id}>{c.codigo} · {c.nombre}</option>)}</Seleccion></Campo>
                <Campo etiqueta="Modalidad"><Seleccion {...register("modalidad")}>{MODALIDADES.map((m) => <option key={m} value={m}>{ETIQUETAS[m]}</option>)}</Seleccion></Campo>
              </div>
              <Campo etiqueta="Descripción del cambio"><AreaTexto required {...register("descripcion")} /></Campo>
            </>
          )}
        </FormAccion>
      </Dialogo>

      <Dialogo abierto={accion === "terminar"} alCambiar={cerrar} titulo="Terminar contrato" descripcion="La causal define si el retiro cuenta como voluntario o involuntario en la analítica de rotación.">
        <FormAccion
          ruta="terminar"
          exito="Contrato terminado"
          contratoId={id}
          alCerrar={cerrar}
          boton="Terminar contrato"
          peligro
          valores={{ fecha: k.fecha_fin_vigente ?? hoyISO(), causal: k.tipo === "fijo" ? "vencimiento_plazo" : "renuncia", observaciones: "" }}
          aCuerpo={(d) => ({ ...d, observaciones: d.observaciones || null })}
        >
          {(register) => (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <Campo etiqueta="Fecha de terminación"><Entrada type="date" required {...register("fecha")} /></Campo>
                <Campo etiqueta="Causal"><Seleccion {...register("causal")}>{CAUSALES.map((c) => <option key={c} value={c}>{ETIQUETAS[c]}</option>)}</Seleccion></Campo>
              </div>
              <Campo etiqueta="Observaciones"><AreaTexto {...register("observaciones")} /></Campo>
            </>
          )}
        </FormAccion>
      </Dialogo>
    </>
  );
}
