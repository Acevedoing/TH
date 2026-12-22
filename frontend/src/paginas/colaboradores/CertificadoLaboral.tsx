import { useQuery } from "@tanstack/react-query";
import { CheckmarkStarburstRegular, DocumentArrowDownRegular, ShieldErrorRegular } from "@fluentui/react-icons";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { LogoEccosis } from "@/components/Marca";
import { AlertaError, Boton, Campo, Cargando, Casilla, Dato, Dialogo, Entrada, PieFormulario, Tabla, Tarjeta } from "@/components/ui";
import { abrirArchivo, api } from "@/lib/api";
import { useAccion } from "@/lib/consultas";
import { cop, fecha } from "@/lib/formato";
import type { CertificadoLaboral, VerificacionLaboral } from "@/lib/tipos";

function Expedir({ colaboradorId, alCerrar }: { colaboradorId: string; alCerrar: () => void }) {
  const [dirigido, setDirigido] = useState("A quien interese");
  const [salario, setSalario] = useState(true);
  const expedir = useAccion(
    () => api<CertificadoLaboral>(`/colaboradores/${colaboradorId}/certificados-laborales`, { method: "POST", body: { dirigido_a: dirigido, incluye_salario: salario } }),
    { invalidar: [["certificados-laborales"]] },
  );
  if (expedir.data) {
    // La descarga se abre desde el clic: un navegador bloquea las ventanas abiertas tras una espera.
    return (
      <div className="space-y-3 text-center">
        <CheckmarkStarburstRegular className="mx-auto size-10 text-emerald-600" />
        <p className="text-sm">Certificado expedido. Código de verificación: <span className="font-mono font-semibold">{expedir.data.codigo}</span></p>
        <PieFormulario>
          <Boton variante="secundario" onClick={alCerrar}>Cerrar</Boton>
          <Boton onClick={() => abrirArchivo(`/colaboradores/certificados-laborales/${expedir.data!.id}/pdf`)}><DocumentArrowDownRegular className="size-4" /> Descargar PDF</Boton>
        </PieFormulario>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <Campo etiqueta="Dirigido a" ayuda="Por ejemplo: un banco, una embajada o «A quien interese»."><Entrada value={dirigido} onChange={(e) => setDirigido(e.target.value)} /></Campo>
      <Casilla etiqueta="Incluir el salario" checked={salario} onChange={(e) => setSalario(e.target.checked)} />
      <p className="text-xs text-slate-500">El certificado lleva un código que la entidad puede verificar en línea; la verificación nunca muestra su número de documento completo.</p>
      <AlertaError error={expedir.error} />
      <PieFormulario>
        <Boton variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton disabled={dirigido.trim().length < 3} cargando={expedir.isPending} onClick={() => expedir.mutate(undefined)}>Expedir certificado</Boton>
      </PieFormulario>
    </div>
  );
}

/** Botón que abre el diálogo para expedir el certificado laboral (autoservicio o Talento Humano). */
export function BotonCertificadoLaboral({ colaboradorId, variante = "secundario", className }: { colaboradorId: string; variante?: "primario" | "secundario"; className?: string }) {
  const [abierto, setAbierto] = useState(false);
  return (
    <>
      <Boton variante={variante} className={className} onClick={() => setAbierto(true)}><DocumentArrowDownRegular className="size-4" /> Certificado laboral</Boton>
      <Dialogo abierto={abierto} alCambiar={setAbierto} titulo="Certificado laboral" descripcion="Se genera al instante con la información de su contrato.">
        {abierto && <Expedir colaboradorId={colaboradorId} alCerrar={() => setAbierto(false)} />}
      </Dialogo>
    </>
  );
}

export function CertificadosLaborales({ colaboradorId }: { colaboradorId: string }) {
  const lista = useQuery({ queryKey: ["certificados-laborales", colaboradorId], queryFn: () => api<CertificadoLaboral[]>(`/colaboradores/${colaboradorId}/certificados-laborales`) });
  return (
    <Tarjeta>
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold">Certificados laborales</h2>
          <p className="text-xs text-slate-500">Expedidos en autoservicio, con código de verificación pública.</p>
        </div>
        <BotonCertificadoLaboral colaboradorId={colaboradorId} />
      </div>
      <Tabla
        filas={lista.data}
        cargando={lista.isLoading}
        clave={(c) => c.id}
        vacio="Aún no se ha expedido ningún certificado."
        columnas={[
          { titulo: "Expedido", celda: (c) => fecha(c.emitido_el) },
          { titulo: "Dirigido a", celda: (c) => c.dirigido_a },
          { titulo: "Salario", celda: (c) => (c.incluye_salario ? "Incluido" : "No") },
          { titulo: "Código", celda: (c) => <span className="font-mono text-xs">{c.codigo}</span> },
          { titulo: "", celda: (c) => <Boton tamano="sm" variante="fantasma" onClick={() => abrirArchivo(`/colaboradores/certificados-laborales/${c.id}/pdf`)}><DocumentArrowDownRegular className="size-4" /> PDF</Boton> },
        ]}
      />
    </Tarjeta>
  );
}

/** Página pública: cualquiera verifica un certificado laboral con su código, sin iniciar sesión. */
export function VerificarLaboral() {
  const { codigo: inicial = "" } = useParams();
  const [codigo, setCodigo] = useState(inicial);
  const [consultado, setConsultado] = useState(inicial);
  const v = useQuery({
    queryKey: ["verificar-laboral", consultado],
    queryFn: () => fetch(`/api/v1/publico/certificados-laborales/${encodeURIComponent(consultado)}`).then((r) => r.json() as Promise<VerificacionLaboral>),
    enabled: !!consultado,
  });
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    setConsultado(codigo.trim());
  };
  return (
    <div className="grid min-h-screen place-items-center bg-slate-100 p-4">
      <div className="w-full max-w-md space-y-4">
        <div className="space-y-3"><LogoEccosis alto={40} /><h1 className="text-lg font-semibold">Verificación de certificados laborales</h1></div>
        <form onSubmit={enviar} className="flex gap-2">
          <Entrada placeholder="Código, p. ej. ABCD-EFGH-JKLM" value={codigo} onChange={(e) => setCodigo(e.target.value)} className="font-mono! uppercase!" aria-label="Código de verificación" />
          <Boton type="submit">Verificar</Boton>
        </form>
        {v.isLoading && <Cargando />}
        {v.data && (
          <Tarjeta className="p-5">
            {v.data.valido ? (
              <p className="mb-4 flex items-center gap-2 font-semibold text-emerald-700"><CheckmarkStarburstRegular className="size-5" /> Certificado auténtico</p>
            ) : (
              <p className="flex items-center gap-2 font-semibold text-red-700"><ShieldErrorRegular className="size-5" /> No existe un certificado con ese código</p>
            )}
            {v.data.valido && (
              <dl className="grid gap-3 sm:grid-cols-2">
                <Dato titulo="Titular">{v.data.titular}</Dato>
                <Dato titulo="Documento">{v.data.documento}</Dato>
                <Dato titulo="Empresa">{v.data.empresa}</Dato>
                <Dato titulo="Cargo">{v.data.cargo}</Dato>
                <Dato titulo="Vinculado desde">{fecha(v.data.vinculado_desde)}</Dato>
                <Dato titulo="Hasta">{v.data.vinculado_hasta ? fecha(v.data.vinculado_hasta) : "Actualmente vinculado"}</Dato>
                <Dato titulo="Salario certificado">{v.data.salario ? cop(v.data.salario) : "No incluido"}</Dato>
                <Dato titulo="Expedido">{fecha(v.data.emitido_el)}</Dato>
              </dl>
            )}
          </Tarjeta>
        )}
      </div>
    </div>
  );
}
