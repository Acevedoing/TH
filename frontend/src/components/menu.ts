import {
  AlertRegular,
  ArrowSwapRegular,
  ArrowTrendingDownRegular,
  BalloonRegular,
  BriefcaseRegular,
  BuildingBankRegular,
  BuildingRegular,
  CalendarLtrRegular,
  CalendarWeekNumbersRegular,
  ClipboardCheckmarkRegular,
  ClipboardTaskRegular,
  ClockRegular,
  ContactCardRegular,
  DataBarVerticalRegular,
  DocumentRegular,
  DocumentSignatureRegular,
  DocumentTableRegular,
  DocumentTextRegular,
  FingerprintRegular,
  HatGraduationRegular,
  HeartPulseRegular,
  HistoryRegular,
  HomeRegular,
  LockClosedRegular,
  MailInboxRegular,
  MegaphoneRegular,
  OrganizationRegular,
  PeopleChatRegular,
  PeopleRegular,
  PeopleTeamRegular,
  PersonFeedbackRegular,
  PersonRegular,
  PollRegular,
  RibbonRegular,
  ScalesRegular,
  ShieldCheckmarkRegular,
  ShieldRegular,
  SignatureRegular,
  TargetArrowRegular,
  TimerRegular,
  VoteRegular,
  type FluentIcon,
} from "@fluentui/react-icons";
import type { Alcance } from "@/lib/tipos";

export interface ItemMenu {
  a: string;
  titulo: string;
  icono: FluentIcon;
  permiso?: [string, Alcance?];
  /** Solo para usuarios vinculados a un colaborador (autoservicio). */
  propio?: boolean;
}

export interface SeccionMenu {
  titulo: string;
  items: ItemMenu[];
}

export const SECCIONES: SeccionMenu[] = [
  { titulo: "", items: [{ a: "/", titulo: "Inicio", icono: HomeRegular }, { a: "/pendientes", titulo: "Mis pendientes", icono: MailInboxRegular }] },
  {
    titulo: "Mi espacio",
    items: [
      { a: "/mi-ficha", titulo: "Mi ficha", icono: PersonRegular, propio: true },
      { a: "/marcar", titulo: "Marcar asistencia", icono: FingerprintRegular, permiso: ["asistencia:marcar"], propio: true },
      { a: "/novedades", titulo: "Vacaciones y permisos", icono: CalendarLtrRegular, permiso: ["novedades:solicitar"] },
      { a: "/firmas", titulo: "Mis firmas", icono: SignatureRegular, propio: true },
      { a: "/mi-formacion", titulo: "Mi formación", icono: HatGraduationRegular, propio: true },
      { a: "/mis-evaluaciones", titulo: "Mis evaluaciones", icono: TargetArrowRegular, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/mis-encuestas", titulo: "Mis encuestas", icono: PollRegular, propio: true },
      { a: "/comunicados", titulo: "Comunicados", icono: MegaphoneRegular, permiso: ["cultura:participar"], propio: true },
      { a: "/retroalimentacion", titulo: "Retroalimentación", icono: PersonFeedbackRegular, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/uno-a-uno", titulo: "Conversaciones 1:1", icono: PeopleChatRegular, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/votaciones", titulo: "Votaciones", icono: VoteRegular, permiso: ["comites:votar"], propio: true },
    ],
  },
  {
    titulo: "Nuestra gente",
    items: [
      { a: "/directorio", titulo: "Directorio", icono: ContactCardRegular },
      { a: "/organigrama", titulo: "Organigrama", icono: OrganizationRegular },
      { a: "/reconocimientos", titulo: "Reconocimientos", icono: RibbonRegular, permiso: ["cultura:participar"] },
    ],
  },
  {
    titulo: "Personal",
    items: [
      { a: "/colaboradores", titulo: "Colaboradores", icono: PeopleRegular, permiso: ["colaboradores:leer", "equipo"] },
      { a: "/contratos", titulo: "Contratos", icono: DocumentSignatureRegular, permiso: ["contratos:leer", "equipo"] },
      { a: "/contratos/vencimientos", titulo: "Vencimientos", icono: AlertRegular, permiso: ["contratos:leer", "equipo"] },
      { a: "/contratos/plantillas", titulo: "Plantillas de contratos", icono: DocumentTextRegular, permiso: ["contratos:gestionar", "empresa"] },
      { a: "/documentos", titulo: "Documentos y firmas", icono: DocumentRegular, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/seleccion", titulo: "Selección", icono: BriefcaseRegular, permiso: ["seleccion:evaluar"] },
      { a: "/ciclo-vida", titulo: "Ingresos y retiros", icono: ArrowSwapRegular, permiso: ["ciclo_vida:gestionar", "empresa"] },
      { a: "/paz-salvo", titulo: "Paz y salvo", icono: ClipboardCheckmarkRegular, permiso: ["paz_salvo:aprobar", "equipo"] },
    ],
  },
  {
    titulo: "Tiempos",
    items: [
      { a: "/jornadas", titulo: "Asistencia", icono: TimerRegular, permiso: ["novedades:leer", "equipo"] },
      { a: "/calendario", titulo: "Calendario del equipo", icono: CalendarWeekNumbersRegular, permiso: ["novedades:leer", "equipo"] },
      { a: "/incapacidades", titulo: "Incapacidades", icono: HeartPulseRegular, permiso: ["novedades:leer", "equipo"] },
      { a: "/horas", titulo: "Horas extra y recargos", icono: ClockRegular, permiso: ["novedades:leer", "equipo"] },
      { a: "/prenomina", titulo: "Pre-nómina", icono: DocumentTableRegular, permiso: ["prenomina:gestionar", "empresa"] },
    ],
  },
  {
    titulo: "Desarrollo",
    items: [
      { a: "/formacion", titulo: "Formación", icono: HatGraduationRegular, permiso: ["formacion:gestionar", "empresa"] },
      { a: "/encuestas", titulo: "Encuestas y clima", icono: PollRegular, permiso: ["encuestas:gestionar", "empresa"] },
      { a: "/planes-accion", titulo: "Planes de acción", icono: ClipboardTaskRegular, permiso: ["encuesta_resultado:ver", "empresa"] },
      { a: "/comunicados", titulo: "Comunicados", icono: MegaphoneRegular, permiso: ["comunicados:gestionar", "empresa"] },
      { a: "/desempeno", titulo: "Desempeño", icono: TargetArrowRegular, permiso: ["desempeno:gestionar", "empresa"] },
      { a: "/bienestar", titulo: "Bienestar", icono: BalloonRegular, permiso: ["bienestar:gestionar", "empresa"] },
      { a: "/analitica", titulo: "Analítica de personas", icono: DataBarVerticalRegular, permiso: ["analitica:ver", "empresa"] },
      { a: "/rotacion", titulo: "Rotación y retención", icono: ArrowTrendingDownRegular, permiso: ["analitica:ver", "empresa"] },
    ],
  },
  {
    titulo: "SST",
    items: [
      { a: "/sst", titulo: "Seguridad y salud", icono: ShieldRegular, permiso: ["sst:leer", "empresa"] },
      { a: "/comites", titulo: "Comités", icono: PeopleTeamRegular, permiso: ["comites:leer", "empresa"] },
      { a: "/convivencia", titulo: "Casos de convivencia", icono: LockClosedRegular, permiso: ["convivencia_caso:gestionar", "empresa"] },
    ],
  },
  {
    titulo: "Configuración",
    items: [
      { a: "/organizacion", titulo: "Organización", icono: BuildingRegular, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/habeas-data", titulo: "Habeas data y entidades", icono: BuildingBankRegular, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/parametros", titulo: "Parámetros legales", icono: ScalesRegular, permiso: ["parametros:leer"] },
      { a: "/usuarios", titulo: "Usuarios y roles", icono: ShieldCheckmarkRegular, permiso: ["usuarios:leer", "empresa"] },
      { a: "/auditoria", titulo: "Auditoría", icono: HistoryRegular, permiso: ["auditoria:leer", "empresa"] },
    ],
  },
];
