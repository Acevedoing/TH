import { useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { AlertaError, AreaTexto, Boton, Campo, Casilla, Entrada, PieFormulario, Seleccion } from "@/components/ui";
import { api } from "@/lib/api";
import { useAccion, useCatalogoOrganizacion } from "@/lib/consultas";
import { useEmpresa } from "@/lib/empresa";
import { ETIQUETAS, limpiar } from "@/lib/formato";
import type { Colaborador, Contrato, Pagina, TipoContrato } from "@/lib/tipos";

export const TIPOS_CONTRATO: TipoContrato[] = ["indefinido", "fijo", "obra_labor", "aprendizaje", "practica_laboral", "ocasional"];
export const MODALIDADES = ["presencial", "hibrido", "teletrabajo", "trabajo_en_casa", "remoto"];

interface FormContrato {
  colaborador_id: string;
  tipo: TipoContrato;
  cargo_id: string;
  area_id: string;
  sede_id: string;
  centro_costo_id: string;
  jefe_inmediato_id: string;
  fecha_inicio: string;
  fecha_fin_pactada: string;
  descripcion_obra: string;
  salario: string;
  tipo_salario: "ordinario" | "integral";
  horas_semanales: string;
  modalidad: string;
  periodo_prueba_dias: number;
  sabado_laboral: boolean;
}

export function NuevoContrato({ colaboradorId, alCerrar }: { colaboradorId?: string; alCerrar: () => void }) {
  const { empresa } = useEmpresa();
  const navegar = useNavigate();
  const { cargos, areas, sedes, centros } = useCatalogoOrganizacion(empresa?.id);
  const colaboradores = useQuery({
    queryKey: ["colaboradores", "selector", empresa?.id],
    queryFn: () => api<Pagina<Colaborador>>("/colaboradores", { query: { empresa_id: empresa?.id, tamano: 200 } }),
  });
  const { register, handleSubmit, watch } = useForm<FormContrato>({
    defaultValues: { colaborador_id: colaboradorId ?? "", tipo: "indefinido", tipo_salario: "ordinario", modalidad: "presencial", horas_semanales: "42", periodo_prueba_dias: 60 },
  });
  const tipo = watch("tipo");
  const conFin = tipo === "fijo" || tipo === "aprendizaje" || tipo === "practica_laboral";

  const crear = useAccion(
    (d: FormContrato) =>
      api<Contrato>("/contratos", {
        method: "POST",
        // Un <select> deshabilitado no se envía: el colaborador fijado llega por props.
        body: limpiar({ ...d, colaborador_id: colaboradorId ?? d.colaborador_id, fecha_fin_pactada: conFin ? d.fecha_fin_pactada : "", descripcion_obra: tipo === "obra_labor" ? d.descripcion_obra : "" }),
      }),
    { exito: "Contrato creado", invalidar: [["contratos"], ["colaboradores"]] },
  );

  const nombres = (colaboradores.data?.items ?? []).map((c) => [c.id, `${c.apellidos} ${c.nombres}`] as const);

  return (
    <form
      onSubmit={handleSubmit((d) =>
        crear.mutate(d, {
          onSuccess: (c) => {
            alCerrar();
            navegar(`/contratos/${c.id}`);
          },
        }),
      )}
      className="space-y-3"
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Campo etiqueta="Colaborador">
          <Seleccion required disabled={!!colaboradorId} {...register("colaborador_id")}>
            <option value="">Seleccione…</option>
            {nombres.map(([id, n]) => <option key={id} value={id}>{n}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Tipo de contrato" ayuda="Si no se indica, la ley lo presume indefinido.">
          <Seleccion {...register("tipo")}>
            {TIPOS_CONTRATO.map((t) => <option key={t} value={t}>{ETIQUETAS[t]}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Cargo">
          <Seleccion required {...register("cargo_id")}>
            <option value="">Seleccione…</option>
            {cargos.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Jefe inmediato" ayuda="Define el alcance de 'equipo' del líder.">
          <Seleccion {...register("jefe_inmediato_id")}>
            <option value="">Sin jefe asignado</option>
            {nombres.filter(([id]) => id !== colaboradorId).map(([id, n]) => <option key={id} value={id}>{n}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Área">
          <Seleccion {...register("area_id")}>
            <option value="">—</option>
            {areas.map((a) => <option key={a.id} value={a.id}>{a.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Sede">
          <Seleccion {...register("sede_id")}>
            <option value="">—</option>
            {sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Centro de costo">
          <Seleccion {...register("centro_costo_id")}>
            <option value="">—</option>
            {centros.map((c) => <option key={c.id} value={c.id}>{c.codigo} · {c.nombre}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Modalidad">
          <Seleccion {...register("modalidad")}>
            {MODALIDADES.map((m) => <option key={m} value={m}>{ETIQUETAS[m]}</option>)}
          </Seleccion>
        </Campo>
        <Campo etiqueta="Fecha de inicio"><Entrada type="date" required {...register("fecha_inicio")} /></Campo>
        {conFin && <Campo etiqueta="Fecha de terminación"><Entrada type="date" required {...register("fecha_fin_pactada")} /></Campo>}
        <Campo etiqueta="Salario mensual (COP)"><Entrada required inputMode="decimal" {...register("salario")} /></Campo>
        <Campo etiqueta="Tipo de salario">
          <Seleccion {...register("tipo_salario")}>
            <option value="ordinario">Ordinario</option>
            <option value="integral">Integral (mín. 13 SMLMV)</option>
          </Seleccion>
        </Campo>
        <Campo etiqueta="Horas semanales" ayuda="No puede superar la jornada máxima legal vigente.">
          <Entrada required inputMode="decimal" {...register("horas_semanales")} />
        </Campo>
        <Campo etiqueta="Periodo de prueba (días)" ayuda="Máx. 60; en fijos < 1 año, 1/5 del término.">
          <Entrada type="number" min={0} {...register("periodo_prueba_dias", { valueAsNumber: true })} />
        </Campo>
      </div>
      <Casilla etiqueta="El sábado es día laboral (afecta el conteo de días hábiles de vacaciones)" {...register("sabado_laboral")} />
      {tipo === "obra_labor" && (
        <Campo etiqueta="Descripción detallada de la obra o labor">
          <AreaTexto required minLength={30} {...register("descripcion_obra")} />
        </Campo>
      )}
      <AlertaError error={crear.error} />
      <PieFormulario>
        <Boton type="button" variante="secundario" onClick={alCerrar}>Cancelar</Boton>
        <Boton type="submit" cargando={crear.isPending}>Crear contrato</Boton>
      </PieFormulario>
    </form>
  );
}
