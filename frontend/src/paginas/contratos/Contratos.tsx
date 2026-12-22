import { useQuery } from "@tanstack/react-query";
import { AddRegular, DocumentMultipleRegular } from "@fluentui/react-icons";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Boton, Dialogo, EncabezadoPagina, Insignia, Seleccion, Tabla, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { nombrePor, useCatalogoOrganizacion } from "@/lib/consultas";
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
  const [nuevo, setNuevo] = useState(false);
  const [lote, setLote] = useState(false);

  const contratos = useQuery({
    queryKey: ["contratos", estado, tipo],
    queryFn: () => api<Contrato[]>("/contratos", { query: { estado, tipo } }),
  });
  const filas = contratos.data?.filter((k) => !empresa || k.empresa_id === empresa.id);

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
          <Seleccion className="w-40!" value={estado} onChange={(e) => setEstado(e.target.value)} aria-label="Estado">
            <option value="">Todos</option>
            <option value="vigente">Vigentes</option>
            <option value="terminado">Terminados</option>
            <option value="anulado">Anulados</option>
          </Seleccion>
          <Seleccion className="w-48!" value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo">
            <option value="">Todos los tipos</option>
            {TIPOS_CONTRATO.map((t) => <option key={t} value={t}>{ETIQUETAS[t]}</option>)}
          </Seleccion>
          <span className="ml-auto text-xs text-slate-500">{filas?.length ?? 0} contratos</span>
        </div>
        <Tabla
          filas={filas}
          cargando={contratos.isLoading}
          clave={(k) => k.id}
          alSeleccionar={(k) => navegar(`/contratos/${k.id}`)}
          columnas={[
            { titulo: "Número", celda: (k) => <span className="font-mono text-xs">{k.numero}</span> },
            { titulo: "Colaborador", celda: (k) => <span className="font-medium">{k.colaborador_nombre ?? "—"}</span> },
            { titulo: "Tipo", celda: (k) => etiqueta(k.tipo) },
            { titulo: "Cargo", celda: (k) => nombrePor(cargos, k.cargo_id, "nombre") },
            { titulo: "Inicio", celda: (k) => fecha(k.fecha_inicio) },
            { titulo: "Vence", celda: (k) => fecha(k.terminacion?.fecha ?? k.fecha_fin_vigente) },
            { titulo: "Salario", className: "text-right", celda: (k) => <span className="tabular-nums">{cop(k.salario)}</span> },
            { titulo: "Estado", celda: (k) => <Insignia tono={k.estado === "vigente" ? "exito" : "neutro"}>{etiqueta(k.estado)}</Insignia> },
          ]}
        />
      </Tarjeta>
      <Dialogo abierto={lote} alCambiar={setLote} titulo="Generar documentos para varias personas" descripcion="Crea un borrador por contrato vigente. Cada uno se revisa y se envía a firma desde su contrato." ancho="2xl">
        <GenerarLote alCerrar={() => setLote(false)} />
      </Dialogo>
      <Dialogo abierto={nuevo} alCambiar={setNuevo} titulo="Nuevo contrato" ancho="3xl">
        <NuevoContrato alCerrar={() => setNuevo(false)} />
      </Dialogo>
    </>
  );
}
