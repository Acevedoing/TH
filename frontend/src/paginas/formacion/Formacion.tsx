import { useQuery } from "@tanstack/react-query";
import { AddRegular, DeleteRegular, EditRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { SelectorColaborador } from "@/components/SelectorColaborador";
import { AlertaError, AreaTexto, Boton, Campo, Dialogo, EncabezadoPagina, Entrada, Insignia, PieFormulario, Pestanas, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { cn, etiqueta, fecha, numero } from "@/lib/formato";
import type { CategoriaCurso, CumplimientoItem, Curso, Pregunta, Requisito, SesionFormacion } from "@/lib/tipos";
import { aIsoBogota, CATEGORIAS, horaBogota, Semaforo } from "./comun";

// ---------- cursos ----------

interface FormCurso {
  codigo: string;
  nombre: string;
  categoria: CategoriaCurso;
  modalidad: string;
  horas: string;
  vigencia_meses: string;
  puntaje_minimo: string;
  descripcion: string;
  evaluacion: Pregunta[];
}

function EditorCurso({ curso, alCerrar }: { curso: Curso | null; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const [f, setF] = useState<FormCurso>({
    codigo: curso?.codigo ?? "",
    nombre: curso?.nombre ?? "",
    categoria: curso?.categoria ?? "tecnica",
    modalidad: curso?.modalidad ?? "presencial",
    horas: curso?.horas ?? "",
    vigencia_meses: curso?.vigencia_meses ? String(curso.vigencia_meses) : "",
    puntaje_minimo: String(curso?.puntaje_minimo ?? 70),
    descripcion: curso?.descripcion ?? "",
    evaluacion: curso?.evaluacion ?? [],
  });
  const campo = (c: keyof FormCurso) => (e: { target: { value: string } }) => setF({ ...f, [c]: e.target.value });
  const pregunta = (i: number, cambios: Partial<Pregunta>) => setF({ ...f, evaluacion: f.evaluacion.map((p, j) => (j === i ? { ...p, ...cambios } : p)) });

  const guardar = useAccion(
    () => {
      const cuerpo = { ...f, vigencia_meses: f.vigencia_meses ? Number(f.vigencia_meses) : null, puntaje_minimo: Number(f.puntaje_minimo), descripcion: f.descripcion || null };
      return curso
        ? api(`/formacion/cursos/${curso.id}`, { method: "PATCH", body: { ...cuerpo, codigo: undefined } })
        : api("/formacion/cursos", { method: "POST", body: { ...cuerpo, empresa_id: empresa?.id } });
    },
    { exito: "Curso guardado", invalidar: [["cursos"]] },
  );

  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-[8rem_1fr]">
        <Campo etiqueta="Código"><Entrada required disabled={!!curso} value={f.codigo} onChange={campo("codigo")} /></Campo>
        <Campo etiqueta="Nombre"><Entrada required value={f.nombre} onChange={campo("nombre")} /></Campo>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Campo etiqueta="Categoría">
          <Seleccion value={f.categoria} onChange={campo("categoria")}>{Object.entries(CATEGORIAS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</Seleccion>
        </Campo>
        <Campo etiqueta="Modalidad">
          <Seleccion value={f.modalidad} onChange={campo("modalidad")}><option value="presencial">Presencial</option><option value="virtual">Virtual</option><option value="mixta">Mixta</option></Seleccion>
        </Campo>
        <Campo etiqueta="Horas"><Entrada required inputMode="decimal" value={f.horas} onChange={campo("horas")} /></Campo>
        <Campo etiqueta="Vigencia (meses)" ayuda="Vacío: no vence."><Entrada type="number" min={1} value={f.vigencia_meses} onChange={campo("vigencia_meses")} /></Campo>
        <Campo etiqueta="Puntaje mínimo"><Entrada type="number" min={0} max={100} value={f.puntaje_minimo} onChange={campo("puntaje_minimo")} /></Campo>
      </div>
      <Campo etiqueta="Descripción"><AreaTexto value={f.descripcion} onChange={campo("descripcion")} /></Campo>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <p className="text-sm font-medium text-slate-700">Evaluación ({f.evaluacion.length} preguntas)</p>
          <Boton tamano="sm" variante="secundario" onClick={() => setF({ ...f, evaluacion: [...f.evaluacion, { texto: "", opciones: ["", ""], correcta: 0 }] })}><AddRegular /> Pregunta</Boton>
        </div>
        <p className="mb-2 text-xs text-slate-500">Se usa como pre-test y post-test para medir la eficacia. Sin preguntas, el certificado se emite solo con la asistencia.</p>
        <div className="space-y-3">
          {f.evaluacion.map((p, i) => (
            <div key={i} className="rounded-md border border-slate-200 p-3">
              <div className="flex gap-2">
                <Entrada placeholder={`Pregunta ${i + 1}`} value={p.texto} onChange={(e) => pregunta(i, { texto: e.target.value })} />
                <Boton tamano="icono" variante="fantasma" aria-label="Quitar pregunta" onClick={() => setF({ ...f, evaluacion: f.evaluacion.filter((_, j) => j !== i) })}><DeleteRegular /></Boton>
              </div>
              <div className="mt-2 space-y-1">
                {p.opciones.map((o, j) => (
                  <div key={j} className="flex items-center gap-2">
                    <input type="radio" name={`correcta-${i}`} className="accent-marca-700" checked={p.correcta === j} onChange={() => pregunta(i, { correcta: j })} aria-label="Respuesta correcta" />
                    <Entrada className="h-8!" placeholder={`Opción ${j + 1}`} value={o} onChange={(e) => pregunta(i, { opciones: p.opciones.map((x, k) => (k === j ? e.target.value : x)) })} />
                  </div>
                ))}
                {p.opciones.length < 6 && <Boton tamano="sm" variante="fantasma" onClick={() => pregunta(i, { opciones: [...p.opciones, ""] })}>+ opción</Boton>}
              </div>
            </div>
          ))}
        </div>
      </div>
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton cargando={guardar.isPending} disabled={!f.nombre || !f.horas || !f.codigo} onClick={() => guardar.mutate(undefined, { onSuccess: alCerrar })}>Guardar</Boton>
      </PieFormulario>
    </div>
  );
}

function Cursos({ cursos }: { cursos: Curso[] | undefined }) {
  const [editando, setEditando] = useState<Curso | null | "nuevo">(null);
  return (
    <Tarjeta>
      <div className="flex justify-end border-b border-slate-100 p-3"><Boton tamano="sm" onClick={() => setEditando("nuevo")}><AddRegular /> Nuevo curso</Boton></div>
      <Tabla
        filas={cursos}
        clave={(c) => c.id}
        vacio="Sin cursos."
        columnas={[
          { titulo: "Curso", celda: (c) => (<><p className="font-medium">{c.nombre}</p><p className="font-mono text-xs text-slate-500">{c.codigo}</p></>) },
          { titulo: "Categoría", celda: (c) => <Insignia tono={c.categoria === "certificacion_critica" ? "aviso" : "neutro"}>{CATEGORIAS[c.categoria]}</Insignia> },
          { titulo: "Horas", celda: (c) => numero(c.horas) },
          { titulo: "Vigencia", celda: (c) => (c.vigencia_meses ? `${c.vigencia_meses} meses` : "No vence") },
          { titulo: "Evaluación", celda: (c) => (c.evaluacion.length ? `${c.evaluacion.length} preguntas · mín. ${c.puntaje_minimo}` : "Sin evaluación") },
          { titulo: "", className: "text-right", celda: (c) => <Boton tamano="icono" variante="fantasma" aria-label={`Editar ${c.nombre}`} onClick={() => setEditando(c)}><EditRegular /></Boton> },
        ]}
      />
      <Dialogo abierto={editando !== null} alCambiar={() => setEditando(null)} titulo={editando === "nuevo" ? "Nuevo curso" : "Editar curso"} ancho="2xl">
        {editando !== null && <EditorCurso curso={editando === "nuevo" ? null : editando} alCerrar={() => setEditando(null)} />}
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- matriz ----------

function Matriz({ cursos }: { cursos: Curso[] | undefined }) {
  const { empresa } = useEmpresa();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const [nuevo, setNuevo] = useState({ curso_id: "", cargo_id: "", plazo_dias_ingreso: "30" });
  const requisitos = useQuery({ queryKey: ["requisitos", empresa?.id], queryFn: () => api<Requisito[]>("/formacion/requisitos", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const crear = useAccion(() => api("/formacion/requisitos", { method: "POST", body: { ...nuevo, plazo_dias_ingreso: Number(nuevo.plazo_dias_ingreso) } }), { exito: "Requisito agregado", invalidar: [["requisitos"], ["cumplimiento"]] });
  const eliminar = useAccion((r: Requisito) => api(`/formacion/requisitos/${r.id}`, { method: "DELETE" }), { exito: "Requisito eliminado", invalidar: [["requisitos"], ["cumplimiento"]] });

  return (
    <Tarjeta>
      <div className="grid gap-3 border-b border-slate-100 p-3 sm:grid-cols-[1fr_1fr_8rem_auto] sm:items-end">
        <Campo etiqueta="Cargo"><Seleccion value={nuevo.cargo_id} onChange={(e) => setNuevo({ ...nuevo, cargo_id: e.target.value })}><option value="">Seleccione…</option>{cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Curso obligatorio"><Seleccion value={nuevo.curso_id} onChange={(e) => setNuevo({ ...nuevo, curso_id: e.target.value })}><option value="">Seleccione…</option>{cursos?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion></Campo>
        <Campo etiqueta="Plazo (días)"><Entrada type="number" min={0} value={nuevo.plazo_dias_ingreso} onChange={(e) => setNuevo({ ...nuevo, plazo_dias_ingreso: e.target.value })} /></Campo>
        <Boton disabled={!nuevo.cargo_id || !nuevo.curso_id} cargando={crear.isPending} onClick={() => crear.mutate(undefined)}><AddRegular /> Agregar</Boton>
      </div>
      <AlertaError error={crear.error ?? eliminar.error} />
      <Tabla
        filas={requisitos.data?.slice().sort((a, b) => nombrePor(cargos, a.cargo_id, "nombre").localeCompare(nombrePor(cargos, b.cargo_id, "nombre")))}
        cargando={requisitos.isLoading}
        clave={(r) => r.id}
        vacio="La matriz está vacía: agregue los cursos que exige cada cargo."
        columnas={[
          { titulo: "Cargo", celda: (r) => <span className="font-medium">{nombrePor(cargos, r.cargo_id, "nombre")}</span> },
          { titulo: "Curso", celda: (r) => r.curso_nombre },
          { titulo: "Plazo desde el ingreso", celda: (r) => `${r.plazo_dias_ingreso} días` },
          { titulo: "", className: "text-right", celda: (r) => <Boton tamano="icono" variante="fantasma" aria-label={`Quitar ${r.curso_nombre}`} onClick={() => eliminar.mutate(r)}><DeleteRegular /></Boton> },
        ]}
      />
    </Tarjeta>
  );
}

// ---------- sesiones ----------

function NuevaSesion({ cursos, alCerrar }: { cursos: Curso[]; alCerrar: () => void }) {
  const navegar = useNavigate();
  const [f, setF] = useState({ curso_id: "", inicio: "", fin: "", lugar: "", facilitador: "", cupo: "" });
  const crear = useAccion(
    () => api<SesionFormacion>("/formacion/sesiones", { method: "POST", body: { ...f, inicio: aIsoBogota(f.inicio), fin: aIsoBogota(f.fin), cupo: f.cupo ? Number(f.cupo) : null } }),
    { exito: "Sesión programada", invalidar: [["sesiones"]] },
  );
  const c = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="space-y-3">
      <Campo etiqueta="Curso"><Seleccion value={f.curso_id} onChange={c("curso_id")}><option value="">Seleccione…</option>{cursos.map((x) => <option key={x.id} value={x.id}>{x.nombre}</option>)}</Seleccion></Campo>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Inicio (hora de Colombia)"><Entrada type="datetime-local" value={f.inicio} onChange={c("inicio")} /></Campo>
        <Campo etiqueta="Fin"><Entrada type="datetime-local" value={f.fin} onChange={c("fin")} /></Campo>
        <Campo etiqueta="Lugar o enlace"><Entrada value={f.lugar} onChange={c("lugar")} /></Campo>
        <Campo etiqueta="Facilitador"><Entrada value={f.facilitador} onChange={c("facilitador")} /></Campo>
        <Campo etiqueta="Cupo (opcional)"><Entrada type="number" min={1} value={f.cupo} onChange={c("cupo")} /></Campo>
      </div>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={!f.curso_id || !f.inicio || !f.fin || !f.lugar || !f.facilitador} cargando={crear.isPending} onClick={() => crear.mutate(undefined, { onSuccess: (s) => { alCerrar(); navegar(`/formacion/sesiones/${s.id}`); } })}>Programar</Boton>
      </PieFormulario>
    </div>
  );
}

function Sesiones({ cursos }: { cursos: Curso[] | undefined }) {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const [nueva, setNueva] = useState(false);
  const sesiones = useQuery({ queryKey: ["sesiones", empresa?.id], queryFn: () => api<SesionFormacion[]>("/formacion/sesiones", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  return (
    <Tarjeta>
      <div className="flex justify-end border-b border-slate-100 p-3"><Boton tamano="sm" disabled={!cursos?.length} onClick={() => setNueva(true)}><AddRegular /> Programar sesión</Boton></div>
      <Tabla
        filas={sesiones.data}
        cargando={sesiones.isLoading}
        clave={(s) => s.id}
        alSeleccionar={(s) => navegar(`/formacion/sesiones/${s.id}`)}
        vacio="Sin sesiones programadas."
        columnas={[
          { titulo: "Curso", celda: (s) => <span className="font-medium">{s.curso_nombre}</span> },
          { titulo: "Inicio", celda: (s) => horaBogota(s.inicio) },
          { titulo: "Lugar", celda: (s) => s.lugar },
          { titulo: "Asistencia", celda: (s) => `${s.asistentes} / ${s.convocados}` },
          { titulo: "Estado", celda: (s) => <Insignia tono={s.estado === "realizada" ? "exito" : s.estado === "cancelada" ? "neutro" : "info"}>{etiqueta(s.estado)}</Insignia> },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Programar sesión">
        {cursos && <NuevaSesion cursos={cursos} alCerrar={() => setNueva(false)} />}
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- cumplimiento ----------

function Cumplimiento({ cursos }: { cursos: Curso[] | undefined }) {
  const { empresa } = useEmpresa();
  const [estado, setEstado] = useState("");
  const [externo, setExterno] = useState(false);
  const [f, setF] = useState({ colaborador_id: "", curso_id: "", emitido_el: "", vence_el: "", emisor_externo: "" });
  const datos = useQuery({ queryKey: ["cumplimiento", empresa?.id], queryFn: () => api<CumplimientoItem[]>("/formacion/cumplimiento", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  const registrar = useAccion(() => api("/formacion/certificados/externos", { method: "POST", body: { ...f, vence_el: f.vence_el || null } }), {
    exito: "Certificado externo registrado",
    invalidar: [["cumplimiento"]],
  });
  const filas = datos.data?.filter((d) => !estado || d.estado === estado);
  const conteo = (e: string) => datos.data?.filter((d) => d.estado === e).length ?? 0;

  return (
    <Tarjeta>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-3">
        {(["vencido", "atrasado", "por_vencer", "pendiente", "vigente"] as const).map((e) => (
          <button key={e} type="button" aria-pressed={estado === e} title="Filtrar por este estado" onClick={() => setEstado(estado === e ? "" : e)} className={cn("rounded-full py-1 pl-1 pr-2 hover:bg-slate-50", estado === e && "bg-marca-50 ring-2 ring-marca-600")}>
            <Semaforo estado={e} /> <span className="text-xs tabular-nums text-slate-600">{conteo(e)}</span>
          </button>
        ))}
        <Boton tamano="sm" variante="secundario" className="ml-auto!" onClick={() => setExterno(true)}><AddRegular /> Certificado externo</Boton>
      </div>
      <Tabla
        filas={filas}
        cargando={datos.isLoading}
        clave={(d) => `${d.colaborador_id}-${d.curso_id}`}
        vacio={estado ? "Nadie está en este estado." : "Sin requisitos para los colaboradores activos."}
        columnas={[
          { titulo: "Colaborador", celda: (d) => (<><p className="font-medium">{d.colaborador_nombre}</p><p className="text-xs text-slate-500">{d.cargo}</p></>) },
          { titulo: "Curso", celda: (d) => (<><p>{d.curso_nombre}</p>{d.categoria === "certificacion_critica" && <Insignia tono="aviso">Crítica</Insignia>}</>) },
          { titulo: "Estado", celda: (d) => <Semaforo estado={d.estado} /> },
          { titulo: "Vence / límite", celda: (d) => fecha(d.vence_el ?? d.fecha_limite) },
        ]}
      />
      <Dialogo abierto={externo} alCambiar={setExterno} titulo="Registrar certificado externo" descripcion="Por ejemplo, trabajo seguro en alturas emitido por un centro de entrenamiento autorizado. Cargue el soporte en Documentos del expediente.">
        <div className="space-y-3">
          <Campo etiqueta="Colaborador"><SelectorColaborador value={f.colaborador_id} onChange={(e) => setF({ ...f, colaborador_id: e.target.value })} /></Campo>
          <Campo etiqueta="Curso equivalente"><Seleccion value={f.curso_id} onChange={(e) => setF({ ...f, curso_id: e.target.value })}><option value="">Seleccione…</option>{cursos?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}</Seleccion></Campo>
          <div className="grid gap-3 sm:grid-cols-2">
            <Campo etiqueta="Expedido el"><Entrada type="date" value={f.emitido_el} onChange={(e) => setF({ ...f, emitido_el: e.target.value })} /></Campo>
            <Campo etiqueta="Vence el" ayuda="Vacío: según la vigencia del curso."><Entrada type="date" value={f.vence_el} onChange={(e) => setF({ ...f, vence_el: e.target.value })} /></Campo>
          </div>
          <Campo etiqueta="Entidad que lo expide"><Entrada value={f.emisor_externo} onChange={(e) => setF({ ...f, emisor_externo: e.target.value })} /></Campo>
          <AlertaError error={registrar.error} />
          <PieFormulario>
            <Boton variante="secundario" onClick={() => setExterno(false)}>Cancelar</Boton>
            <Boton disabled={!f.colaborador_id || !f.curso_id || !f.emitido_el || !f.emisor_externo} cargando={registrar.isPending} onClick={() => registrar.mutate(undefined, { onSuccess: () => setExterno(false) })}>Registrar</Boton>
          </PieFormulario>
        </div>
      </Dialogo>
    </Tarjeta>
  );
}

export function Formacion() {
  const { empresa } = useEmpresa();
  const cursos = useQuery({ queryKey: ["cursos", empresa?.id], queryFn: () => api<Curso[]>("/formacion/cursos", { query: { empresa_id: empresa!.id } }), enabled: !!empresa });
  return (
    <>
      <EncabezadoPagina titulo="Formación y capacitación" descripcion="Matriz por cargo, sesiones con asistencia por QR, evaluación de eficacia y certificados verificables." />
      <Pestanas
        parametro="ver"
        pestanas={[
          { id: "cumplimiento", titulo: "Cumplimiento", contenido: <Cumplimiento cursos={cursos.data} /> },
          { id: "sesiones", titulo: "Sesiones", contenido: <Sesiones cursos={cursos.data} /> },
          { id: "matriz", titulo: "Matriz por cargo", contenido: <Matriz cursos={cursos.data} /> },
          { id: "cursos", titulo: "Cursos", contenido: <Cursos cursos={cursos.data} /> },
        ]}
      />
    </>
  );
}
