import { EncabezadoPagina, Pestanas } from "@/components/ui";
import { useSesion } from "@/lib/sesion";
import { Dotacion } from "./Dotacion";
import { Examenes, Restricciones } from "./Examenes";
import { Psicosocial } from "./Psicosocial";

export function Sst() {
  const { puede } = useSesion();
  const examenes = puede("examenes_medicos:gestionar", "empresa");
  const pestanas = [
    ...(examenes
      ? [
          { id: "examenes", titulo: "Exámenes médicos", contenido: <Examenes /> },
          { id: "restricciones", titulo: "Restricciones", contenido: <Restricciones /> },
        ]
      : []),
    { id: "dotacion", titulo: "Dotación y EPP", contenido: <Dotacion /> },
    { id: "psicosocial", titulo: "Riesgo psicosocial", contenido: <Psicosocial /> },
  ];
  return (
    <>
      <EncabezadoPagina titulo="Seguridad y salud en el trabajo" descripcion="Exámenes ocupacionales, restricciones, dotación, EPP y batería psicosocial (Decreto 1072 de 2015)." />
      <Pestanas pestanas={pestanas} parametro="ver" />
    </>
  );
}
