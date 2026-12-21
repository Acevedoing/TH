"""Registro de todos los modelos ORM (Alembic y BaseDatos.configurar lo importan)."""

from app.core.audit import AccesoSensible, Cambio  # noqa: F401
from app.modules.bienestar.models import (  # noqa: F401
    ActividadBienestar,
    AsistenciaBienestar,
    Beneficio,
    BeneficioOtorgado,
    PlanBienestar,
)
from app.modules.ciclo_vida.models import (  # noqa: F401
    AccesoSistema,
    ActivoAsignado,
    PazSalvo,
    PlantillaChecklist,
    PlantillaTarea,
    Proceso,
    ProcesoTarea,
)
from app.modules.comites.models import (  # noqa: F401
    Candidato,
    CasoConvivencia,
    Comite,
    Compromiso,
    Eleccion,
    Miembro,
    Reunion,
    Votante,
)
from app.modules.contratos.models import Contrato, Otrosi, Prorroga, Terminacion  # noqa: F401
from app.modules.cultura.models import (  # noqa: F401
    Aplauso,
    Comunicado,
    LecturaComunicado,
    Reconocimiento,
    ValorEmpresa,
)
from app.modules.desempeno.models import (  # noqa: F401
    AcuerdoUnoAUno,
    Brecha,
    Calificacion,
    Ciclo,
    Competencia,
    CompetenciaCargo,
    Evaluacion,
    EvaluacionEvaluador,
    Feedback,
    Objetivo,
    ReunionUnoAUno,
    SolicitudFeedback,
)
from app.modules.documentos.models import (  # noqa: F401
    Archivo,
    DocumentoGenerado,
    PlantillaDocumento,
    SolicitudFirma,
    TipoDocumento,
)
from app.modules.encuestas.models import (  # noqa: F401
    Aplicacion,
    Encuesta,
    ItemRespuestaAnonima,
    Participacion,
    RespuestaAnonima,
    RespuestaIdentificada,
    RespuestaPendiente,
)
from app.modules.formacion.models import (  # noqa: F401
    Asistencia,
    Certificado,
    Convocatoria,
    Curso,
    IntentoEvaluacion,
    RequisitoFormacion,
    Sesion,
)
from app.modules.notificaciones.models import EjecucionAlertas, Notificacion  # noqa: F401
from app.modules.organizacion.models import Area, Cargo, CentroCosto, Empresa, Sede  # noqa: F401
from app.modules.parametros.models import Festivo, ParametroLegal, Smlmv  # noqa: F401
from app.modules.personal.expediente_models import (  # noqa: F401
    Antecedente,
    CertificadoLaboral,
    ContactoEmergencia,
    ExperienciaLaboral,
    Familiar,
    FormacionAcademica,
)
from app.modules.personal.models import (  # noqa: F401
    Afiliacion,
    AutorizacionDatos,
    Colaborador,
    ColaboradorSensible,
    EntidadSS,
    PoliticaDatosVersion,
)
from app.modules.seguridad.models import Permiso, RefreshToken, Rol, Usuario, UsuarioRol  # noqa: F401
from app.modules.seleccion.models import Candidato as CandidatoEmpleo  # noqa: F401
from app.modules.seleccion.models import NotaPostulacion, Postulacion, Vacante  # noqa: F401
from app.modules.sst.models import (  # noqa: F401
    ActividadIntervencion,
    Elemento,
    ElementoCargo,
    EntregaElemento,
    OrdenExamen,
    PsicosocialAplicacion,
    PsicosocialResultado,
    RestriccionMedica,
    ResultadoExamen,
)
from app.modules.tiempos.models import (  # noqa: F401
    Incapacidad,
    JornadaAprobada,
    Marcacion,
    PrenominaCorte,
    PrenominaItem,
    PuntoMarcacion,
    RegistroHoras,
    SolicitudNovedad,
    TipoNovedad,
)
