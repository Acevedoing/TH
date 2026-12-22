import { lazy, Suspense, type ComponentType, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ProveedorDialogos } from "@/components/Dialogos";
import { PantallaInicial } from "@/components/Marca";
import { ProveedorEmpresa } from "@/lib/empresa";
import { ProveedorSesion, useSesion } from "@/lib/sesion";
import type { Alcance } from "@/lib/tipos";

/** Cada pantalla se descarga la primera vez que se abre. */
function perezosa<N extends string>(cargar: () => Promise<Record<N, ComponentType>>, nombre: N) {
  return lazy(async () => ({ default: (await cargar())[nombre] }));
}

// El marco (menú, búsqueda, avisos) no se descarga en el ingreso ni en las páginas públicas. En las demás
// se pide de una vez, sin esperar a que se confirme la sesión.
const cargarPlantilla = () => import("@/components/Plantilla");
const Plantilla = perezosa(cargarPlantilla, "Plantilla");
if (!/^\/(login|empleos|verificar)/.test(window.location.pathname)) cargarPlantilla().catch(() => undefined);

const Login = perezosa(() => import("@/paginas/Login"), "Login");
const Auditoria = perezosa(() => import("@/paginas/Auditoria"), "Auditoria");
const CambiarPassword = perezosa(() => import("@/paginas/CambiarPassword"), "CambiarPassword");
const Bienestar = perezosa(() => import("@/paginas/bienestar/Bienestar"), "Bienestar");
const Comites = perezosa(() => import("@/paginas/comites/Comites"), "Comites");
const Votaciones = perezosa(() => import("@/paginas/comites/Comites"), "Votaciones");
const Convivencia = perezosa(() => import("@/paginas/comites/Convivencia"), "Convivencia");
const CicloVida = perezosa(() => import("@/paginas/ciclo_vida/CicloVida"), "CicloVida");
const DetalleProceso = perezosa(() => import("@/paginas/ciclo_vida/DetalleProceso"), "DetalleProceso");
const PazSalvoPendientes = perezosa(() => import("@/paginas/ciclo_vida/PazSalvoPendientes"), "PazSalvoPendientes");
const Rotacion = perezosa(() => import("@/paginas/ciclo_vida/Rotacion"), "Rotacion");
const DetalleColaborador = perezosa(() => import("@/paginas/colaboradores/DetalleColaborador"), "DetalleColaborador");
const Colaboradores = perezosa(() => import("@/paginas/colaboradores/Colaboradores"), "Colaboradores");
const ImportarColaboradores = perezosa(() => import("@/paginas/colaboradores/Importar"), "ImportarColaboradores");
const Directorio = perezosa(() => import("@/paginas/personas/Personas"), "Directorio");
const Organigrama = perezosa(() => import("@/paginas/personas/Personas"), "Organigrama");
const Comunicados = perezosa(() => import("@/paginas/cultura/Comunicados"), "Comunicados");
const Reconocimientos = perezosa(() => import("@/paginas/cultura/Reconocimientos"), "Reconocimientos");
const Retroalimentacion = perezosa(() => import("@/paginas/desempeno/Continuo"), "Retroalimentacion");
const UnoAUno = perezosa(() => import("@/paginas/desempeno/Continuo"), "UnoAUno");
const PlanesAccion = perezosa(() => import("@/paginas/encuestas/Planes"), "PlanesAccion");
const Jornadas = perezosa(() => import("@/paginas/tiempos/Asistencia"), "Jornadas");
const Marcar = perezosa(() => import("@/paginas/tiempos/Asistencia"), "Marcar");
const PantallaPunto = perezosa(() => import("@/paginas/tiempos/Asistencia"), "PantallaPunto");
const TableroAnaliticaPagina = perezosa(() => import("@/paginas/analitica/Tablero"), "TableroAnaliticaPagina");
const Empleo = perezosa(() => import("@/paginas/seleccion/Portal"), "Empleo");
const Empleos = perezosa(() => import("@/paginas/seleccion/Portal"), "Empleos");
const DetalleVacante = perezosa(() => import("@/paginas/seleccion/Seleccion"), "DetalleVacante");
const Vacantes = perezosa(() => import("@/paginas/seleccion/Seleccion"), "Vacantes");
const Contratos = perezosa(() => import("@/paginas/contratos/Contratos"), "Contratos");
const DetalleContrato = perezosa(() => import("@/paginas/contratos/DetalleContrato"), "DetalleContrato");
const Plantillas = perezosa(() => import("@/paginas/contratos/Plantillas"), "Plantillas");
const Vencimientos = perezosa(() => import("@/paginas/contratos/Vencimientos"), "Vencimientos");
const HabeasData = perezosa(() => import("@/paginas/HabeasData"), "HabeasData");
const Inicio = perezosa(() => import("@/paginas/Inicio"), "Inicio");
const MisPendientes = perezosa(() => import("@/paginas/Inicio"), "MisPendientes");
const VerificarLaboral = perezosa(() => import("@/paginas/colaboradores/CertificadoLaboral"), "VerificarLaboral");
const Calendario = perezosa(() => import("@/paginas/tiempos/Calendario"), "Calendario");
const Organizacion = perezosa(() => import("@/paginas/Organizacion"), "Organizacion");
const Parametros = perezosa(() => import("@/paginas/Parametros"), "Parametros");
const Usuarios = perezosa(() => import("@/paginas/Usuarios"), "Usuarios");
const Sst = perezosa(() => import("@/paginas/sst/Sst"), "Sst");
const Desempeno = perezosa(() => import("@/paginas/desempeno/Desempeno"), "Desempeno");
const DetalleEvaluacion = perezosa(() => import("@/paginas/desempeno/DetalleEvaluacion"), "DetalleEvaluacion");
const MisEvaluaciones = perezosa(() => import("@/paginas/desempeno/MisEvaluaciones"), "MisEvaluaciones");
const Documentos = perezosa(() => import("@/paginas/documentos/Documentos"), "Documentos");
const Encuestas = perezosa(() => import("@/paginas/encuestas/Encuestas"), "Encuestas");
const MisEncuestas = perezosa(() => import("@/paginas/encuestas/MisEncuestas"), "MisEncuestas");
const ResultadosEncuesta = perezosa(() => import("@/paginas/encuestas/Resultados"), "ResultadosEncuesta");
const Formacion = perezosa(() => import("@/paginas/formacion/Formacion"), "Formacion");
const MiFormacion = perezosa(() => import("@/paginas/formacion/Participante"), "MiFormacion");
const RegistrarAsistencia = perezosa(() => import("@/paginas/formacion/Participante"), "RegistrarAsistencia");
const VerificarCertificado = perezosa(() => import("@/paginas/formacion/Participante"), "VerificarCertificado");
const DetalleSesion = perezosa(() => import("@/paginas/formacion/Sesion"), "DetalleSesion");
const ProyectarQr = perezosa(() => import("@/paginas/formacion/Sesion"), "ProyectarQr");
const MisFirmas = perezosa(() => import("@/paginas/documentos/MisFirmas"), "MisFirmas");
const Horas = perezosa(() => import("@/paginas/tiempos/Horas"), "Horas");
const Incapacidades = perezosa(() => import("@/paginas/tiempos/Incapacidades"), "Incapacidades");
const Novedades = perezosa(() => import("@/paginas/tiempos/Novedades"), "Novedades");
const Prenomina = perezosa(() => import("@/paginas/tiempos/Prenomina"), "Prenomina");

function Protegida({ children }: { children: ReactNode }) {
  const { me, cargando } = useSesion();
  const ubicacion = useLocation();
  if (cargando) return <PantallaInicial />;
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
        <Suspense fallback={<PantallaInicial />}>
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
        </Suspense>
      </ProveedorSesion>
    </BrowserRouter>
  );
}
