import { useQueries, useQuery } from "@tanstack/react-query";
import { AddRegular, ArrowUploadRegular, SearchRegular, FolderPersonRegular, MailRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CeldaPersona } from "@/components/Iniciales";
import { PanelPersona } from "@/components/PanelPersona";
import { AlertaError, Boton, BotonEnlace, Campo, Dialogo, EncabezadoPagina, Entrada, Filtro, Insignia, PieFormulario, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { useAbrirNuevo } from "@/lib/abrirNuevo";
import { useEmpresa } from "@/lib/empresa";
import { etiqueta, fecha, limpiar } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Colaborador, EstadoColaborador, Pagina } from "@/lib/tipos";

export const TONO_ESTADO: Record<EstadoColaborador, "exito" | "info" | "neutro"> = { activo: "exito", aspirante: "info", retirado: "neutro" };

export const TIPOS_DOCUMENTO = [
  ["CC", "Cédula de ciudadanía"],
  ["CE", "Cédula de extranjería"],
  ["TI", "Tarjeta de identidad"],
  ["PA", "Pasaporte"],
  ["PPT", "Permiso por Protección Temporal"],
  ["PEP", "Permiso Especial de Permanencia"],
];

type FormColaborador = Omit<Colaborador, "id" | "empresa_id" | "estado" | "fecha_ingreso_empresa" | "fecha_retiro_empresa" | "version">;

function NuevoColaborador({ alCerrar }: { alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const { register, handleSubmit } = useForm<FormColaborador>({ defaultValues: { tipo_documento: "CC", sexo: "F" } });
  const crear = useAccion((d: FormColaborador) => api<Colaborador>("/colaboradores", { method: "POST", body: { ...limpiar(d), empresa_id: empresa?.id } }), {
    exito: "Colaborador registrado",
    invalidar: [["colaboradores"]],
  });
  return (
    <form
      onSubmit={handleSubmit((d) =>
        crear.mutate(d, {
          onSuccess: (c) => {
            alCerrar();
            navegar(`/colaboradores/${c.id}`);
          },
        }),
      )}
      className="space-y-3"
    >
      <div className="grid gap-3 sm:grid-cols-[14rem_1fr]">
        <Campo etiqueta="Tipo de documento">
          <Seleccion {...register("tipo_documento")}>
            {TIPOS_DOCUMENTO.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Número de documento">
          <Entrada required pattern="[A-Za-z0-9]{3,20}" {...register("numero_documento")} />
        </Campo>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Nombres"><Entrada required {...register("nombres")} /></Campo>
        <Campo etiqueta="Apellidos"><Entrada required {...register("apellidos")} /></Campo>
        <Campo etiqueta="Fecha de nacimiento"><Entrada type="date" required {...register("fecha_nacimiento")} /></Campo>
        <Campo etiqueta="Sexo">
          <Seleccion {...register("sexo")}>
            <option value="F">Femenino</option>
            <option value="M">Masculino</option>
            <option value="I">Indeterminado</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Correo corporativo"><Entrada type="email" {...register("email_corporativo")} /></Campo>
        <Campo etiqueta="Correo personal"><Entrada type="email" {...register("email_personal")} /></Campo>
        <Campo etiqueta="Celular"><Entrada inputMode="tel" pattern="\+?\d{7,15}" {...register("celular")} /></Campo>
        <Campo etiqueta="Municipio (DANE)"><Entrada pattern="\d{5}" {...register("municipio_dane")} /></Campo>
      </div>
      <Campo etiqueta="Dirección"><Entrada {...register("direccion")} /></Campo>
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Registrar</Boton>
      </PieFormulario>
    </form>
  );
}

const ESTADOS = [{ valor: "", etiqueta: "Todos" }, { valor: "activo", etiqueta: "Activos" }, { valor: "aspirante", etiqueta: "Aspirantes" }, { valor: "retirado", etiqueta: "Retirados" }];

export function Colaboradores() {
  const { puede } = useSesion();
  const { empresa } = useEmpresa();
  const [parametros, setParametros] = useSearchParams();
  const elegido = parametros.get("persona");
  const [buscar, setBuscar] = useState("");
  const [estado, setEstado] = useState("");
  const [pagina, setPagina] = useState(1);
  const [nuevo, setNuevo] = useAbrirNuevo();

  const consulta = useQuery({
    queryKey: ["colaboradores", empresa?.id, buscar, estado, pagina],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, buscar, estado, pagina, tamano: 50 } }),
    placeholderData: (previo) => previo,
  });
  // Cantidad de cada estado, sin la búsqueda.
  const cantidades = useQueries({
    queries: ESTADOS.map((o) => ({
      queryKey: ["colaboradores", "total", o.valor, empresa?.id],
      queryFn: () => api<Pagina<unknown>>("/colaboradores", { query: { estado: o.valor, tamano: 1, empresa_id: empresa?.id } }),
      select: (p: Pagina<unknown>) => p.total,
      enabled: !!empresa,
    })),
  });
  const total = consulta.data?.total ?? 0;
  const persona = consulta.data?.items.find((c) => c.id === elegido);

  return (
    <>
      <EncabezadoPagina
        titulo="Colaboradores"
        acciones={puede("colaboradores:gestionar", "empresa") && empresa && (
          <div className="flex gap-2">
            <BotonEnlace a="/colaboradores/importar" variante="secundario"><ArrowUploadRegular /> Carga masiva</BotonEnlace>
            <Boton onClick={() => setNuevo(true)}><AddRegular /> Nuevo colaborador</Boton>
          </div>
        )}
      />
      <Tarjeta>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-3">
          <Entrada
            className="max-w-sm!"
            aria-label="Buscar colaboradores"
            antes={<SearchRegular />}
            placeholder="Nombre o documento"
            value={buscar}
            onChange={(e) => {
              setBuscar(e.target.value);
              setPagina(1);
            }}
          />
          <Filtro
            etiqueta="Estado"
            valor={estado}
            alCambiar={(v) => { setEstado(v); setPagina(1); }}
            opciones={ESTADOS.map((o, i) => ({ ...o, cantidad: buscar ? undefined : cantidades[i].data }))}
          />
          {total > 50 && (
            <div className="ml-auto flex gap-2">
              <Boton tamano="sm" variante="secundario" disabled={pagina === 1} onClick={() => setPagina((p) => p - 1)}>Anterior</Boton>
              <Boton tamano="sm" variante="secundario" disabled={pagina * 50 >= total} onClick={() => setPagina((p) => p + 1)}>Siguiente</Boton>
            </div>
          )}
        </div>
        <Tabla
          filas={consulta.data?.items}
          cargando={consulta.isLoading}
          clave={(c) => c.id}
          alSeleccionar={(c) => setParametros({ persona: c.id })}
          vacio={buscar || estado ? "Sin resultados" : "Sin colaboradores"}
          ilustracion={buscar || estado ? "lupa" : "personas"}
          accion={buscar || estado
            ? <Boton tamano="sm" variante="secundario" onClick={() => { setBuscar(""); setEstado(""); setPagina(1); }}>Limpiar filtros</Boton>
            : puede("colaboradores:gestionar", "empresa") && empresa && <Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}>Agregar colaborador</Boton>}
          columnas={[
            { titulo: "Colaborador", celda: (c) => <CeldaPersona nombre={`${c.apellidos} ${c.nombres}`} iniciales={`${c.nombres} ${c.apellidos}`} detalle={`${c.tipo_documento} ${c.numero_documento}`} /> },
            { titulo: "Correo", celda: (c) => c.email_corporativo ?? "—" },
            { titulo: "Estado", celda: (c) => <Insignia tono={TONO_ESTADO[c.estado]}>{etiqueta(c.estado)}</Insignia> },
            { titulo: "Ingreso", celda: (c) => fecha(c.fecha_ingreso_empresa) },
            {
              titulo: "",
              className: "text-right whitespace-nowrap max-md:hidden!",
              revelar: true,
              // La fila abre el resumen: estos accesos no deben abrirlo también.
              celda: (c) => (
                <span onClick={(ev) => ev.stopPropagation()}>
                  {c.email_corporativo && <BotonEnlace a={`mailto:${c.email_corporativo}`} tamano="sm" variante="fantasma" nombre={`Escribir a ${c.nombres} ${c.apellidos}`}><MailRegular /></BotonEnlace>}
                  <BotonEnlace a={`/colaboradores/${c.id}`} conAvatar tamano="sm" variante="fantasma" nombre={`Expediente de ${c.nombres} ${c.apellidos}`}><FolderPersonRegular /></BotonEnlace>
                </span>
              ),
            },
          ]}
        />
      </Tarjeta>
      <PanelPersona id={elegido} persona={persona && { ...persona, nombre: `${persona.nombres} ${persona.apellidos}` }} rutaPersona={(id) => `/colaboradores?persona=${id}`} alCerrar={() => setParametros({})} />
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo colaborador" ayuda="Queda como aspirante hasta tener un contrato." ancho="2xl">
        <NuevoColaborador alCerrar={() => setNuevo(false)} />
      </Dialogo>
    </>
  );
}
