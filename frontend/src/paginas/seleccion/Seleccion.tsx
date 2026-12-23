import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AddRegular, ArrowLeftRegular, ArrowRightRegular, CopyRegular, DocumentRegular, OpenRegular, PersonAvailableRegular, StarFilled } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { confirmar, pedir } from "@/components/Dialogos";
import { Iniciales } from "@/components/Iniciales";
import { AlertaError, AreaTexto, Aviso, Boton, BotonEnlace, Campo, Cargando, Casilla, Dato, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Seleccion as Select, Tabla, Tarjeta } from "@/components/ui";
import { abrirArchivo, api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, contar, cop, fecha, fechaHora, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { DetallePostulacion, EstadoPostulacion, EstadoVacante, PostulacionCandidato, Vacante } from "@/lib/tipos";
import { useDirectorio } from "../personas/Personas";

const ETAPAS: { estado: EstadoPostulacion; titulo: string }[] = [
  { estado: "recibida", titulo: "Recibidas" },
  { estado: "preseleccion", titulo: "Preselección" },
  { estado: "entrevista", titulo: "Entrevista" },
  { estado: "pruebas", titulo: "Pruebas" },
  { estado: "oferta", titulo: "Oferta" },
  { estado: "contratada", titulo: "Contratados" },
];
const ESTADO_VACANTE: Record<EstadoVacante, { texto: string; tono: "neutro" | "exito" | "aviso" | "info" }> = {
  borrador: { texto: "Borrador", tono: "neutro" },
  publicada: { texto: "Publicada", tono: "exito" },
  cerrada: { texto: "Cerrada", tono: "aviso" },
  cubierta: { texto: "Cubierta", tono: "info" },
};
const TIPOS = { indefinido: "Término indefinido", fijo: "Término fijo", obra_labor: "Obra o labor", aprendizaje: "Aprendizaje SENA", practica_laboral: "Práctica laboral", ocasional: "Ocasional" };
const MODALIDADES = { presencial: "Presencial", remoto: "Remoto", teletrabajo: "Teletrabajo", trabajo_en_casa: "Trabajo en casa", hibrido: "Híbrido" };

const enlacePublico = (codigo: string) => `${window.location.origin}/empleos/${codigo}`;

function Embudo({ v }: { v: Vacante }) {
  const total = Object.values(v.embudo).reduce((a, b) => a + (b ?? 0), 0);
  if (!total) return <span className="text-xs text-slate-500">Sin postulaciones</span>;
  return (
    <span className="flex flex-wrap gap-x-2 text-xs text-slate-600">
      <span className="font-medium">{total} en total</span>
      {ETAPAS.filter((e) => v.embudo[e.estado]).map((e) => <span key={e.estado}>{e.titulo.toLowerCase()}: {v.embudo[e.estado]}</span>)}
    </span>
  );
}

function NuevaVacante({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { cargos, areas, sedes } = useCatalogoOrganizacion(empresa?.id);
  const personas = useDirectorio();
  const { register, handleSubmit } = useForm({
    defaultValues: { titulo: "", cargo_id: "", area_id: "", sede_id: "", responsable_id: "", descripcion: "", requisitos: "", tipo_contrato: "indefinido", modalidad: "presencial", salario_min: "", salario_max: "", mostrar_salario: false, cupos: "1", cierra_el: "" },
  });
  const crear = useAccion(
    (d: Record<string, unknown>) =>
      api<Vacante>("/seleccion/vacantes", {
        method: "POST",
        body: { ...d, empresa_id: empresa!.id, area_id: d.area_id || null, sede_id: d.sede_id || null, responsable_id: d.responsable_id || null, requisitos: d.requisitos || null, salario_min: d.salario_min || null, salario_max: d.salario_max || null, cierra_el: d.cierra_el || null, cupos: Number(d.cupos) },
      }),
    { exito: "Vacante creada en borrador", invalidar: [["vacantes"]] },
  );
  return (
    <form className="space-y-3" onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))}>
      <Campo etiqueta="Título del aviso"><Entrada required minLength={5} {...register("titulo")} placeholder="Técnico de mantenimiento" /></Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Cargo"><Select required {...register("cargo_id")}><option value="">Seleccione…</option>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Select></Campo>
        <Campo etiqueta="Área"><Select {...register("area_id")}><option value="">—</option>{areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}</Select></Campo>
        <Campo etiqueta="Sede"><Select {...register("sede_id")}><option value="">—</option>{sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}</Select></Campo>
      </div>
      <Campo etiqueta="Jefe que entrevista (opcional)" ayuda="Verá los candidatos y registrará entrevistas; será el jefe inmediato en el contrato.">
        <Select {...register("responsable_id")}><option value="">—</option>{(personas.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.nombre}{p.cargo ? ` — ${p.cargo}` : ""}</option>)}</Select>
      </Campo>
      <Campo etiqueta="Descripción del cargo"><AreaTexto required minLength={20} rows={4} {...register("descripcion")} /></Campo>
      <Campo etiqueta="Requisitos (opcional)"><AreaTexto rows={3} {...register("requisitos")} /></Campo>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Tipo de contrato"><Select {...register("tipo_contrato")}>{Object.entries(TIPOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Campo>
        <Campo etiqueta="Modalidad"><Select {...register("modalidad")}>{Object.entries(MODALIDADES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Campo>
        <Campo etiqueta="Cupos"><Entrada type="number" min={1} max={100} {...register("cupos")} /></Campo>
        <Campo etiqueta="Salario desde"><Entrada type="number" min={0} {...register("salario_min")} /></Campo>
        <Campo etiqueta="Salario hasta"><Entrada type="number" min={0} {...register("salario_max")} /></Campo>
        <Campo etiqueta="Recibe hasta (opcional)"><Entrada type="date" min={hoyISO()} {...register("cierra_el")} /></Campo>
      </div>
      <Casilla etiqueta="Mostrar salario en el portal" {...register("mostrar_salario")} />
      <AlertaError error={crear.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton><Boton type="submit" cargando={crear.isPending}>Crear vacante</Boton></PieFormulario>
    </form>
  );
}

export function Vacantes() {
  const { empresa } = useEmpresa();
  const { puede } = useSesion();
  const [nueva, setNueva] = useState(false);
  const lista = useQuery({ queryKey: ["vacantes", empresa?.id], queryFn: () => api<Vacante[]>("/seleccion/vacantes", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const gestiona = puede("seleccion:gestionar", "empresa");
  return (
    <>
      <EncabezadoPagina
        titulo="Selección"
        acciones={gestiona && (
          <div className="flex flex-wrap gap-2">
            <BotonEnlace a="/empleos" nuevaPestana variante="secundario"><OpenRegular className="size-4" /> Ver portal</BotonEnlace>
            <Boton onClick={() => setNueva(true)}><AddRegular className="size-4" /> Nueva vacante</Boton>
          </div>
        )}
      />
      <Tarjeta>
        <Tabla
          filas={lista.data}
          cargando={lista.isLoading}
          clave={(v) => v.id}
          vacio="Sin vacantes"
          ilustracion="personas"
          accion={gestiona && <Boton tamano="sm" variante="secundario" onClick={() => setNueva(true)}>Publicar vacante</Boton>}
          columnas={[
            { titulo: "Vacante", celda: (v) => <Link to={`/seleccion/vacantes/${v.id}`} className="font-medium text-marca-800 hover:underline">{v.titulo}<span className="block text-xs font-normal text-slate-500">{v.cargo}{v.responsable ? ` · entrevista ${v.responsable}` : ""}</span></Link> },
            { titulo: "Estado", celda: (v) => <span><Insignia tono={ESTADO_VACANTE[v.estado].tono}>{ESTADO_VACANTE[v.estado].texto}</Insignia>{v.dias_abierta !== null && <span className="block text-xs text-slate-500">{contar(v.dias_abierta, "día")} publicada</span>}</span> },
            { titulo: "Postulaciones", celda: (v) => <Embudo v={v} /> },
            { titulo: "Cupos", celda: (v) => `${v.embudo.contratada ?? 0} de ${v.cupos}` },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Nueva vacante" ancho="2xl">{nueva && <NuevaVacante alCerrar={() => setNueva(false)} />}</Dialogo>
    </>
  );
}

function Convertir({ p, v, alCerrar }: { p: DetallePostulacion; v: Vacante; alCerrar: (colaboradorId?: string) => void }) {
  const { register, handleSubmit } = useForm({
    defaultValues: { fecha_nacimiento: "", sexo: "F", email_corporativo: "", fecha_inicio: hoyISO(), fecha_fin_pactada: "", salario: v.salario_min ?? "", horas_semanales: "42", periodo_prueba_dias: "60", sabado_laboral: false, descripcion_obra: "" },
  });
  const convertir = useAccion(
    (d: Record<string, unknown>) =>
      api<{ colaborador_id: string; advertencias: string[] }>(`/seleccion/postulaciones/${p.id}/convertir`, {
        method: "POST",
        body: { ...d, email_corporativo: d.email_corporativo || null, fecha_fin_pactada: d.fecha_fin_pactada || null, descripcion_obra: d.descripcion_obra || null, periodo_prueba_dias: Number(d.periodo_prueba_dias) },
      }),
    { invalidar: [["vacantes"], ["vacante", v.id], ["postulaciones", v.id], ["colaboradores"]] },
  );
  return (
    <form className="space-y-3" onSubmit={handleSubmit((d) => convertir.mutate(d, { onSuccess: (r) => { r.advertencias.forEach((a) => toast.warning(a)); toast.success(`${p.nombre} ya es colaborador`); alCerrar(r.colaborador_id); } }))}>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Fecha de nacimiento"><Entrada type="date" required max={hoyISO()} {...register("fecha_nacimiento")} /></Campo>
        <Campo etiqueta="Sexo"><Select {...register("sexo")}><option value="F">Femenino</option><option value="M">Masculino</option><option value="I">Indeterminado</option></Select></Campo>
        <Campo etiqueta="Correo corporativo"><Entrada type="email" {...register("email_corporativo")} /></Campo>
        <Campo etiqueta="Fecha de inicio"><Entrada type="date" required {...register("fecha_inicio")} /></Campo>
        {v.tipo_contrato === "fijo" && <Campo etiqueta="Fecha de terminación"><Entrada type="date" required {...register("fecha_fin_pactada")} /></Campo>}
        <Campo etiqueta="Salario mensual"><Entrada type="number" required min={1} {...register("salario")} /></Campo>
        <Campo etiqueta="Horas semanales"><Entrada type="number" required min={1} step="0.5" {...register("horas_semanales")} /></Campo>
        <Campo etiqueta="Periodo de prueba (días)"><Entrada type="number" min={0} {...register("periodo_prueba_dias")} /></Campo>
      </div>
      {v.tipo_contrato === "obra_labor" && <Campo etiqueta="Obra o labor"><AreaTexto required rows={2} {...register("descripcion_obra")} /></Campo>}
      <Casilla etiqueta="Sábado laboral" {...register("sabado_laboral")} />
      <p className="text-xs text-slate-500">Al ingresar debe firmar la autorización de datos como colaborador.</p>
      <AlertaError error={convertir.error} />
      <PieFormulario><Boton type="button" variante="secundario" onClick={() => alCerrar()}>Cancelar</Boton><Boton type="submit" cargando={convertir.isPending}><PersonAvailableRegular className="size-4" /> Contratar</Boton></PieFormulario>
    </form>
  );
}

function Estrellas({ valor }: { valor: number | null }) {
  if (!valor) return null;
  return <span className="inline-flex items-center gap-0.5 text-xs text-amber-700" role="img" aria-label={`Calificación ${valor} de 5`}><StarFilled className="size-3" />{valor}</span>;
}

function DetalleCandidato({ id, v, contratar = false, alCerrar }: { id: string; v: Vacante; /** Abre directamente el formulario de contratación. */ contratar?: boolean; alCerrar: () => void }) {
  const cliente = useQueryClient();
  const { puede } = useSesion();
  const gestiona = puede("seleccion:gestionar", "empresa");
  const d = useQuery({ queryKey: ["postulacion", id], queryFn: () => api<DetallePostulacion>(`/seleccion/postulaciones/${id}`) });
  const [texto, setTexto] = useState("");
  const [tipo, setTipo] = useState<"nota" | "entrevista">("entrevista");
  const [calificacion, setCalificacion] = useState("");
  const [convirtiendo, setConvirtiendo] = useState(contratar);
  const [error, setError] = useState<unknown>(null);
  const refrescar = () => Promise.all([["postulacion", id], ["postulaciones", v.id], ["vacantes"], ["vacante", v.id], ["pendientes"]].map((queryKey) => cliente.invalidateQueries({ queryKey })));
  const nota = useAccion(() => api(`/seleccion/postulaciones/${id}/notas`, { method: "POST", body: { tipo, texto, calificacion: calificacion ? Number(calificacion) : null } }), {});
  const mover = async (estado: EstadoPostulacion) => {
    setError(null);
    let motivo: string | null = null;
    if (estado === "descartada") {
      const r = await pedir({ titulo: "Descartar candidato", mensaje: "El candidato no ve el motivo.", campos: [{ nombre: "motivo", etiqueta: "Motivo", tipo: "area", requerido: true, min: 5 }], accion: "Descartar" });
      if (!r) return;
      motivo = r.motivo;
    }
    try {
      await api(`/seleccion/postulaciones/${id}/estado`, { method: "POST", body: { estado, motivo } });
      await refrescar();
    } catch (e) {
      setError(e);
    }
  };
  const suprimir = async () => {
    if (!(await confirmar({ titulo: "¿Eliminar los datos del candidato?", mensaje: "Se borran sus datos, hoja de vida y notas en todas sus postulaciones. No se puede deshacer.", accion: "Eliminar datos", peligro: true }))) return;
    await api(`/seleccion/postulaciones/${id}/suprimir`, { method: "POST" });
    await refrescar();
  };
  if (d.isLoading || !d.data) return d.error ? <AlertaError error={d.error} /> : <Cargando />;
  const p = d.data;
  const activa = !["contratada", "descartada", "retirada"].includes(p.estado);
  if (convirtiendo) return <Convertir p={p} v={v} alCerrar={(c) => { setConvirtiendo(false); if (c) { void refrescar(); alCerrar(); } }} />;
  return (
    <div className="space-y-4 text-sm">
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <Dato titulo="Documento">{p.documento}</Dato>
        <Dato titulo="Celular">{p.celular && <a className="text-marca-700 hover:underline" href={`tel:${p.celular}`}>{p.celular}</a>}</Dato>
        <div className="col-span-2 break-words sm:col-span-1"><Dato titulo="Correo">{p.email && <a className="text-marca-700 hover:underline" href={`mailto:${p.email}`}>{p.email}</a>}</Dato></div>
        <Dato titulo="Ciudad">{p.ciudad}</Dato>
        <Dato titulo="Se postuló">{fecha(p.fecha)}{p.otras_postulaciones > 0 && ` · ${contar(p.otras_postulaciones, "postulación", "postulaciones")} más`}</Dato>
        <Dato titulo="En esta etapa desde">{fecha(p.estado_desde)}</Dato>
      </dl>
      {p.presentacion && <p className="rounded-md bg-slate-50 p-3 italic text-slate-700">«{p.presentacion}»</p>}
      {p.motivo_descarte && <Aviso>Descartado: {p.motivo_descarte}</Aviso>}
      {p.tiene_hoja_vida && <div><Boton variante="secundario" tamano="sm" onClick={() => void abrirArchivo(`/seleccion/postulaciones/${id}/hoja-vida`)}><DocumentRegular className="size-4" /> Ver hoja de vida</Boton></div>}

      <div>
        <h3 className="mb-2 font-semibold">Notas y entrevistas</h3>
        {p.notas.length === 0 ? <p className="mb-2 text-slate-500">Sin notas.</p> : (
          <ul className="mb-3 space-y-2">
            {p.notas.map((n) => (
              <li key={n.id} className="rounded-md border border-slate-200 p-2">
                <p className="text-xs text-slate-500">{n.autor_nombre} · {n.tipo === "entrevista" ? "Entrevista" : "Nota"} · {fechaHora(n.created_at)} <Estrellas valor={n.calificacion} /></p>
                <p className="whitespace-pre-line">{n.texto}</p>
              </li>
            ))}
          </ul>
        )}
        {activa && (
          <form className="grid gap-2" onSubmit={(e) => { e.preventDefault(); nota.mutate(undefined, { onSuccess: () => { setTexto(""); setCalificacion(""); void refrescar(); } }); }}>
            <AreaTexto required minLength={3} rows={2} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Nota interna" aria-label="Nota" />
            <div className="flex flex-wrap items-center gap-2">
              <Select className="w-32!" value={tipo} onChange={(e) => setTipo(e.target.value as "nota" | "entrevista")} aria-label="Tipo de nota"><option value="entrevista">Entrevista</option><option value="nota">Nota</option></Select>
              <Select className="w-44!" value={calificacion} onChange={(e) => setCalificacion(e.target.value)} aria-label="Calificación"><option value="">Sin calificación</option>{[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} de 5</option>)}</Select>
              <Boton type="submit" tamano="sm" variante="secundario" cargando={nota.isPending}>Guardar nota</Boton>
            </div>
            <AlertaError error={nota.error} />
          </form>
        )}
      </div>

      <AlertaError error={error} />
      {gestiona && activa && (
        <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
          <Select className="w-52!" value="" onChange={(e) => e.target.value && void mover(e.target.value as EstadoPostulacion)} aria-label="Mover a la etapa">
            <option value="">Mover a la etapa…</option>
            {ETAPAS.filter((e) => e.estado !== p.estado && e.estado !== "contratada").map((e) => <option key={e.estado} value={e.estado}>{e.titulo}</option>)}
          </Select>
          <Boton tamano="sm" variante="secundario" onClick={() => void mover("descartada")}>Descartar</Boton>
          <Boton tamano="sm" onClick={() => setConvirtiendo(true)}><PersonAvailableRegular className="size-4" /> Convertir en colaborador</Boton>
        </div>
      )}
      {p.colaborador_id && <Link to={`/colaboradores/${p.colaborador_id}`} className="inline-flex items-center gap-1 font-medium text-marca-700 hover:underline"><PersonAvailableRegular className="size-4" /> Ver ficha</Link>}
      {gestiona && p.estado !== "contratada" && p.documento && <div className="border-t border-slate-100 pt-2"><Boton tamano="sm" variante="fantasma" onClick={() => void suprimir()}>Eliminar datos</Boton></div>}
    </div>
  );
}

export function DetalleVacante() {
  const { id = "" } = useParams();
  const cliente = useQueryClient();
  const { puede } = useSesion();
  const gestiona = puede("seleccion:gestionar", "empresa");
  const v = useQuery({ queryKey: ["vacante", id], queryFn: () => api<Vacante>(`/seleccion/vacantes/${id}`) });
  const lista = useQuery({ queryKey: ["postulaciones", id], queryFn: () => api<PostulacionCandidato[]>(`/seleccion/vacantes/${id}/postulaciones`) });
  const [abierta, setAbierta] = useState<PostulacionCandidato | null>(null);
  const [contratar, setContratar] = useState(false);
  const [arrastrada, setArrastrada] = useState<PostulacionCandidato | null>(null);
  const [sobre, setSobre] = useState<EstadoPostulacion | null>(null);
  const abrir = (p: PostulacionCandidato, conContrato = false) => {
    setContratar(conContrato);
    setAbierta(p);
  };
  /** Arrastrar y la flecha hacen lo mismo que «Mover a la etapa» en la ficha. Contratar pide los datos del contrato. */
  const mover = async (p: PostulacionCandidato, estado: EstadoPostulacion, conFoco = false) => {
    if (p.estado === estado) return;
    if (estado === "contratada") return abrir(p, true);
    setError(null);
    const clave = ["postulaciones", id];
    await cliente.cancelQueries({ queryKey: clave });
    const ubicar = (e: EstadoPostulacion) => cliente.setQueryData<PostulacionCandidato[]>(clave, (l) => l?.map((x) => (x.id === p.id ? { ...x, estado: e } : x)));
    ubicar(estado);
    // La tarjeta cambia de columna: con teclado, el foco sigue en su flecha.
    if (conFoco) setTimeout(() => document.getElementById(`avanzar-${p.id}`)?.focus(), 50);
    try {
      await api(`/seleccion/postulaciones/${p.id}/estado`, { method: "POST", body: { estado, motivo: null } });
      toast.success(`${p.nombre}: ${ETAPAS.find((e) => e.estado === estado)?.titulo}`);
    } catch (e) {
      ubicar(p.estado);
      setError(e);
    }
    await Promise.all([clave, ["postulacion", p.id], ["vacantes"], ["vacante", id], ["pendientes"]].map((queryKey) => cliente.invalidateQueries({ queryKey })));
  };
  const [verDescartados, setVerDescartados] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const accion = async (a: "publicar" | "cerrar") => {
    setError(null);
    try {
      await api(`/seleccion/vacantes/${id}/${a}`, { method: "POST" });
      await Promise.all([cliente.invalidateQueries({ queryKey: ["vacante", id] }), cliente.invalidateQueries({ queryKey: ["vacantes"] })]);
    } catch (e) {
      setError(e);
    }
  };
  if (v.isLoading || !v.data) return v.error ? <AlertaError error={v.error} /> : <Cargando />;
  const vac = v.data;
  const descartados = (lista.data ?? []).filter((p) => p.estado === "descartada" || p.estado === "retirada");
  return (
    <>
      <Link to="/seleccion" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeftRegular className="size-4" /> Selección</Link>
      <EncabezadoPagina
        titulo={vac.titulo}
        descripcion={`${vac.cargo} · ${TIPOS[vac.tipo_contrato as keyof typeof TIPOS] ?? vac.tipo_contrato} · ${MODALIDADES[vac.modalidad as keyof typeof MODALIDADES] ?? vac.modalidad}${vac.salario_min ? ` · desde ${cop(vac.salario_min)}` : ""} · ${vac.embudo.contratada ?? 0} de ${contar(vac.cupos, "cupo")} ${vac.cupos === 1 ? "cubierto" : "cubiertos"}`}
        acciones={
          <div className="flex flex-wrap items-center gap-2">
            <Insignia tono={ESTADO_VACANTE[vac.estado].tono}>{ESTADO_VACANTE[vac.estado].texto}</Insignia>
            {vac.estado === "publicada" && (
              <Boton tamano="sm" variante="secundario" onClick={() => void navigator.clipboard.writeText(enlacePublico(vac.codigo)).then(() => toast.success("Enlace copiado"))}><CopyRegular className="size-4" /> Copiar enlace</Boton>
            )}
            {gestiona && vac.estado !== "publicada" && vac.estado !== "cubierta" && <Boton tamano="sm" onClick={() => void accion("publicar")}>Publicar</Boton>}
            {gestiona && vac.estado === "publicada" && <Boton tamano="sm" variante="secundario" onClick={() => void confirmar({ titulo: "¿Cerrar la vacante?", mensaje: "Los candidatos actuales siguen en proceso.", accion: "Cerrar" }).then((ok) => { if (ok) void accion("cerrar"); })}>Cerrar</Boton>}
          </div>
        }
      />
      <AlertaError error={error} />
      {vac.estado === "cubierta" && (lista.data ?? []).some((p) => !["contratada", "descartada", "retirada"].includes(p.estado)) && (
        <div className="mb-3"><Aviso>Vacante cubierta. Descarte a los candidatos que siguen en proceso.</Aviso></div>
      )}
      {lista.isLoading ? <Cargando /> : (
        <div className="flex flex-col gap-2 pb-2 lg:flex-row lg:overflow-x-auto">
          {ETAPAS.map((etapa, i) => {
            const siguiente = ETAPAS[i + 1];
            const tarjetas = (lista.data ?? []).filter((p) => p.estado === etapa.estado);
            return (
              <section
                key={etapa.estado}
                aria-label={etapa.titulo}
                className={cn("min-w-0 rounded-xl p-2 transition-colors lg:min-h-72 lg:min-w-37 lg:flex-1", sobre === etapa.estado && arrastrada?.estado !== etapa.estado ? "bg-marca-100 ring-2 ring-marca-400 ring-inset" : "bg-slate-100")}
                onDragOver={(e) => {
                  if (!arrastrada) return;
                  e.preventDefault();
                  e.dataTransfer.dropEffect = "move";
                  setSobre(etapa.estado);
                }}
                onDragLeave={(e) => !e.currentTarget.contains(e.relatedTarget as Node | null) && setSobre(null)}
                onDrop={(e) => {
                  e.preventDefault();
                  if (arrastrada) void mover(arrastrada, etapa.estado);
                  setArrastrada(null);
                  setSobre(null);
                }}
              >
                <h2 className="flex justify-between px-1 py-1 text-sm font-semibold text-slate-700">{etapa.titulo}<span className="tabular-nums text-slate-500">{tarjetas.length}</span></h2>
                {tarjetas.length > 0 && <ul className="mt-1 space-y-2">
                  {tarjetas.map((p) => (
                    <li
                      key={p.id}
                      draggable={gestiona && !!siguiente}
                      onDragStart={(e) => {
                        e.dataTransfer.effectAllowed = "move";
                        e.dataTransfer.setData("text/plain", p.nombre);
                        setArrastrada(p);
                      }}
                      onDragEnd={() => {
                        setArrastrada(null);
                        setSobre(null);
                      }}
                      className={cn("relative rounded-lg border border-slate-200 bg-white hover:border-marca-400", gestiona && siguiente && "lg:cursor-grab lg:active:cursor-grabbing", arrastrada?.id === p.id && "opacity-50")}
                    >
                      <button type="button" onClick={() => abrir(p)} className="w-full cursor-[inherit] rounded-lg p-2.5 text-left">
                        <span className="flex items-center gap-2"><Iniciales nombre={p.nombre} tamano={28} /><span className="min-w-0 text-sm font-medium break-words">{p.nombre}</span></span>
                        <span className={cn("mt-1.5 block text-xs text-slate-500", gestiona && siguiente && "pr-7")}>{p.ciudad && <span className="block">{p.ciudad}</span>}<span className="flex flex-wrap items-center gap-x-2">{fecha(p.fecha)}<Estrellas valor={p.puntaje} /></span></span>
                      </button>
                      {gestiona && siguiente && (
                        <button id={`avanzar-${p.id}`} type="button" onClick={() => void mover(p, siguiente.estado, true)} aria-label={`Pasar a ${siguiente.titulo}: ${p.nombre}`} title={`Pasar a ${siguiente.titulo}`} className="absolute right-1 bottom-1 grid size-8 place-items-center rounded-md text-marca-700 hover:bg-marca-50">
                          <ArrowRightRegular className="size-4 max-lg:rotate-90" />
                        </button>
                      )}
                    </li>
                  ))}
                </ul>}
              </section>
            );
          })}
        </div>
      )}
      {descartados.length > 0 && (
        <div className="mt-3">
          <Boton tamano="sm" variante="fantasma" onClick={() => setVerDescartados(!verDescartados)} aria-expanded={verDescartados}>{verDescartados ? "Ocultar" : "Ver"} descartados y retirados ({descartados.length})</Boton>
          {verDescartados && (
            <ul className="mt-2 divide-y divide-slate-100 rounded-md border border-slate-200 bg-white">
              {descartados.map((p) => (
                <li key={p.id}><button onClick={() => abrir(p)} className="flex min-h-11 w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-slate-50"><span>{p.nombre}</span><span className="text-xs text-slate-500">{p.estado === "retirada" ? "Retirado" : p.motivo_descarte}</span></button></li>
              ))}
            </ul>
          )}
        </div>
      )}
      <Dialogo abierto={!!abierta} alCambiar={(a) => !a && setAbierta(null)} titulo={abierta?.nombre ?? ""} descripcion={abierta ? `Postulación a «${vac.titulo}»` : undefined} ancho="2xl">
        {abierta && <DetalleCandidato id={abierta.id} v={vac} contratar={contratar} alCerrar={() => setAbierta(null)} />}
      </Dialogo>
    </>
  );
}
