import { useQuery } from "@tanstack/react-query";
import { AddRegular, DocumentMultipleRegular, SearchRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { CeldaPersona } from "@/components/Iniciales";
import { Boton, Dialogo, EncabezadoPagina, Entrada, Filtro, Insignia, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useCatalogoOrganizacion } from "@/lib/consultas";
import { useAbrirNuevo } from "@/lib/abrirNuevo";
import { useEmpresa } from "@/lib/empresa";
import { cop, ETIQUETAS, etiqueta, fecha } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Contrato } from "@/lib/tipos";
import { GenerarLote } from "./GenerarDocumento";
import { NuevoContrato, TIPOS_CONTRATO } from "./NuevoContrato";

export function Contratos() {
  const { puede } = useSesion();
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const { cargos } = useCatalogoOrganizacion(empresa?.id);
  const [estado, setEstado] = useState("vigente");
  const [tipo, setTipo] = useState("");
  const [buscar, setBuscar] = useState("");
  const [nuevo, setNuevo] = useAbrirNuevo();
  const [lote, setLote] = useState(false);

  const contratos = useQuery({
    queryKey: ["contratos", "", tipo],
    queryFn: () => api<Contrato[]>("/contratos", { query: { tipo } }),
  });
  const texto = buscar.trim().toLowerCase();
  // Se piden de todos los estados para mostrar la cantidad de cada uno.
  const visibles = contratos.data?.filter((k) => (!empresa || k.empresa_id === empresa.id) && (!texto || `${k.colaborador_nombre ?? ""} ${k.numero}`.toLowerCase().includes(texto)));
  const filas = visibles?.filter((k) => !estado || k.estado === estado);
  const cuantos = (e: string) => visibles?.filter((k) => k.estado === e).length;

  return (
    <>
      <EncabezadoPagina
        titulo="Contratos"
        acciones={
          puede("contratos:gestionar", "empresa") && (
            <>
              <Boton variante="secundario" onClick={() => setLote(true)}><DocumentMultipleRegular /> Generar documentos</Boton>
              <Boton onClick={() => setNuevo(true)}><AddRegular /> Nuevo contrato</Boton>
            </>
          )
        }
      />
      <Tarjeta>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-3">
          <Entrada className="max-w-xs!" antes={<SearchRegular />} placeholder="Nombre o número de contrato" value={buscar} onChange={(e) => setBuscar(e.target.value)} aria-label="Buscar contratos" />
          <Filtro etiqueta="Estado" valor={estado} alCambiar={setEstado} opciones={[{ valor: "", etiqueta: "Todos", cantidad: visibles?.length }, { valor: "vigente", etiqueta: "Vigentes", cantidad: cuantos("vigente") }, { valor: "terminado", etiqueta: "Terminados", cantidad: cuantos("terminado") }, { valor: "anulado", etiqueta: "Anulados", cantidad: cuantos("anulado") }]} />
          <Seleccion className="w-48!" value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo">
            <option value="">Todos los tipos</option>
            {TIPOS_CONTRATO.map((t) => <option key={t} value={t}>{ETIQUETAS[t]}</option>)}
          </Seleccion>
        </div>
        <Tabla
          filas={filas}
          vacio={contratos.data?.length || tipo ? "Sin resultados" : "Sin contratos"}
          ilustracion={contratos.data?.length || tipo ? "lupa" : "documento"}
          accion={contratos.data?.length || tipo
            ? <Boton tamano="sm" variante="secundario" onClick={() => { setBuscar(""); setTipo(""); setEstado(""); }}>Limpiar filtros</Boton>
            : puede("contratos:gestionar", "empresa") && <Boton tamano="sm" variante="secundario" onClick={() => setNuevo(true)}>Crear contrato</Boton>}
          cargando={contratos.isLoading}
          clave={(k) => k.id}
          alSeleccionar={(k) => navegar(`/contratos/${k.id}`)}
          columnas={[
            { titulo: "Colaborador", celda: (k) => <CeldaPersona nombre={k.colaborador_nombre} detalle={k.numero} /> },
            { titulo: "Tipo", className: "md:whitespace-nowrap", celda: (k) => etiqueta(k.tipo) },
            { titulo: "Cargo", celda: (k) => nombrePor(cargos, k.cargo_id, "nombre") },
            { titulo: "Inicio", celda: (k) => fecha(k.fecha_inicio) },
            { titulo: "Vence", celda: (k) => fecha(k.terminacion?.fecha ?? k.fecha_fin_vigente) },
            { titulo: "Salario", className: "text-right", celda: (k) => <span className="tabular-nums">{cop(k.salario)}</span> },
            { titulo: "Estado", celda: (k) => <Insignia tono={k.estado === "vigente" ? "exito" : "neutro"}>{etiqueta(k.estado)}</Insignia> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={lote} alCambiar={setLote} titulo="Generar en lote" ayuda="Un borrador por contrato vigente; cada uno se revisa y se envía a firma por separado." ancho="2xl">
        <GenerarLote alCerrar={() => setLote(false)} />
      </Dialogo>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo contrato" ancho="3xl">
        <NuevoContrato alCerrar={() => setNuevo(false)} />
      </Dialogo>
    </>
  );
}
