import { useQuery } from "@tanstack/react-query";
import { AddRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import {
  AlertaError,
  Boton,
  Campo,
  Casilla,
  Dialogo,
  EncabezadoPagina,
  Entrada,
  Insignia,
  PieFormulario,
  Pestanas,
  Seleccion,
  Tabla,
  Tarjeta,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { etiqueta, fechaHora } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Alcance, AsignacionRol, Colaborador, Pagina, Rol, Usuario } from "@/lib/tipos";

const ALCANCES: Alcance[] = ["propio", "equipo", "area", "sede", "empresa"];

function EditorRoles({ roles, valor, alCambiar }: { roles: Rol[]; valor: AsignacionRol[]; alCambiar: (v: AsignacionRol[]) => void }) {
  const { empresa } = useEmpresa();
  const { sedes, areas } = useCatalogoOrganizacion(empresa?.id);
  const asignado = (codigo: string) => valor.find((a) => a.rol === codigo);
  const actualizar = (codigo: string, cambios: Partial<AsignacionRol>) =>
    alCambiar(valor.map((a) => (a.rol === codigo ? { ...a, ...cambios } : a)));

  return (
    <div className="divide-y divide-slate-100 rounded-md border border-slate-200">
      {roles.map((rol) => {
        const a = asignado(rol.codigo);
        const alcance = a?.alcance ?? rol.alcance_por_defecto;
        const refs = alcance === "sede" ? sedes : alcance === "area" ? areas : null;
        return (
          <div key={rol.codigo} className="flex flex-wrap items-center gap-2 px-3 py-2">
            <div className="min-w-48 flex-1">
              <Casilla
                etiqueta={rol.nombre}
                checked={!!a}
                onChange={(e) =>
                  alCambiar(
                    e.target.checked
                      ? [...valor, { rol: rol.codigo, alcance: rol.alcance_por_defecto, alcance_ref_id: null }]
                      : valor.filter((x) => x.rol !== rol.codigo),
                  )
                }
              />
            </div>
            {a && (
              <>
                <Seleccion
                  className="w-32!"
                  value={alcance}
                  onChange={(e) => actualizar(rol.codigo, { alcance: e.target.value as Alcance, alcance_ref_id: null })}
                  aria-label={`Alcance de ${rol.nombre}`}
                >
                  {ALCANCES.map((x) => (
                    <option key={x} value={x}>
                      {etiqueta(x)}
                    </option>
                  ))}
                </Seleccion>
                {refs && (
                  <Seleccion
                    className="w-44!"
                    value={a.alcance_ref_id ?? ""}
                    onChange={(e) => actualizar(rol.codigo, { alcance_ref_id: e.target.value || null })}
                    aria-label={`${etiqueta(alcance)} de ${rol.nombre}`}
                  >
                    <option value="">Seleccione…</option>
                    {refs.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.nombre}
                      </option>
                    ))}
                  </Seleccion>
                )}
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}

interface FormUsuario {
  email: string;
  nombre: string;
  password: string;
  colaborador_id: string;
}

function NuevoUsuario({ roles, alCerrar }: { roles: Rol[]; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const { register, handleSubmit } = useForm<FormUsuario>();
  const [asignaciones, setAsignaciones] = useState<AsignacionRol[]>([{ rol: "COLABORADOR", alcance: "propio", alcance_ref_id: null }]);
  const colaboradores = useQuery({
    queryKey: ["colaboradores", "selector", empresa?.id],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, tamano: 200 } }),
  });
  const crear = useAccion((d: FormUsuario) => api("/usuarios", { method: "POST", body: { ...d, colaborador_id: d.colaborador_id || null, roles: asignaciones } }), {
    exito: "Usuario creado. Deberá cambiar la contraseña al ingresar.",
    invalidar: [["usuarios"]],
  });

  return (
    <form onSubmit={handleSubmit((d) => crear.mutate(d, { onSuccess: alCerrar }))} className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Nombre">
          <Entrada required {...register("nombre")} />
        </Campo>
        <Campo etiqueta="Correo">
          <Entrada type="email" required {...register("email")} />
        </Campo>
        <Campo etiqueta="Contraseña temporal" ayuda="Mínimo 10 caracteres, letras y números.">
          <Entrada type="password" autoComplete="new-password" required minLength={10} {...register("password")} />
        </Campo>
        <Campo etiqueta="Colaborador vinculado" ayuda="Necesario para que vea su ficha y para el alcance de equipo.">
          <Seleccion {...register("colaborador_id")}>
            <option value="">Ninguno</option>
            {colaboradores.data?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.apellidos} {c.nombres}
              </option>
            ))}
          </Seleccion>
        </Campo>
      </div>
      <div>
        <p className="mb-2 text-sm font-medium text-slate-700">Roles y alcance</p>
        <EditorRoles roles={roles} valor={asignaciones} alCambiar={setAsignaciones} />
      </div>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>
          Cancelar
        </Boton>
        <Boton type="submit" cargando={crear.isPending} disabled={!asignaciones.length}>
          Crear usuario
        </Boton>
      </PieFormulario>
    </form>
  );
}

function EditarRoles({ usuario, roles, alCerrar }: { usuario: Usuario; roles: Rol[]; alCerrar: () => void }) {
  const [asignaciones, setAsignaciones] = useState<AsignacionRol[]>(usuario.roles);
  const guardar = useAccion(() => api(`/usuarios/${usuario.id}/roles`, { method: "PUT", body: asignaciones }), {
    exito: "Roles actualizados",
    invalidar: [["usuarios"]],
  });
  return (
    <div className="space-y-4">
      <EditorRoles roles={roles} valor={asignaciones} alCambiar={setAsignaciones} />
      <AlertaError error={guardar.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>
          Cancelar
        </Boton>
        <Boton cargando={guardar.isPending} disabled={!asignaciones.length} onClick={() => guardar.mutate(undefined, { onSuccess: alCerrar })}>
          Guardar
        </Boton>
      </PieFormulario>
    </div>
  );
}

export function Usuarios() {
  const { puede, me } = useSesion();
  const gestiona = puede("usuarios:gestionar", "empresa");
  const [buscar, setBuscar] = useState("");
  const [nuevo, setNuevo] = useState(false);
  const [editando, setEditando] = useState<Usuario | null>(null);

  const usuarios = useQuery({
    queryKey: ["usuarios", buscar],
    queryFn: () => api<Pagina<Usuario>>("/usuarios", { query: { buscar, tamano: 200 } }),
  });
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api<Rol[]>("/roles"), enabled: puede("roles:leer", "empresa") });
  const cambiarEstado = useAccion((u: Usuario) => api(`/usuarios/${u.id}`, { method: "PATCH", body: { activo: !u.activo } }), {
    exito: "Estado actualizado",
    invalidar: [["usuarios"]],
  });

  const tablaUsuarios = (
    <Tarjeta>
      <div className="border-b border-slate-100 p-3">
        <Entrada placeholder="Buscar por nombre o correo…" value={buscar} onChange={(e) => setBuscar(e.target.value)} className="sm:max-w-sm!" aria-label="Buscar usuario" />
      </div>
      <AlertaError error={cambiarEstado.error} />
      <Tabla
        filas={usuarios.data?.items}
        cargando={usuarios.isLoading}
        clave={(u) => u.id}
        columnas={[
          { titulo: "Usuario", celda: (u) => (<><p className="font-medium">{u.nombre}</p><p className="text-xs text-slate-500">{u.email}</p></>) },
          {
            titulo: "Roles",
            celda: (u) => (
              <div className="flex flex-wrap gap-1">
                {u.roles.map((r) => (
                  <Insignia key={r.rol} tono="info" className="whitespace-normal!">
                    {roles.data?.find((x) => x.codigo === r.rol)?.nombre ?? r.rol} · {etiqueta(r.alcance)}
                  </Insignia>
                ))}
              </div>
            ),
          },
          {
            titulo: "Estado",
            celda: (u) =>
              !u.activo ? <Insignia tono="peligro">Inactivo</Insignia>
              : u.bloqueado_hasta && new Date(u.bloqueado_hasta) > new Date() ? <Insignia tono="aviso">Bloqueado</Insignia>
              : u.debe_cambiar_password ? <Insignia tono="aviso">Clave temporal</Insignia>
              : <Insignia tono="exito">Activo</Insignia>,
          },
          { titulo: "Último acceso", celda: (u) => fechaHora(u.ultimo_acceso) },
          ...(gestiona
            ? [{
                titulo: "",
                className: "text-right whitespace-nowrap",
                celda: (u: Usuario) => (
                  <div className="flex flex-wrap gap-1 md:justify-end">
                    <Boton tamano="sm" variante="secundario" aria-label={`Roles de ${u.nombre}`} onClick={() => setEditando(u)} disabled={!roles.data}>
                      Roles
                    </Boton>
                    {u.id !== me?.id && (
                      <Boton tamano="sm" variante={u.activo ? "fantasma" : "secundario"} aria-label={`${u.activo ? "Desactivar" : "Activar"} a ${u.nombre}`} onClick={() => cambiarEstado.mutate(u)}>
                        {u.activo ? "Desactivar" : "Activar"}
                      </Boton>
                    )}
                  </div>
                ),
              }]
            : []),
        ]}
      />
    </Tarjeta>
  );

  const tablaRoles = (
    <Tarjeta>
      <Tabla
        filas={roles.data}
        cargando={roles.isLoading}
        clave={(r) => r.codigo}
        columnas={[
          { titulo: "Rol", celda: (r) => (<><p className="font-medium">{r.nombre}</p><p className="text-xs text-slate-500">{r.codigo}</p></>) },
          { titulo: "Alcance por defecto", celda: (r) => etiqueta(r.alcance_por_defecto) },
          { titulo: "Permisos", celda: (r) => <p className="max-w-2xl text-xs leading-relaxed text-slate-600">{r.permisos.join(" · ")}</p> },
        ]}
      />
    </Tarjeta>
  );

  return (
    <>
      <EncabezadoPagina
        titulo="Usuarios y roles"
        descripcion="El alcance (propio, equipo, área, sede, empresa) se otorga al asignar cada rol."
        acciones={gestiona && roles.data && (
          <Boton onClick={() => setNuevo(true)}>
            <AddRegular /> Nuevo usuario
          </Boton>
        )}
      />
      <Pestanas parametro="ver" pestanas={[{ id: "usuarios", titulo: "Usuarios", contenido: tablaUsuarios }, { id: "roles", titulo: "Roles y permisos", contenido: tablaRoles }]} />
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo usuario" ancho="2xl">
        {roles.data && <NuevoUsuario roles={roles.data} alCerrar={() => setNuevo(false)} />}
      </Dialogo>
      <Dialogo abierto={!!editando} alCambiar={() => setEditando(null)} titulo={`Roles de ${editando?.nombre ?? ""}`} ancho="2xl">
        {editando && roles.data && <EditarRoles usuario={editando} roles={roles.data} alCerrar={() => setEditando(null)} />}
      </Dialogo>
    </>
  );
}
