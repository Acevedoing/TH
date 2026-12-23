import { useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowLeftRegular, CertificateRegular, EditRegular, MailRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertaError,
  Boton,
  BotonEnlace,
  Campo,
  Cargando,
  Casilla,
  Dato,
  Dialogo,
  Entrada,
  Insignia,
  PieFormulario,
  Pestanas,
  Seleccion,
  Tabla,
  Tarjeta,
} from "@/components/ui";
import { Iniciales } from "@/components/Iniciales";
import { Portada, useBotonesPortada } from "@/components/Portada";
import { api } from "@/lib/api";
import { nombrePor, useAccion, useCatalogoOrganizacion, useEntidades } from "@/lib/consultas";
import { cop, etiqueta, fecha, fechaHora, hoyISO } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Afiliacion, Autorizacion, Colaborador, Contrato, Incapacidad, Politica, Sensibles, Solicitud } from "@/lib/tipos";
import { NuevoContrato } from "../contratos/NuevoContrato";
import { PanelDocumentos } from "../documentos/Documentos";
import { FormacionColaborador } from "../formacion/Participante";
import { CertificadosLaborales } from "./CertificadoLaboral";
import { Antecedentes, FamiliaYContactos, HojaDeVida } from "./Expediente";
import { TramosIncapacidad } from "../tiempos/Incapacidades";
import { SaldoVacaciones, SolicitarNovedad, TablaSolicitudes } from "../tiempos/Novedades";
import { LineaTiempo, ResumenFicha } from "../personas/Personas";
import { confirmar } from "@/components/Dialogos";

// ---------- datos personales ----------

function EditarDatos({ c, alCerrar }: { c: Colaborador; alCerrar: () => void }) {
  const { register, handleSubmit } = useForm({
    defaultValues: {
      nombres: c.nombres,
      apellidos: c.apellidos,
      email_corporativo: c.email_corporativo ?? "",
      email_personal: c.email_personal ?? "",
      celular: c.celular ?? "",
      direccion: c.direccion ?? "",
      municipio_dane: c.municipio_dane ?? "",
      estado_civil: c.estado_civil ?? "",
      identidad_genero: c.identidad_genero ?? "",
    },
  });
  const guardar = useAccion(
    (d: Record<string, string>) =>
      api(`/colaboradores/${c.id}`, { method: "PATCH", body: Object.fromEntries(Object.entries(d).map(([k, v]) => [k, v === "" ? null : v])) }),
    { exito: "Datos actualizados", invalidar: [["colaborador", c.id], ["colaboradores"], ["resumen", c.id]] },
  );
  return (
    <form onSubmit={handleSubmit((d) => guardar.mutate(d, { onSuccess: alCerrar }))} className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Nombres"><Entrada required {...register("nombres")} /></Campo>
        <Campo etiqueta="Apellidos"><Entrada required {...register("apellidos")} /></Campo>
        <Campo etiqueta="Correo corporativo"><Entrada type="email" {...register("email_corporativo")} /></Campo>
        <Campo etiqueta="Correo personal"><Entrada type="email" {...register("email_personal")} /></Campo>
        <Campo etiqueta="Celular"><Entrada pattern="\+?\d{7,15}" {...register("celular")} /></Campo>
        <Campo etiqueta="Municipio (DANE)"><Entrada pattern="\d{5}" {...register("municipio_dane")} /></Campo>
        <Campo etiqueta="Estado civil"><Entrada {...register("estado_civil")} /></Campo>
        <Campo etiqueta="Identidad de género"><Entrada {...register("identidad_genero")} /></Campo>
      </div>
      <Campo etiqueta="Dirección"><Entrada {...register("direccion")} /></Campo>
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={guardar.isPending}>Guardar</Boton>
      </PieFormulario>
    </form>
  );
}

function DatosPersonales({ c, editable }: { c: Colaborador; editable: boolean }) {
  const [editando, setEditando] = useState(false);
  return (
    <Tarjeta className="p-5">
      {editable && (
        <div className="mb-3 flex justify-end">
          <Boton tamano="sm" variante="secundario" onClick={() => setEditando(true)}><EditRegular /> Editar</Boton>
        </div>
      )}
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Dato titulo="Documento">{`${c.tipo_documento} ${c.numero_documento}`}</Dato>
        <Dato titulo="Fecha de nacimiento">{fecha(c.fecha_nacimiento)}</Dato>
        <Dato titulo="Sexo">{{ F: "Femenino", M: "Masculino", I: "Indeterminado" }[c.sexo]}</Dato>
        <Dato titulo="Correo corporativo">{c.email_corporativo}</Dato>
        <Dato titulo="Correo personal">{c.email_personal}</Dato>
        <Dato titulo="Celular">{c.celular}</Dato>
        <Dato titulo="Dirección">{c.direccion}</Dato>
        <Dato titulo="Municipio (DANE)">{c.municipio_dane}</Dato>
        <Dato titulo="Estado civil">{c.estado_civil}</Dato>
        <Dato titulo="Ingreso a la empresa">{fecha(c.fecha_ingreso_empresa)}</Dato>
        <Dato titulo="Retiro">{c.fecha_retiro_empresa ? fecha(c.fecha_retiro_empresa) : ""}</Dato>
      </dl>
      <Dialogo abierto={editando} alCambiar={setEditando} titulo="Editar datos personales" ancho="2xl">
        <EditarDatos c={c} alCerrar={() => setEditando(false)} />
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- contratos ----------

function ContratosColaborador({ c }: { c: Colaborador }) {
  const { puede } = useSesion();
  const navegar = useNavigate();
  const [nuevo, setNuevo] = useState(false);
  const { cargos } = useCatalogoOrganizacion(c.empresa_id);
  const contratos = useQuery({
    queryKey: ["contratos", { colaborador: c.id }],
    queryFn: () => api<Contrato[]>("/contratos", { query: { colaborador_id: c.id } }),
  });
  const tieneVigente = contratos.data?.some((k) => k.estado === "vigente");
  return (
    <Tarjeta>
      {puede("contratos:gestionar", "empresa") && !tieneVigente && (
        <div className="flex justify-end border-b border-slate-100 p-3">
          <Boton tamano="sm" onClick={() => setNuevo(true)}><AddRegular /> Nuevo contrato</Boton>
        </div>
      )}
      <Tabla
        filas={contratos.data}
        cargando={contratos.isLoading}
        clave={(k) => k.id}
        alSeleccionar={(k) => navegar(`/contratos/${k.id}`)}
        vacio="Sin contratos" ilustracion="documento" accion={puede("contratos:gestionar", "empresa") && <Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}>Crear contrato</Boton>}
        columnas={[
          { titulo: "Número", celda: (k) => <span className="font-mono text-xs">{k.numero}</span> },
          { titulo: "Tipo", celda: (k) => etiqueta(k.tipo) },
          { titulo: "Cargo", celda: (k) => nombrePor(cargos, k.cargo_id, "nombre") },
          { titulo: "Inicio", celda: (k) => fecha(k.fecha_inicio) },
          { titulo: "Fin", celda: (k) => fecha(k.terminacion?.fecha ?? k.fecha_fin_vigente) },
          { titulo: "Salario", celda: (k) => cop(k.salario) },
          { titulo: "Estado", celda: (k) => <Insignia tono={k.estado === "vigente" ? "exito" : "neutro"}>{etiqueta(k.estado)}</Insignia> },
        ]}
      />
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo contrato" ancho="3xl">
        <NuevoContrato colaboradorId={c.id} alCerrar={() => setNuevo(false)} />
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- afiliaciones ----------

function Afiliaciones({ c, editable }: { c: Colaborador; editable: boolean }) {
  const entidades = useEntidades();
  const [nueva, setNueva] = useState(false);
  const afiliaciones = useQuery({ queryKey: ["afiliaciones", c.id], queryFn: () => api<Afiliacion[]>(`/colaboradores/${c.id}/afiliaciones`) });
  const { register, handleSubmit, watch, reset } = useForm<{ entidad_id: string; fecha_afiliacion: string; nivel_riesgo_arl: string }>();
  const esArl = entidades.find((e) => e.id === watch("entidad_id"))?.tipo === "ARL";
  const registrar = useAccion(
    (d: { entidad_id: string; fecha_afiliacion: string; nivel_riesgo_arl: string }) =>
      api(`/colaboradores/${c.id}/afiliaciones`, { method: "POST", body: { ...d, nivel_riesgo_arl: esArl ? Number(d.nivel_riesgo_arl) : null } }),
    { exito: "Afiliación registrada", invalidar: [["afiliaciones", c.id], ["resumen", c.id]] },
  );

  return (
    <Tarjeta>
      {editable && (
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 p-3">
          <Boton tamano="sm" onClick={() => { reset({ fecha_afiliacion: hoyISO() }); registrar.reset(); setNueva(true); }}><AddRegular /> Registrar afiliación</Boton>
        </div>
      )}
      <Tabla
        filas={afiliaciones.data}
        cargando={afiliaciones.isLoading}
        clave={(a) => a.id}
        vacio="Sin afiliaciones" ilustracion="escudo"
        columnas={[
          { titulo: "Tipo", celda: (a) => <Insignia tono="info">{a.tipo}</Insignia> },
          { titulo: "Entidad", celda: (a) => nombrePor(entidades, a.entidad_id, "nombre") },
          { titulo: "Desde", celda: (a) => fecha(a.fecha_afiliacion) },
          { titulo: "Hasta", celda: (a) => (a.fecha_retiro ? fecha(a.fecha_retiro) : <Insignia tono="exito">Vigente</Insignia>) },
          { titulo: "Riesgo ARL", celda: (a) => (a.nivel_riesgo_arl ? ["I", "II", "III", "IV", "V"][a.nivel_riesgo_arl - 1] : "—") },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Registrar afiliación">
        <form onSubmit={handleSubmit((d) => registrar.mutate(d, { onSuccess: () => setNueva(false) }))} className="space-y-3">
          <Campo etiqueta="Entidad" ayuda={entidades.length ? undefined : "Registre primero la entidad en Configuración."}>
            <Seleccion required {...register("entidad_id")}>
              <option value="">Seleccione…</option>
              {entidades.map((e) => <option key={e.id} value={e.id}>{e.tipo} · {e.nombre}</option>)}
            </Seleccion>
          </Campo>
          <Campo etiqueta="Fecha de afiliación"><Entrada type="date" required {...register("fecha_afiliacion")} /></Campo>
          {esArl && (
            <Campo etiqueta="Nivel de riesgo ARL">
              <Seleccion required {...register("nivel_riesgo_arl")}>
                {["I", "II", "III", "IV", "V"].map((r, i) => <option key={r} value={i + 1}>Riesgo {r}</option>)}
              </Seleccion>
            </Campo>
          )}
          <AlertaError error={registrar.error} />
          <PieFormulario>
            <Boton type="button" variante="secundario" onClick={() => setNueva(false)}>Cancelar</Boton>
            <Boton type="submit" cargando={registrar.isPending}>Registrar</Boton>
          </PieFormulario>
        </form>
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- habeas data ----------

const FINALIDADES = [
  "Gestión de la relación laboral",
  "Afiliación y aportes al Sistema de Seguridad Social",
  "Seguridad y Salud en el Trabajo",
  "Bienestar laboral y beneficios",
  "Cuota de inclusión laboral",
];

function HabeasDataColaborador({ c }: { c: Colaborador }) {
  const { me, puede } = useSesion();
  const esTitular = me?.colaborador_id === c.id;
  const gestiona = puede("colaboradores:gestionar", "empresa");
  const [nueva, setNueva] = useState(false);
  const [finalidades, setFinalidades] = useState<string[]>([FINALIDADES[0]]);
  const [sensibles, setSensibles] = useState(false);
  const [canal, setCanal] = useState<"web" | "fisico">(esTitular ? "web" : "fisico");

  const politicas = useQuery({ queryKey: ["politicas"], queryFn: () => api<Politica[]>("/habeas-data/politicas") });
  const vigente = useQuery({ queryKey: ["politicas", "vigente"], queryFn: () => api<Politica>("/habeas-data/politicas/vigente"), retry: false });
  const autorizaciones = useQuery({ queryKey: ["autorizaciones", c.id], queryFn: () => api<Autorizacion[]>(`/colaboradores/${c.id}/autorizaciones`) });

  const invalidar = [["autorizaciones", c.id], ["resumen", c.id]];
  const registrar = useAccion(
    () => api(`/colaboradores/${c.id}/autorizaciones`, { method: "POST", body: { politica_id: vigente.data?.id, finalidades, incluye_sensibles: sensibles, canal } }),
    { exito: "Autorización registrada", invalidar },
  );
  const revocar = useAccion((id: string) => api(`/colaboradores/${c.id}/autorizaciones/${id}/revocar`, { method: "POST" }), { exito: "Autorización revocada", invalidar });

  return (
    <Tarjeta>
      {(esTitular || gestiona) && (
        <div className="flex items-center justify-between border-b border-slate-100 p-3">
          <p className="text-xs text-slate-500">
            {vigente.data ? <>Política vigente: versión <strong>{vigente.data.numero_version}</strong></> : "Sin política vigente"}
          </p>
          <Boton tamano="sm" disabled={!vigente.data} onClick={() => { registrar.reset(); setNueva(true); }}><AddRegular /> Registrar autorización</Boton>
        </div>
      )}
      <AlertaError error={revocar.error} />
      <Tabla
        filas={autorizaciones.data}
        cargando={autorizaciones.isLoading}
        clave={(a) => a.id}
        vacio="Sin autorizaciones" ilustracion="documento" accion={(esTitular || gestiona) && vigente.data && <Boton tamano="sm" variante="secundario" onClick={() => { registrar.reset(); setNueva(true); }}>Nueva autorización</Boton>}
        columnas={[
          { titulo: "Otorgada", celda: (a) => fechaHora(a.otorgada_at) },
          { titulo: "Política", celda: (a) => nombrePor(politicas.data ?? [], a.politica_id, "numero_version") },
          { titulo: "Finalidades", celda: (a) => <span className="text-xs">{a.finalidades.join(" · ")}</span> },
          { titulo: "Sensibles", celda: (a) => (a.incluye_sensibles ? <Insignia tono="info">Incluidos</Insignia> : "No") },
          { titulo: "Canal", celda: (a) => (a.canal === "web" ? "Web" : "Físico") },
          {
            titulo: "Estado",
            celda: (a) =>
              a.revocada_at ? <Insignia tono="peligro">Revocada {fecha(a.revocada_at)}</Insignia>
              : a.politica_id !== vigente.data?.id ? <Insignia tono="aviso">Política anterior</Insignia>
              : <Insignia tono="exito">Vigente</Insignia>,
          },
          {
            titulo: "",
            className: "text-right",
            celda: (a) => !a.revocada_at && (esTitular || gestiona) && (
              <Boton tamano="sm" variante="fantasma" onClick={() => void confirmar({ titulo: "¿Revocar esta autorización?", peligro: true }).then((ok) => ok && revocar.mutate(a.id))}>Revocar</Boton>
            ),
          },
        ]}
      />
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Autorización de datos" ayuda="Ley 1581 de 2012 y Decreto 1377 de 2013.">
        <div className="space-y-3">
          <p className="text-sm font-medium text-slate-700">Finalidades autorizadas</p>
          {FINALIDADES.map((f) => (
            <Casilla key={f} etiqueta={f} checked={finalidades.includes(f)} onChange={(e) => setFinalidades(e.target.checked ? [...finalidades, f] : finalidades.filter((x) => x !== f))} />
          ))}
          <div className="rounded-md border border-slate-200 p-3">
            <Casilla etiqueta="Autoriza el tratamiento de datos sensibles (salud, discapacidad, etnia…)" checked={sensibles} onChange={(e) => setSensibles(e.target.checked)} />
            <p className="mt-1 pl-6 text-xs text-slate-600">Facultativa</p>
          </div>
          {!esTitular && (
            <Campo etiqueta="Canal">
              <Seleccion value={canal} onChange={(e) => setCanal(e.target.value as "web" | "fisico")}>
                <option value="fisico">Documento físico firmado</option>
                <option value="web">Web</option>
              </Seleccion>
            </Campo>
          )}
          <AlertaError error={registrar.error} />
          <PieFormulario>
            <Boton variante="secundario" onClick={() => setNueva(false)}>Cancelar</Boton>
            <Boton disabled={!finalidades.length} cargando={registrar.isPending} onClick={() => registrar.mutate(undefined, { onSuccess: () => setNueva(false) })}>
              Registrar
            </Boton>
          </PieFormulario>
        </div>
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- datos sensibles ----------

function DatosSensibles({ c }: { c: Colaborador }) {
  const { puede } = useSesion();
  const [finalidad, setFinalidad] = useState("");
  const [datos, setDatos] = useState<Sensibles | null>(null);
  const [editando, setEditando] = useState(false);
  const { register, handleSubmit, reset, watch } = useForm<Omit<Sensibles, "colaborador_id">>();

  const consultar = useAccion(() => api<Sensibles>(`/colaboradores/${c.id}/sensibles`, { query: { finalidad } }));
  const guardar = useAccion(
    (d: Omit<Sensibles, "colaborador_id">) =>
      api(`/colaboradores/${c.id}/sensibles`, {
        method: "PUT",
        body: { ...d, grupo_sanguineo: d.grupo_sanguineo || null, tipo_discapacidad: d.tiene_discapacidad ? d.tipo_discapacidad || null : null, etnia: d.etnia || null },
      }),
    { exito: "Datos sensibles guardados", invalidar: [["auditoria"]] },
  );

  const abrirEdicion = () => {
    reset({ grupo_sanguineo: datos?.grupo_sanguineo ?? "", tiene_discapacidad: datos?.tiene_discapacidad ?? false, tipo_discapacidad: datos?.tipo_discapacidad ?? "", etnia: datos?.etnia ?? "", victima_conflicto: datos?.victima_conflicto ?? false });
    guardar.reset();
    setEditando(true);
  };

  return (
    <Tarjeta className="p-5">
      {!datos ? (
        <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); consultar.mutate(undefined, { onSuccess: setDatos }); }}>
          <Campo etiqueta="Finalidad de la consulta" ayuda="La consulta queda registrada (Ley 1581 de 2012, art. 5)." className="min-w-72 flex-1">
            <Entrada required minLength={5} placeholder="Ej. Reporte de cuota de inclusión" value={finalidad} onChange={(e) => setFinalidad(e.target.value)} />
          </Campo>
          <Boton type="submit" cargando={consultar.isPending}>Consultar</Boton>
        </form>
      ) : (
        <>
          <dl className="grid gap-4 sm:grid-cols-3">
            <Dato titulo="Grupo sanguíneo">{datos.grupo_sanguineo}</Dato>
            <Dato titulo="Discapacidad">{datos.tiene_discapacidad === null ? "" : datos.tiene_discapacidad ? `Sí · ${datos.tipo_discapacidad ?? "sin tipo"}` : "No"}</Dato>
            <Dato titulo="Pertenencia étnica">{datos.etnia}</Dato>
            <Dato titulo="Víctima del conflicto armado">{datos.victima_conflicto === null ? "" : datos.victima_conflicto ? "Sí" : "No"}</Dato>
          </dl>
          <div className="mt-4 flex gap-2">
            {puede("datos_sensibles:gestionar") && <Boton tamano="sm" variante="secundario" onClick={abrirEdicion}><EditRegular /> Editar</Boton>}
            <Boton tamano="sm" variante="fantasma" onClick={() => setDatos(null)}>Ocultar</Boton>
          </div>
        </>
      )}
      <AlertaError error={consultar.error} />
      <Dialogo abierto={editando} alCambiar={setEditando} titulo="Datos sensibles">
        <form
          onSubmit={handleSubmit((d) =>
            guardar.mutate(d, {
              onSuccess: () => {
                setEditando(false);
                consultar.mutate(undefined, { onSuccess: setDatos });
              },
            }),
          )}
          className="space-y-3"
        >
          <Campo etiqueta="Grupo sanguíneo">
            <Seleccion {...register("grupo_sanguineo")}>
              <option value="">No informado</option>
              {["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"].map((g) => <option key={g}>{g}</option>)}
            </Seleccion>
          </Campo>
          <Casilla etiqueta="Tiene discapacidad certificada" {...register("tiene_discapacidad")} />
          {watch("tiene_discapacidad") && <Campo etiqueta="Tipo de discapacidad"><Entrada {...register("tipo_discapacidad")} /></Campo>}
          <Campo etiqueta="Pertenencia étnica"><Entrada {...register("etnia")} /></Campo>
          <Casilla etiqueta="Víctima del conflicto armado" {...register("victima_conflicto")} />
          <AlertaError error={guardar.error} />
          <PieFormulario>
            <Boton type="button" variante="secundario" onClick={() => setEditando(false)}>Cancelar</Boton>
            <Boton type="submit" cargando={guardar.isPending}>Guardar</Boton>
          </PieFormulario>
        </form>
      </Dialogo>
    </Tarjeta>
  );
}

// ---------- tiempo ----------

function TiempoColaborador({ c }: { c: Colaborador }) {
  const { puede } = useSesion();
  const [nueva, setNueva] = useState(false);
  const novedades = useQuery({ queryKey: ["novedades", "colaborador", c.id], queryFn: () => api<Solicitud[]>("/tiempos/novedades", { query: { colaborador_id: c.id } }) });
  const incapacidades = useQuery({ queryKey: ["incapacidades", c.id], queryFn: () => api<Incapacidad[]>("/tiempos/incapacidades", { query: { colaborador_id: c.id } }) });
  return (
    <div className="space-y-4">
      {c.fecha_ingreso_empresa && <SaldoVacaciones colaboradorId={c.id} />}
      <Tarjeta>
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold">Vacaciones y permisos</h2>
          {puede("novedades:aprobar", "equipo") && c.estado === "activo" && <Boton tamano="sm" onClick={() => setNueva(true)}><AddRegular /> Registrar</Boton>}
        </div>
        <TablaSolicitudes filas={novedades.data} cargando={novedades.isLoading} mostrarColaborador={false} decidir={puede("novedades:aprobar", "equipo")} />
      </Tarjeta>
      <Tarjeta>
        <h2 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold">Incapacidades</h2>
        <Tabla
          filas={incapacidades.data}
          cargando={incapacidades.isLoading}
          clave={(i) => i.id}
          vacio="Sin incapacidades" ilustracion="escudo"
          columnas={[
            { titulo: "Periodo", celda: (i) => `${fecha(i.fecha_inicio)} – ${fecha(i.fecha_fin)} (${i.dias} días)` },
            { titulo: "Origen", celda: (i) => (i.origen === "laboral" ? "Laboral" : "Común") },
            { titulo: "Quién paga", celda: (i) => <TramosIncapacidad i={i} /> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={nueva} alCambiar={setNueva} titulo="Registrar novedad">
        <SolicitarNovedad colaboradorFijo={c.id} alCerrar={() => setNueva(false)} />
      </Dialogo>
    </div>
  );
}

// ---------- página ----------

export function DetalleColaborador() {
  const { id = "" } = useParams();
  const { me, puede } = useSesion();
  const boton = useBotonesPortada();
  const colaborador = useQuery({ queryKey: ["colaborador", id], queryFn: () => api<Colaborador>(`/colaboradores/${id}`) });

  if (colaborador.isLoading) return <Cargando />;
  if (colaborador.error || !colaborador.data) return <AlertaError error={colaborador.error ?? new Error("Colaborador no encontrado")} />;
  const c = colaborador.data;
  const editable = puede("colaboradores:gestionar");
  const esTitular = me?.colaborador_id === c.id;
  const certificable = esTitular || editable;

  return (
    <>
      {puede("colaboradores:leer", "equipo") && (
        <Link to="/colaboradores" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
          <ArrowLeftRegular className="size-4" /> Colaboradores
        </Link>
      )}
      <Portada
        titulo={`${c.nombres} ${c.apellidos}`}
        avatar={<span data-avatar-ficha style={{ viewTransitionName: "avatar-persona" }} className="rounded-full ring-3 ring-white/30"><Iniciales nombre={`${c.nombres.split(" ")[0]} ${c.apellidos}`} tamano={56} /></span>}
        lado={
          <div className="flex flex-wrap gap-2">
            {certificable && <BotonEnlace a="?seccion=documentos" className={boton.claro}><CertificateRegular /> Certificado</BotonEnlace>}
            {!esTitular && c.email_corporativo && <BotonEnlace a={`mailto:${c.email_corporativo}`} variante="secundario" className={boton.vidrio}><MailRegular /> Escribir</BotonEnlace>}
          </div>
        }
      >
        <p className="mt-1 text-sm">{c.tipo_documento} {c.numero_documento} · {etiqueta(c.estado)}</p>
      </Portada>
      <ResumenFicha colaboradorId={c.id} />
      <Pestanas
        lateral
        parametro="seccion"
        pestanas={[
          { id: "linea", titulo: "Línea de tiempo", contenido: <LineaTiempo colaboradorId={c.id} /> },
          { id: "datos", titulo: "Datos personales", contenido: <DatosPersonales c={c} editable={editable} /> },
          ...(puede("contratos:leer") ? [{ id: "contratos", titulo: "Contratos", contenido: <ContratosColaborador c={c} /> }] : []),
          ...(puede("novedades:leer") ? [{ id: "tiempo", titulo: "Tiempo", contenido: <TiempoColaborador c={c} /> }] : []),
          ...(puede("formacion:leer") ? [{ id: "formacion", titulo: "Formación", contenido: <FormacionColaborador colaboradorId={c.id} /> }] : []),
          { id: "familia", titulo: "Familia y contactos", contenido: <FamiliaYContactos c={c} /> },
          { id: "hoja", titulo: "Hoja de vida", contenido: <HojaDeVida c={c} /> },
          {
            id: "documentos",
            titulo: "Documentos",
            contenido: (
              <div className="space-y-4">
                {certificable && <CertificadosLaborales colaboradorId={c.id} />}
                <PanelDocumentos colaboradorId={c.id} />
              </div>
            ),
          },
          ...(puede("colaboradores:gestionar") ? [{ id: "antecedentes", titulo: "Antecedentes", contenido: <Antecedentes c={c} /> }] : []),
          { id: "afiliaciones", titulo: "Seguridad social", contenido: <Afiliaciones c={c} editable={editable} /> },
          { id: "habeas", titulo: "Habeas data", contenido: <HabeasDataColaborador c={c} /> },
          ...(puede("datos_sensibles:leer") ? [{ id: "sensibles", titulo: "Datos sensibles", contenido: <DatosSensibles c={c} /> }] : []),
        ]}
      />
    </>
  );
}
