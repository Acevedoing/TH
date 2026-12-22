import { useQuery } from "@tanstack/react-query";
import { ArrowDownloadRegular, CheckmarkCircleRegular, CheckmarkStarburstRegular, ShieldErrorRegular } from "@fluentui/react-icons";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { LogoEccosis } from "@/components/Marca";
import { PadFirma } from "@/components/PadFirma";
import { AlertaError, Boton, Cargando, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Certificado, CumplimientoItem, MiSesion, SesionFormacion, Verificacion } from "@/lib/tipos";
import { abrirCertificado, Evaluacion, horaBogota, Semaforo } from "./comun";

export function TablaCertificados({ filas, cargando }: { filas?: Certificado[]; cargando?: boolean }) {
  return (
    <Tabla
      filas={filas}
      cargando={cargando}
      clave={(c) => c.id}
      vacio="Sin certificados."
      columnas={[
        { titulo: "Curso", celda: (c) => (<><p className="font-medium">{c.curso_nombre}</p><p className="text-xs text-slate-500">{c.origen === "externo" ? c.emisor_externo : "Interno"}</p></>) },
        { titulo: "Expedido", celda: (c) => fecha(c.emitido_el) },
        { titulo: "Vence", celda: (c) => (c.vence_el ? fecha(c.vence_el) : "No vence") },
        { titulo: "Código", celda: (c) => <span className="font-mono text-xs">{c.codigo_verificacion}</span> },
        { titulo: "", className: "text-right", celda: (c) => c.origen === "interno" && !c.revocado && <Boton tamano="sm" variante="secundario" onClick={() => abrirCertificado(c)}><ArrowDownloadRegular /> PDF</Boton> },
      ]}
    />
  );
}

/** Cumplimiento y certificados de un colaborador (Mi formación y pestaña del expediente). */
export function FormacionColaborador({ colaboradorId }: { colaboradorId: string }) {
  const { empresa } = useEmpresa();
  const cumplimiento = useQuery({
    queryKey: ["cumplimiento", empresa?.id, colaboradorId],
    queryFn: () => api<CumplimientoItem[]>("/formacion/cumplimiento", { query: { empresa_id: empresa!.id, colaborador_id: colaboradorId } }),
    enabled: !!empresa,
  });
  const certificados = useQuery({ queryKey: ["certificados", colaboradorId], queryFn: () => api<Certificado[]>("/formacion/certificados", { query: { colaborador_id: colaboradorId } }) });
  return (
    <div className="space-y-4">
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Formación obligatoria del cargo</h2>
        <Tabla
          filas={cumplimiento.data}
          cargando={cumplimiento.isLoading}
          clave={(d) => d.curso_id}
          vacio="El cargo no tiene formación obligatoria en la matriz."
          columnas={[
            { titulo: "Curso", celda: (d) => d.curso_nombre },
            { titulo: "Estado", celda: (d) => <Semaforo estado={d.estado} /> },
            { titulo: "Vence / límite", celda: (d) => fecha(d.vence_el ?? d.fecha_limite) },
          ]}
        />
      </Tarjeta>
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Certificados</h2>
        <TablaCertificados filas={certificados.data} cargando={certificados.isLoading} />
      </Tarjeta>
    </div>
  );
}

export function MiFormacion() {
  const { me } = useSesion();
  const [evaluando, setEvaluando] = useState<{ id: string; momento: "pre" | "post" } | null>(null);
  const sesiones = useQuery({ queryKey: ["mi-formacion"], queryFn: () => api<MiSesion[]>("/formacion/mis-sesiones") });
  if (!me?.colaborador_id) return <p className="text-sm text-slate-500">Su usuario no está vinculado a un colaborador.</p>;
  return (
    <>
      <EncabezadoPagina titulo="Mi formación" descripcion="Sus capacitaciones, evaluaciones y certificados." />
      <Tarjeta className="mb-4">
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Sesiones a las que está convocado</h2>
        <Tabla
          filas={sesiones.data}
          cargando={sesiones.isLoading}
          clave={(m) => m.sesion.id}
          vacio="No tiene sesiones programadas."
          columnas={[
            { titulo: "Curso", celda: (m) => <span className="font-medium">{m.sesion.curso_nombre}</span> },
            { titulo: "Cuándo y dónde", celda: (m) => (<><p>{horaBogota(m.sesion.inicio)}</p><p className="text-xs text-slate-500">{m.sesion.lugar}</p></>) },
            { titulo: "Asistencia", celda: (m) => (m.asistio ? <Insignia tono="exito">Registrada</Insignia> : <Insignia>Pendiente</Insignia>) },
            { titulo: "Resultado", celda: (m) => (m.post !== null ? <Insignia tono={m.aprobado ? "exito" : "peligro"}>{Number(m.post)}/100</Insignia> : "—") },
            {
              titulo: "",
              className: "text-right whitespace-nowrap",
              celda: (m) =>
                m.sesion.tiene_evaluacion && (
                  <div className="flex justify-end gap-1">
                    {m.pre === null && !m.asistio && <Boton tamano="sm" variante="secundario" onClick={() => setEvaluando({ id: m.sesion.id, momento: "pre" })}>Pre-test</Boton>}
                    {m.asistio && !m.aprobado && <Boton tamano="sm" onClick={() => setEvaluando({ id: m.sesion.id, momento: "post" })}>Evaluación final</Boton>}
                  </div>
                ),
            },
          ]}
        />
      </Tarjeta>
      <FormacionColaborador colaboradorId={me.colaborador_id} />
      <Dialogo abierto={!!evaluando} alCambiar={() => setEvaluando(null)} titulo={evaluando?.momento === "pre" ? "Evaluación inicial" : "Evaluación final"} ancho="xl">
        {evaluando && <Evaluacion sesionId={evaluando.id} momento={evaluando.momento} alTerminar={() => setEvaluando(null)} />}
      </Dialogo>
    </>
  );
}

/** Destino del QR: confirmar asistencia con firma. */
export function RegistrarAsistencia() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const navegar = useNavigate();
  const [firma, setFirma] = useState<string | null>(null);
  const [hecho, setHecho] = useState<MiSesion | null>(null);
  const sesion = useQuery({ queryKey: ["sesion-participante", id], queryFn: () => api<SesionFormacion>(`/formacion/sesiones/${id}`), retry: false });
  const registrar = useAccion(() => api<MiSesion>(`/formacion/sesiones/${id}/asistencia`, { method: "POST", body: { token: params.get("t"), firma_imagen: firma } }), {
    invalidar: [["mi-formacion"]],
  });

  if (sesion.isLoading) return <Cargando />;
  if (!sesion.data) return <AlertaError error={sesion.error} />;
  return (
    <div className="mx-auto max-w-md">
      <Tarjeta className="p-5">
        <p className="text-xs uppercase tracking-wide text-slate-500">Registro de asistencia</p>
        <h1 className="text-lg font-semibold">{sesion.data.curso_nombre}</h1>
        <p className="mb-4 text-sm text-slate-500">{horaBogota(sesion.data.inicio)} · {sesion.data.lugar}</p>
        {hecho ? (
          <div className="space-y-3 text-center">
            <CheckmarkCircleRegular className="mx-auto size-12 text-emerald-600" />
            <p className="font-medium">Asistencia registrada</p>
            {hecho.sesion.tiene_evaluacion ? <Boton onClick={() => navegar("/mi-formacion")}>Presentar la evaluación final</Boton> : <p className="text-sm text-slate-600">Su certificado quedó disponible en Mi formación.</p>}
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-sm font-medium text-slate-700">Firme para confirmar su asistencia</p>
            <PadFirma alCambiar={setFirma} />
            <AlertaError error={registrar.error} />
            <Boton className="w-full!" disabled={!firma} cargando={registrar.isPending} onClick={() => registrar.mutate(undefined, { onSuccess: setHecho })}>Registrar asistencia</Boton>
          </div>
        )}
      </Tarjeta>
    </div>
  );
}

/** Verificación pública de certificados (sin iniciar sesión). */
export function VerificarCertificado() {
  const { codigo: inicial = "" } = useParams();
  const [codigo, setCodigo] = useState(inicial);
  const [consultado, setConsultado] = useState(inicial);
  const v = useQuery({
    queryKey: ["verificar", consultado],
    queryFn: () => fetch(`/api/v1/publico/certificados/${encodeURIComponent(consultado)}`).then((r) => r.json() as Promise<Verificacion>),
    enabled: !!consultado,
  });
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    setConsultado(codigo.trim());
  };
  return (
    <div className="grid min-h-screen place-items-center bg-slate-100 p-4">
      <div className="w-full max-w-md space-y-4">
        <div className="space-y-3"><LogoEccosis alto={40} /><h1 className="text-lg font-semibold">Verificación de certificados</h1></div>
        <form onSubmit={enviar} className="flex gap-2">
          <Entrada placeholder="Código, p. ej. ABCD-EFGH-JKLM" value={codigo} onChange={(e) => setCodigo(e.target.value)} className="font-mono! uppercase!" />
          <Boton type="submit">Verificar</Boton>
        </form>
        {v.isLoading && <Cargando />}
        {v.data && (
          <Tarjeta className="p-5">
            {v.data.valido ? (
              <p className="mb-4 flex items-center gap-2 font-semibold text-emerald-700"><CheckmarkStarburstRegular className="size-5" /> Certificado auténtico y vigente</p>
            ) : (
              <p className="mb-4 flex items-center gap-2 font-semibold text-red-700"><ShieldErrorRegular className="size-5" /> {v.data.estado === "no_existe" ? "No existe un certificado con ese código" : `Certificado ${v.data.estado}`}</p>
            )}
            {v.data.titular && (
              <dl className="grid gap-3 sm:grid-cols-2">
                <Dato titulo="Titular">{v.data.titular}</Dato>
                <Dato titulo="Documento">{v.data.documento}</Dato>
                <Dato titulo="Curso">{v.data.curso}</Dato>
                <Dato titulo="Intensidad">{v.data.horas ? `${Number(v.data.horas)} horas` : ""}</Dato>
                <Dato titulo="Expedido">{fecha(v.data.emitido_el)}</Dato>
                <Dato titulo="Vence">{v.data.vence_el ? fecha(v.data.vence_el) : "No vence"}</Dato>
                <Dato titulo="Empresa">{v.data.empresa}</Dato>
              </dl>
            )}
          </Tarjeta>
        )}
        <p className="text-center text-xs text-slate-500"><Link to="/login" className="hover:underline">Ingresar a la plataforma</Link></p>
      </div>
    </div>
  );
}
