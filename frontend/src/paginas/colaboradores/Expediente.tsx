import { useQuery } from "@tanstack/react-query";
import { AddRegular, DeleteRegular, EditRegular, StarFilled, WarningRegular } from "@fluentui/react-icons";
import { useState, type ReactNode } from "react";
import { AlertaError, AreaTexto, Ayuda, Boton, Campo, Casilla, Dialogo, Entrada, type Ilustracion, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Archivo, Colaborador } from "@/lib/tipos";
import { confirmar } from "@/components/Dialogos";

type Registro = { id: string } & Record<string, unknown>;

interface CampoDef {
  nombre: string;
  etiqueta: string;
  tipo?: "texto" | "fecha" | "seleccion" | "casilla" | "area" | "soporte";
  opciones?: Record<string, string>;
  requerido?: boolean;
  ayuda?: string;
}

const PARENTESCOS: Record<string, string> = {
  conyuge: "Cónyuge",
  companero_permanente: "Compañero(a) permanente",
  hijo: "Hijo(a)",
  hijastro: "Hijastro(a)",
  padre: "Padre",
  madre: "Madre",
  hermano: "Hermano(a)",
  otro: "Otro",
};

const NIVELES: Record<string, string> = {
  bachiller: "Bachiller",
  tecnico: "Técnico",
  tecnologo: "Tecnólogo",
  profesional: "Profesional",
  especializacion: "Especialización",
  maestria: "Maestría",
  doctorado: "Doctorado",
  curso: "Curso o diplomado",
};

const TIPOS_ANTECEDENTE: Record<string, string> = {
  procuraduria: "Procuraduría",
  contraloria: "Contraloría",
  policia: "Policía (antecedentes judiciales)",
  rnmc: "Registro Nacional de Medidas Correctivas",
  referencia_laboral: "Referencia laboral",
  referencia_personal: "Referencia personal",
};

const RESULTADOS: Record<string, string> = {
  sin_anotaciones: "Sin anotaciones",
  con_anotaciones: "Con anotaciones",
  favorable: "Favorable",
  desfavorable: "Desfavorable",
};

function Formulario({ campos, inicial, colaboradorId, alGuardar, alCerrar, guardando, error }: {
  campos: CampoDef[];
  inicial: Record<string, unknown>;
  colaboradorId: string;
  alGuardar: (datos: Record<string, unknown>) => void;
  alCerrar: () => void;
  guardando: boolean;
  error: unknown;
}) {
  const [f, setF] = useState<Record<string, unknown>>(inicial);
  const soportes = useQuery({
    queryKey: ["documentos", "colaborador", colaboradorId],
    queryFn: () => api<Archivo[]>("/documentos", { query: { colaborador_id: colaboradorId } }),
    enabled: campos.some((c) => c.tipo === "soporte"),
  });
  const faltan = campos.some((c) => c.requerido && !f[c.nombre]);
  const valor = (n: string) => (f[n] as string | undefined) ?? "";
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {campos.map((c) => {
        const ancho = c.tipo === "area" ? "sm:col-span-2" : undefined;
        if (c.tipo === "casilla") return <div key={c.nombre} className="flex items-end"><Casilla etiqueta={c.etiqueta} checked={!!f[c.nombre]} onChange={(e) => setF({ ...f, [c.nombre]: e.target.checked })} /></div>;
        return (
          <Campo key={c.nombre} etiqueta={c.etiqueta + (c.requerido ? " *" : "")} ayuda={c.ayuda} className={ancho}>
            {c.tipo === "seleccion" ? (
              <Seleccion value={valor(c.nombre)} onChange={(e) => setF({ ...f, [c.nombre]: e.target.value })}>
                <option value="">Seleccione…</option>
                {Object.entries(c.opciones ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Seleccion>
            ) : c.tipo === "soporte" ? (
              <Seleccion value={valor(c.nombre)} onChange={(e) => setF({ ...f, [c.nombre]: e.target.value })}>
                <option value="">Sin soporte</option>
                {soportes.data?.map((a) => <option key={a.id} value={a.id}>{a.tipo?.nombre ?? "Documento"} · {a.nombre_original}</option>)}
              </Seleccion>
            ) : c.tipo === "area" ? (
              <AreaTexto value={valor(c.nombre)} onChange={(e) => setF({ ...f, [c.nombre]: e.target.value })} />
            ) : (
              <Entrada type={c.tipo === "fecha" ? "date" : "text"} value={valor(c.nombre)} onChange={(e) => setF({ ...f, [c.nombre]: e.target.value })} />
            )}
          </Campo>
        );
      })}
      <div className="sm:col-span-2"><AlertaError error={error} /></div>
      <div className="sm:col-span-2">
        <PieFormulario>
          <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
          <Boton disabled={faltan} cargando={guardando} onClick={() => alGuardar(Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v === "" ? null : v])))}>Guardar</Boton>
        </PieFormulario>
      </div>
    </div>
  );
}

function Seccion({ titulo, ayuda, c, ruta, campos, columnas, editable, vacio, ilustracion }: {
  titulo: string;
  ayuda?: string;
  c: Colaborador;
  ruta: string;
  campos: CampoDef[];
  columnas: { titulo: string; celda: (r: Registro) => ReactNode }[];
  editable: boolean;
  vacio: string;
  ilustracion: Ilustracion;
}) {
  const [editando, setEditando] = useState<Registro | "nuevo" | null>(null);
  const clave = ["expediente", c.id, ruta];
  const lista = useQuery({ queryKey: clave, queryFn: () => api<Registro[]>(`/colaboradores/${c.id}/${ruta}`) });
  const guardar = useAccion(
    (datos: Record<string, unknown>) =>
      editando && editando !== "nuevo"
        ? api(`/colaboradores/${c.id}/${ruta}/${editando.id}`, { method: "PUT", body: datos })
        : api(`/colaboradores/${c.id}/${ruta}`, { method: "POST", body: datos }),
    { exito: "Guardado", invalidar: [clave, ["resumen", c.id]] },
  );
  const retirar = useAccion((id: string) => api(`/colaboradores/${c.id}/${ruta}/${id}`, { method: "DELETE" }), { invalidar: [clave, ["resumen", c.id]] });
  const inicial = editando && editando !== "nuevo" ? Object.fromEntries(campos.map((x) => [x.nombre, editando[x.nombre] ?? ""])) : Object.fromEntries(campos.map((x) => [x.nombre, x.tipo === "casilla" ? false : ""]));
  return (
    <Tarjeta>
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div className="flex items-center gap-1">
          <h2 className="text-sm font-semibold">{titulo}</h2>
          {ayuda && <Ayuda>{ayuda}</Ayuda>}
        </div>
        {editable && <Boton tamano="sm" variante="secundario" onClick={() => setEditando("nuevo")}><AddRegular className="size-4" /> Agregar</Boton>}
      </div>
      <AlertaError error={lista.error ?? retirar.error} />
      <Tabla
        filas={lista.data}
        cargando={lista.isLoading}
        clave={(r) => r.id}
        vacio={vacio}
        ilustracion={ilustracion}
        accion={editable && <Boton tamano="sm" variante="secundario" onClick={() => setEditando("nuevo")}>Crear registro</Boton>}
        compacto
        columnas={[
          ...columnas,
          {
            titulo: "",
            celda: (r) => editable && (
              <div className="flex gap-1">
                <Boton type="button" tamano="icono" variante="fantasma" onClick={() => setEditando(r)} aria-label="Editar"><EditRegular /></Boton>
                <Boton type="button" tamano="icono" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Retirar el registro?", mensaje: "Queda en auditoría.", peligro: true, accion: "Retirar" }).then((ok) => ok && retirar.mutate(r.id))} aria-label="Retirar"><DeleteRegular /></Boton>
              </div>
            ),
          },
        ]}
      />
      <Dialogo abierto={!!editando} alCambiar={() => setEditando(null)} titulo={`${editando === "nuevo" ? "Agregar" : "Editar"} — ${titulo}`} ancho="2xl">
        {editando && (
          <Formulario
            key={editando === "nuevo" ? "nuevo" : editando.id}
            campos={campos}
            inicial={inicial}
            colaboradorId={c.id}
            guardando={guardar.isPending}
            error={guardar.error}
            alCerrar={() => setEditando(null)}
            alGuardar={(datos) => guardar.mutate(datos, { onSuccess: () => setEditando(null) })}
          />
        )}
      </Dialogo>
    </Tarjeta>
  );
}

/** Edita la empresa o el propio titular (autoservicio). */
function useEditable(c: Colaborador) {
  const { me, puede } = useSesion();
  return puede("colaboradores:gestionar") || me?.colaborador_id === c.id;
}

export function FamiliaYContactos({ c }: { c: Colaborador }) {
  const editable = useEditable(c);
  return (
    <div className="space-y-4">
      <Seccion
        titulo="Contactos de emergencia"
        c={c}
        ruta="contactos"
        editable={editable}
        vacio="Sin contactos" ilustracion="mensaje"
        campos={[
          { nombre: "nombre", etiqueta: "Nombre", requerido: true },
          { nombre: "parentesco", etiqueta: "Parentesco", tipo: "seleccion", opciones: PARENTESCOS, requerido: true },
          { nombre: "telefono", etiqueta: "Teléfono", requerido: true },
          { nombre: "principal", etiqueta: "Contacto principal", tipo: "casilla" },
        ]}
        columnas={[
          { titulo: "Nombre", celda: (r) => <span className="inline-flex items-center gap-1">{r.principal ? <StarFilled className="size-3.5 text-amber-500" aria-label="Principal" /> : null}{String(r.nombre)}</span> },
          { titulo: "Parentesco", celda: (r) => PARENTESCOS[String(r.parentesco)] },
          { titulo: "Teléfono", celda: (r) => <span className="tabular-nums">{String(r.telefono)}</span> },
        ]}
      />
      <Seccion
        titulo="Núcleo familiar"
        ayuda="Las advertencias señalan casos que la EPS o la caja suelen no aceptar; decide la entidad."
        c={c}
        ruta="familiares"
        editable={editable}
        vacio="Sin familiares" ilustracion="personas"
        campos={[
          { nombre: "nombres", etiqueta: "Nombres y apellidos", requerido: true },
          { nombre: "parentesco", etiqueta: "Parentesco", tipo: "seleccion", opciones: PARENTESCOS, requerido: true },
          { nombre: "fecha_nacimiento", etiqueta: "Fecha de nacimiento", tipo: "fecha" },
          { nombre: "tipo_documento", etiqueta: "Tipo de documento", tipo: "seleccion", opciones: { CC: "CC", TI: "TI", RC: "Registro civil", CE: "CE", PA: "Pasaporte" } },
          { nombre: "numero_documento", etiqueta: "Número de documento" },
          { nombre: "beneficiario_eps", etiqueta: "Beneficiario en salud (EPS)", tipo: "casilla" },
          { nombre: "beneficiario_ccf", etiqueta: "Beneficiario en la caja", tipo: "casilla" },
          { nombre: "discapacidad", etiqueta: "Tiene discapacidad", tipo: "casilla" },
        ]}
        columnas={[
          { titulo: "Familiar", celda: (r) => <><p>{String(r.nombres)}</p><p className="text-xs text-slate-500">{PARENTESCOS[String(r.parentesco)]}{r.edad !== null && r.edad !== undefined && ` · ${r.edad} años`}</p></> },
          { titulo: "Beneficiario", celda: (r) => <div className="flex flex-wrap gap-1">{r.beneficiario_eps ? <Insignia tono="info">EPS</Insignia> : null}{r.beneficiario_ccf ? <Insignia tono="info">Caja</Insignia> : null}{!r.beneficiario_eps && !r.beneficiario_ccf && <span className="text-xs text-slate-500">No</span>}</div> },
          { titulo: "Revisar", celda: (r) => (r.advertencias as string[]).length ? <ul className="text-xs text-amber-800">{(r.advertencias as string[]).map((a) => <li key={a} className="flex gap-1"><WarningRegular className="mt-0.5 size-3 shrink-0" />{a}</li>)}</ul> : null },
        ]}
      />
    </div>
  );
}

export function HojaDeVida({ c }: { c: Colaborador }) {
  const editable = useEditable(c);
  return (
    <div className="space-y-4">
      <Seccion
        titulo="Formación académica"
        ayuda="El soporte se elige entre los archivos de Documentos."
        c={c}
        ruta="formacion-academica"
        editable={editable}
        vacio="Sin estudios" ilustracion="documento"
        campos={[
          { nombre: "nivel", etiqueta: "Nivel", tipo: "seleccion", opciones: NIVELES, requerido: true },
          { nombre: "titulo", etiqueta: "Título", requerido: true },
          { nombre: "institucion", etiqueta: "Institución", requerido: true },
          { nombre: "fecha_grado", etiqueta: "Fecha de grado", tipo: "fecha" },
          { nombre: "tarjeta_profesional", etiqueta: "Tarjeta profesional" },
          { nombre: "archivo_id", etiqueta: "Soporte", tipo: "soporte" },
          { nombre: "en_curso", etiqueta: "En curso", tipo: "casilla" },
        ]}
        columnas={[
          { titulo: "Estudio", celda: (r) => <><p>{String(r.titulo)}</p><p className="text-xs text-slate-500">{NIVELES[String(r.nivel)]} · {String(r.institucion)}</p></> },
          { titulo: "Grado", celda: (r) => (r.en_curso ? <Insignia tono="info">En curso</Insignia> : fecha(r.fecha_grado as string | null)) },
          { titulo: "Tarjeta", celda: (r) => (r.tarjeta_profesional as string) ?? "—" },
          { titulo: "Soporte", celda: (r) => (r.archivo_id ? <Insignia tono="exito">Adjunto</Insignia> : <span className="text-xs text-slate-500">Sin soporte</span>) },
        ]}
      />
      <Seccion
        titulo="Experiencia laboral"
        c={c}
        ruta="experiencia"
        editable={editable}
        vacio="Sin experiencia" ilustracion="grafico"
        campos={[
          { nombre: "empresa", etiqueta: "Empresa", requerido: true },
          { nombre: "cargo", etiqueta: "Cargo", requerido: true },
          { nombre: "desde", etiqueta: "Desde", tipo: "fecha", requerido: true },
          { nombre: "hasta", etiqueta: "Hasta", tipo: "fecha", ayuda: "Vacío: empleo actual." },
          { nombre: "archivo_id", etiqueta: "Certificado laboral", tipo: "soporte" },
          { nombre: "funciones", etiqueta: "Funciones", tipo: "area" },
        ]}
        columnas={[
          { titulo: "Cargo", celda: (r) => <><p>{String(r.cargo)}</p><p className="text-xs text-slate-500">{String(r.empresa)}</p></> },
          { titulo: "Periodo", celda: (r) => <span className="text-xs">{fecha(r.desde as string)} – {r.hasta ? fecha(r.hasta as string) : "actual"}</span> },
          { titulo: "Duración", celda: (r) => { const m = r.meses as number; return `${Math.floor(m / 12) ? `${Math.floor(m / 12)} a ` : ""}${m % 12} m`; } },
          { titulo: "Soporte", celda: (r) => (r.archivo_id ? <Insignia tono="exito">Adjunto</Insignia> : <span className="text-xs text-slate-500">Sin soporte</span>) },
        ]}
      />
    </div>
  );
}

export function Antecedentes({ c }: { c: Colaborador }) {
  return (
    <Seccion
      titulo="Antecedentes y referencias"
      ayuda="Solo los ve la empresa. La observación se guarda cifrada."
      c={c}
      ruta="antecedentes"
      editable
      vacio="Sin consultas" ilustracion="lupa"
      campos={[
        { nombre: "tipo", etiqueta: "Consulta", tipo: "seleccion", opciones: TIPOS_ANTECEDENTE, requerido: true },
        { nombre: "fecha_consulta", etiqueta: "Fecha de consulta", tipo: "fecha", requerido: true },
        { nombre: "resultado", etiqueta: "Resultado", tipo: "seleccion", opciones: RESULTADOS, requerido: true },
        { nombre: "archivo_id", etiqueta: "Soporte", tipo: "soporte" },
        { nombre: "observacion", etiqueta: "Observación", tipo: "area" },
      ]}
      columnas={[
        { titulo: "Consulta", celda: (r) => TIPOS_ANTECEDENTE[String(r.tipo)] },
        { titulo: "Fecha", celda: (r) => fecha(r.fecha_consulta as string) },
        { titulo: "Resultado", celda: (r) => <Insignia tono={r.resultado === "sin_anotaciones" || r.resultado === "favorable" ? "exito" : "aviso"}>{RESULTADOS[String(r.resultado)]}</Insignia> },
        { titulo: "Observación", celda: (r) => <span className="text-xs">{(r.observacion as string) ?? "—"}</span> },
      ]}
    />
  );
}
