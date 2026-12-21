import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ProveedorDialogos } from "@/components/Dialogos";
import { Cargando } from "@/components/ui";
import { Plantilla } from "@/components/Plantilla";
import { ProveedorEmpresa } from "@/lib/empresa";
import { ProveedorSesion, useSesion } from "@/lib/sesion";
import type { Alcance } from "@/lib/tipos";
import { Auditoria } from "@/paginas/Auditoria";
import { CambiarPassword } from "@/paginas/CambiarPassword";
import { Bienestar } from "@/paginas/bienestar/Bienestar";
import { Comites, Votaciones } from "@/paginas/comites/Comites";
import { Convivencia } from "@/paginas/comites/Convivencia";
import { CicloVida } from "@/paginas/ciclo_vida/CicloVida";
import { DetalleProceso } from "@/paginas/ciclo_vida/DetalleProceso";
import { PazSalvoPendientes } from "@/paginas/ciclo_vida/PazSalvoPendientes";
import { Rotacion } from "@/paginas/ciclo_vida/Rotacion";
import { DetalleColaborador } from "@/paginas/colaboradores/DetalleColaborador";
import { Colaboradores } from "@/paginas/colaboradores/Colaboradores";
import { ImportarColaboradores } from "@/paginas/colaboradores/Importar";
import { Directorio, Organigrama } from "@/paginas/personas/Personas";
import { Comunicados } from "@/paginas/cultura/Comunicados";
import { Reconocimientos } from "@/paginas/cultura/Reconocimientos";
import { Retroalimentacion, UnoAUno } from "@/paginas/desempeno/Continuo";
import { PlanesAccion } from "@/paginas/encuestas/Planes";
import { Jornadas, Marcar, PantallaPunto } from "@/paginas/tiempos/Asistencia";
import { TableroAnaliticaPagina } from "@/paginas/analitica/Tablero";
import { Empleo, Empleos } from "@/paginas/seleccion/Portal";
import { DetalleVacante, Vacantes } from "@/paginas/seleccion/Seleccion";
import { Contratos } from "@/paginas/contratos/Contratos";
import { DetalleContrato } from "@/paginas/contratos/DetalleContrato";
import { Plantillas } from "@/paginas/contratos/Plantillas";
import { Vencimientos } from "@/paginas/contratos/Vencimientos";
import { HabeasData } from "@/paginas/HabeasData";
import { Inicio, MisPendientes } from "@/paginas/Inicio";
import { VerificarLaboral } from "@/paginas/colaboradores/CertificadoLaboral";
import { Calendario } from "@/paginas/tiempos/Calendario";
import { Login } from "@/paginas/Login";
import { Organizacion } from "@/paginas/Organizacion";
import { Parametros } from "@/paginas/Parametros";
import { Usuarios } from "@/paginas/Usuarios";
import { Sst } from "@/paginas/sst/Sst";
import { Desempeno } from "@/paginas/desempeno/Desempeno";
import { DetalleEvaluacion } from "@/paginas/desempeno/DetalleEvaluacion";
import { MisEvaluaciones } from "@/paginas/desempeno/MisEvaluaciones";
import { Documentos } from "@/paginas/documentos/Documentos";
import { Encuestas } from "@/paginas/encuestas/Encuestas";
import { MisEncuestas } from "@/paginas/encuestas/MisEncuestas";
import { ResultadosEncuesta } from "@/paginas/encuestas/Resultados";
import { Formacion } from "@/paginas/formacion/Formacion";
import { MiFormacion, RegistrarAsistencia, VerificarCertificado } from "@/paginas/formacion/Participante";
import { DetalleSesion, ProyectarQr } from "@/paginas/formacion/Sesion";
import { MisFirmas } from "@/paginas/documentos/MisFirmas";
import { Horas } from "@/paginas/tiempos/Horas";
import { Incapacidades } from "@/paginas/tiempos/Incapacidades";
import { Novedades } from "@/paginas/tiempos/Novedades";
import { Prenomina } from "@/paginas/tiempos/Prenomina";

function Protegida({ children }: { children: ReactNode }) {
  const { me, cargando } = useSesion();
  const ubicacion = useLocation();
  if (cargando) return <Cargando texto="Verificando sesión…" />;
  if (!me) return <Navigate to="/login" replace state={{ desde: ubicacion.pathname }} />;
  if (me.debe_cambiar_password && ubicacion.pathname !== "/cambiar-password") {
    return <Navigate to="/cambiar-password" replace />;
  }
  return <>{children}</>;
}

function ConPermiso({ permiso, alcance, children }: { permiso: string; alcance?: Alcance; children: ReactNode }) {
  const { puede } = useSesion();
  if (!puede(permiso, alcance)) {
    return <p className="p-6 text-sm text-slate-600">No tiene permiso para ver esta sección.</p>;
  }
  return <>{children}</>;
}

export function Aplicacion() {
  return (
    <BrowserRouter>
      <ProveedorSesion>
        <ProveedorDialogos />
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/verificar" element={<VerificarCertificado />} />
          <Route path="/verificar/:codigo" element={<VerificarCertificado />} />
          <Route path="/verificar-laboral" element={<VerificarLaboral />} />
          <Route path="/empleos" element={<Empleos />} />
          <Route path="/empleos/:codigo" element={<Empleo />} />
          <Route path="/verificar-laboral/:codigo" element={<VerificarLaboral />} />
          <Route
            element={
              <Protegida>
                <ProveedorEmpresa>
                  <Plantilla />
                </ProveedorEmpresa>
              </Protegida>
            }
          >
            <Route index element={<Inicio />} />
            <Route path="cambiar-password" element={<CambiarPassword />} />
            <Route path="pendientes" element={<MisPendientes />} />
            <Route path="calendario" element={<ConPermiso permiso="novedades:leer" alcance="equipo"><Calendario /></ConPermiso>} />
            <Route path="colaboradores" element={<ConPermiso permiso="colaboradores:leer" alcance="equipo"><Colaboradores /></ConPermiso>} />
            <Route path="colaboradores/importar" element={<ConPermiso permiso="colaboradores:gestionar" alcance="empresa"><ImportarColaboradores /></ConPermiso>} />
            <Route path="directorio" element={<Directorio />} />
            <Route path="organigrama" element={<Organigrama />} />
            <Route path="reconocimientos" element={<ConPermiso permiso="cultura:participar"><Reconocimientos /></ConPermiso>} />
            <Route path="comunicados" element={<Comunicados />} />
            <Route path="uno-a-uno" element={<ConPermiso permiso="desempeno:evaluar"><UnoAUno /></ConPermiso>} />
            <Route path="retroalimentacion" element={<ConPermiso permiso="desempeno:evaluar"><Retroalimentacion /></ConPermiso>} />
            <Route path="planes-accion" element={<PlanesAccion />} />
            <Route path="colaboradores/:id" element={<ConPermiso permiso="colaboradores:leer"><DetalleColaborador /></ConPermiso>} />
            <Route path="contratos" element={<ConPermiso permiso="contratos:leer" alcance="equipo"><Contratos /></ConPermiso>} />
            <Route path="contratos/vencimientos" element={<ConPermiso permiso="contratos:leer" alcance="equipo"><Vencimientos /></ConPermiso>} />
            <Route path="contratos/plantillas" element={<ConPermiso permiso="contratos:gestionar" alcance="empresa"><Plantillas /></ConPermiso>} />
            <Route path="contratos/:id" element={<ConPermiso permiso="contratos:leer"><DetalleContrato /></ConPermiso>} />
            <Route path="novedades" element={<Novedades />} />
            <Route path="firmas" element={<MisFirmas />} />
            <Route path="mi-formacion" element={<MiFormacion />} />
            <Route path="mis-encuestas" element={<MisEncuestas />} />
            <Route path="encuestas" element={<ConPermiso permiso="encuestas:gestionar" alcance="empresa"><Encuestas /></ConPermiso>} />
            <Route path="encuestas/aplicaciones/:id" element={<ConPermiso permiso="encuesta_resultado:ver" alcance="empresa"><ResultadosEncuesta /></ConPermiso>} />
            <Route path="ciclo-vida" element={<ConPermiso permiso="ciclo_vida:gestionar" alcance="empresa"><CicloVida /></ConPermiso>} />
            <Route path="ciclo-vida/:id" element={<ConPermiso permiso="ciclo_vida:gestionar" alcance="empresa"><DetalleProceso /></ConPermiso>} />
            <Route path="paz-salvo" element={<ConPermiso permiso="paz_salvo:aprobar" alcance="equipo"><PazSalvoPendientes /></ConPermiso>} />
            <Route path="rotacion" element={<ConPermiso permiso="analitica:ver" alcance="empresa"><Rotacion /></ConPermiso>} />
            <Route path="sst" element={<ConPermiso permiso="sst:leer" alcance="empresa"><Sst /></ConPermiso>} />
            <Route path="desempeno" element={<ConPermiso permiso="desempeno:gestionar" alcance="empresa"><Desempeno /></ConPermiso>} />
            <Route path="desempeno/evaluaciones/:id" element={<ConPermiso permiso="desempeno:evaluar"><DetalleEvaluacion /></ConPermiso>} />
            <Route path="mis-evaluaciones" element={<ConPermiso permiso="desempeno:evaluar"><MisEvaluaciones /></ConPermiso>} />
            <Route path="bienestar" element={<ConPermiso permiso="bienestar:gestionar" alcance="empresa"><Bienestar /></ConPermiso>} />
            <Route path="comites" element={<ConPermiso permiso="comites:leer" alcance="empresa"><Comites /></ConPermiso>} />
            <Route path="convivencia" element={<ConPermiso permiso="convivencia_caso:gestionar" alcance="empresa"><Convivencia /></ConPermiso>} />
            <Route path="votaciones" element={<ConPermiso permiso="comites:votar"><Votaciones /></ConPermiso>} />
            <Route path="asistencia/:id" element={<RegistrarAsistencia />} />
            <Route path="formacion" element={<ConPermiso permiso="formacion:gestionar" alcance="empresa"><Formacion /></ConPermiso>} />
            <Route path="formacion/sesiones/:id" element={<ConPermiso permiso="formacion:gestionar" alcance="empresa"><DetalleSesion /></ConPermiso>} />
            <Route path="marcar" element={<ConPermiso permiso="asistencia:marcar"><Marcar /></ConPermiso>} />
            <Route path="jornadas" element={<ConPermiso permiso="novedades:leer" alcance="equipo"><Jornadas /></ConPermiso>} />
            <Route path="puntos-marcacion/:id/pantalla" element={<ConPermiso permiso="asistencia:gestionar" alcance="empresa"><PantallaPunto /></ConPermiso>} />
            <Route path="seleccion" element={<ConPermiso permiso="seleccion:evaluar"><Vacantes /></ConPermiso>} />
            <Route path="seleccion/vacantes/:id" element={<ConPermiso permiso="seleccion:evaluar"><DetalleVacante /></ConPermiso>} />
            <Route path="analitica" element={<ConPermiso permiso="analitica:ver" alcance="empresa"><TableroAnaliticaPagina /></ConPermiso>} />
            <Route path="formacion/sesiones/:id/qr" element={<ConPermiso permiso="formacion:gestionar" alcance="empresa"><ProyectarQr /></ConPermiso>} />
            <Route path="documentos" element={<ConPermiso permiso="colaboradores:gestionar" alcance="empresa"><Documentos /></ConPermiso>} />
            <Route path="incapacidades" element={<ConPermiso permiso="novedades:leer" alcance="equipo"><Incapacidades /></ConPermiso>} />
            <Route path="horas" element={<ConPermiso permiso="novedades:leer" alcance="equipo"><Horas /></ConPermiso>} />
            <Route path="prenomina" element={<ConPermiso permiso="prenomina:gestionar" alcance="empresa"><Prenomina /></ConPermiso>} />
            <Route path="organizacion" element={<ConPermiso permiso="colaboradores:gestionar" alcance="empresa"><Organizacion /></ConPermiso>} />
            <Route path="habeas-data" element={<ConPermiso permiso="colaboradores:gestionar" alcance="empresa"><HabeasData /></ConPermiso>} />
            <Route path="parametros" element={<ConPermiso permiso="parametros:leer"><Parametros /></ConPermiso>} />
            <Route path="usuarios" element={<ConPermiso permiso="usuarios:leer" alcance="empresa"><Usuarios /></ConPermiso>} />
            <Route path="auditoria" element={<ConPermiso permiso="auditoria:leer" alcance="empresa"><Auditoria /></ConPermiso>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </ProveedorSesion>
    </BrowserRouter>
  );
}
