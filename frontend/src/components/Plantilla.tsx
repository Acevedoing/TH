import {
  ArrowLeftRight,
  BellRing,
  Award,
  BarChart3,
  BriefcaseBusiness,
  ChevronDown,
  Fingerprint,
  Timer,
  ClipboardList,
  Megaphone,
  MessagesSquare,
  Repeat2,
  Contact,
  Network,
  ClipboardCheck,
  Target,
  TrendingDown,
  CalendarDays,
  CalendarRange,
  Inbox,
  Clock,
  FileSpreadsheet,
  FileText,
  FileType2,
  GraduationCap,
  HardHat,
  Lock,
  PartyPopper,
  UsersRound,
  Vote,
  MessageSquareHeart,
  PenLine,
  HeartPulse,
  Building2,
  FileSignature,
  History,
  Home,
  KeyRound,
  Landmark,
  LogOut,
  Menu,
  Scale,
  ShieldCheck,
  UserRound,
  Users,
} from "lucide-react";
import { useState, type ComponentType } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { BusquedaGlobal } from "@/components/Busqueda";
import { CampanaNotificaciones } from "@/components/Notificaciones";
import { useEmpresa } from "@/lib/empresa";
import { cn } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";
import type { Alcance } from "@/lib/tipos";

interface Item {
  a: string;
  titulo: string;
  icono: ComponentType<{ className?: string }>;
  permiso?: [string, Alcance?];
  /** Solo para usuarios vinculados a un colaborador (autoservicio). */
  propio?: boolean;
}

const SECCIONES: { titulo: string; items: Item[] }[] = [
  { titulo: "", items: [{ a: "/", titulo: "Inicio", icono: Home }, { a: "/pendientes", titulo: "Mis pendientes", icono: Inbox }] },
  {
    titulo: "Mi espacio",
    items: [
      { a: "/mi-ficha", titulo: "Mi ficha", icono: UserRound, propio: true },
      { a: "/marcar", titulo: "Marcar asistencia", icono: Fingerprint, permiso: ["asistencia:marcar"], propio: true },
      { a: "/novedades", titulo: "Vacaciones y permisos", icono: CalendarDays, permiso: ["novedades:solicitar"] },
      { a: "/firmas", titulo: "Mis firmas", icono: PenLine, propio: true },
      { a: "/mi-formacion", titulo: "Mi formación", icono: GraduationCap, propio: true },
      { a: "/mis-evaluaciones", titulo: "Mis evaluaciones", icono: Target, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/mis-encuestas", titulo: "Mis encuestas", icono: MessageSquareHeart, propio: true },
      { a: "/comunicados", titulo: "Comunicados", icono: Megaphone, permiso: ["cultura:participar"], propio: true },
      { a: "/retroalimentacion", titulo: "Retroalimentación", icono: MessagesSquare, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/uno-a-uno", titulo: "Conversaciones 1:1", icono: Repeat2, permiso: ["desempeno:evaluar"], propio: true },
      { a: "/votaciones", titulo: "Votaciones", icono: Vote, permiso: ["comites:votar"], propio: true },
    ],
  },
  {
    titulo: "Nuestra gente",
    items: [
      { a: "/directorio", titulo: "Directorio", icono: Contact },
      { a: "/organigrama", titulo: "Organigrama", icono: Network },
      { a: "/reconocimientos", titulo: "Reconocimientos", icono: Award, permiso: ["cultura:participar"] },
    ],
  },
  {
    titulo: "Personal",
    items: [
      { a: "/colaboradores", titulo: "Colaboradores", icono: Users, permiso: ["colaboradores:leer", "equipo"] },
      { a: "/contratos", titulo: "Contratos", icono: FileSignature, permiso: ["contratos:leer", "equipo"] },
      { a: "/contratos/vencimientos", titulo: "Vencimientos", icono: BellRing, permiso: ["contratos:leer", "equipo"] },
      { a: "/contratos/plantillas", titulo: "Plantillas de contratos", icono: FileType2, permiso: ["contratos:gestionar", "empresa"] },
      { a: "/documentos", titulo: "Documentos y firmas", icono: FileText, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/seleccion", titulo: "Selección", icono: BriefcaseBusiness, permiso: ["seleccion:evaluar"] },
      { a: "/ciclo-vida", titulo: "Ingresos y retiros", icono: ArrowLeftRight, permiso: ["ciclo_vida:gestionar", "empresa"] },
      { a: "/paz-salvo", titulo: "Paz y salvo", icono: ClipboardCheck, permiso: ["paz_salvo:aprobar", "equipo"] },
    ],
  },
  {
    titulo: "Tiempos",
    items: [
      { a: "/jornadas", titulo: "Asistencia", icono: Timer, permiso: ["novedades:leer", "equipo"] },
      { a: "/calendario", titulo: "Calendario del equipo", icono: CalendarRange, permiso: ["novedades:leer", "equipo"] },
      { a: "/incapacidades", titulo: "Incapacidades", icono: HeartPulse, permiso: ["novedades:leer", "equipo"] },
      { a: "/horas", titulo: "Horas extra y recargos", icono: Clock, permiso: ["novedades:leer", "equipo"] },
      { a: "/prenomina", titulo: "Pre-nómina", icono: FileSpreadsheet, permiso: ["prenomina:gestionar", "empresa"] },
    ],
  },
  {
    titulo: "Desarrollo",
    items: [
      { a: "/formacion", titulo: "Formación", icono: GraduationCap, permiso: ["formacion:gestionar", "empresa"] },
      { a: "/encuestas", titulo: "Encuestas y clima", icono: MessageSquareHeart, permiso: ["encuestas:gestionar", "empresa"] },
      { a: "/planes-accion", titulo: "Planes de acción", icono: ClipboardList, permiso: ["encuesta_resultado:ver", "empresa"] },
      { a: "/comunicados", titulo: "Comunicados", icono: Megaphone, permiso: ["comunicados:gestionar", "empresa"] },
      { a: "/desempeno", titulo: "Desempeño", icono: Target, permiso: ["desempeno:gestionar", "empresa"] },
      { a: "/bienestar", titulo: "Bienestar", icono: PartyPopper, permiso: ["bienestar:gestionar", "empresa"] },
      { a: "/analitica", titulo: "Analítica de personas", icono: BarChart3, permiso: ["analitica:ver", "empresa"] },
      { a: "/rotacion", titulo: "Rotación y retención", icono: TrendingDown, permiso: ["analitica:ver", "empresa"] },
    ],
  },
  {
    titulo: "SST",
    items: [
      { a: "/sst", titulo: "Seguridad y salud", icono: HardHat, permiso: ["sst:leer", "empresa"] },
      { a: "/comites", titulo: "Comités", icono: UsersRound, permiso: ["comites:leer", "empresa"] },
      { a: "/convivencia", titulo: "Casos de convivencia", icono: Lock, permiso: ["convivencia_caso:gestionar", "empresa"] },
    ],
  },
  {
    titulo: "Configuración",
    items: [
      { a: "/organizacion", titulo: "Organización", icono: Building2, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/habeas-data", titulo: "Habeas data y entidades", icono: Landmark, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/parametros", titulo: "Parámetros legales", icono: Scale, permiso: ["parametros:leer"] },
      { a: "/usuarios", titulo: "Usuarios y roles", icono: ShieldCheck, permiso: ["usuarios:leer", "empresa"] },
      { a: "/auditoria", titulo: "Auditoría", icono: History, permiso: ["auditoria:leer", "empresa"] },
    ],
  },
];

const CERRADAS = "th.menu.cerradas";

function leerCerradas(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(CERRADAS) ?? "[]") as string[]);
  } catch {
    return new Set();
  }
}

const claseEnlace = ({ isActive }: { isActive: boolean }) =>
  cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800");

export function Plantilla() {
  const { me, puede, cerrar } = useSesion();
  const { empresas, empresa, seleccionar } = useEmpresa();
  const navegar = useNavigate();
  const { pathname } = useLocation();
  const [menuAbierto, setMenuAbierto] = useState(false);
  const [cerradas, setCerradas] = useState(leerCerradas);

  const ficha = me?.colaborador_id ? `/colaboradores/${me.colaborador_id}` : null;
  const destino = (a: string) => (a === "/mi-ficha" && ficha ? ficha : a);
  const directorio = !!me?.colaborador_id || puede("colaboradores:leer", "empresa");
  const secciones = SECCIONES.map((s) => ({
    ...s,
    items: s.items.filter(
      (i) =>
        (!i.propio || !!me?.colaborador_id) &&
        (!i.permiso || puede(i.permiso[0], i.permiso[1])) &&
        (s.titulo !== "Nuestra gente" || directorio),
    ),
  })).filter((s) => s.items.length);
  const activa = (s: (typeof secciones)[number]) => s.items.some((i) => destino(i.a) !== "/" && pathname.startsWith(destino(i.a)));

  const alternar = (titulo: string) => {
    const nuevas = new Set(cerradas);
    if (nuevas.has(titulo)) nuevas.delete(titulo);
    else nuevas.add(titulo);
    setCerradas(nuevas);
    try {
      localStorage.setItem(CERRADAS, JSON.stringify([...nuevas]));
    } catch {
      /* preferencia opcional */
    }
  };

  const salir = async () => {
    await cerrar();
    navegar("/login");
  };

  const paginas = [
    ...secciones.flatMap((s) => s.items.map((i) => ({ a: destino(i.a), titulo: i.titulo, seccion: s.titulo || "General", icono: i.icono }))),
    { a: "/cambiar-password", titulo: "Cambiar contraseña", seccion: "Mi cuenta", icono: KeyRound },
  ];
  const barraMovil = [
    { a: "/", titulo: "Inicio", icono: Home },
    { a: "/pendientes", titulo: "Pendientes", icono: Inbox },
    ...(puede("novedades:solicitar") ? [{ a: "/novedades", titulo: "Solicitar", icono: CalendarDays }] : []),
    ...(me?.colaborador_id && puede("asistencia:marcar") ? [{ a: "/marcar", titulo: "Marcar", icono: Fingerprint }] : directorio ? [{ a: "/directorio", titulo: "Personas", icono: Contact }] : []),
    ...(ficha ? [{ a: ficha, titulo: "Mi ficha", icono: UserRound }] : []),
  ];

  return (
    <div className="flex min-h-screen">
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-30 flex w-60 flex-col border-r border-slate-200 bg-white transition-transform md:sticky md:top-0 md:h-screen md:translate-x-0",
          menuAbierto ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-14 items-center gap-2 border-b border-slate-200 px-4">
          <div className="grid size-8 place-items-center rounded-md bg-marca-700 text-sm font-bold text-white">TH</div>
          <span className="font-semibold">Talento Humano</span>
        </div>
        <nav className="flex-1 overflow-y-auto p-3" aria-label="Menú principal">
          {secciones.map((s) => {
            const abierta = !s.titulo || !cerradas.has(s.titulo) || activa(s);
            return (
              <div key={s.titulo} className="mb-3">
                {s.titulo && (
                  <button
                    onClick={() => alternar(s.titulo)}
                    aria-expanded={abierta}
                    className="mb-1 flex w-full items-center justify-between rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-slate-400 hover:text-slate-600"
                  >
                    {s.titulo}
                    <ChevronDown className={cn("size-3.5 transition-transform", !abierta && "-rotate-90")} />
                  </button>
                )}
                {abierta &&
                  s.items.map((i) => (
                    <NavLink key={i.a} to={destino(i.a)} end={i.a === "/" || i.a === "/contratos" || i.a === "/colaboradores"} onClick={() => setMenuAbierto(false)} className={claseEnlace}>
                      <i.icono className="size-4" />
                      {i.titulo}
                    </NavLink>
                  ))}
              </div>
            );
          })}
        </nav>
      </aside>
      {menuAbierto && <div className="fixed inset-0 z-20 bg-slate-900/30 md:hidden" onClick={() => setMenuAbierto(false)} />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-14 items-center gap-2 border-b border-slate-200 bg-white px-4">
          <button className="rounded p-1.5 hover:bg-slate-100 md:hidden" onClick={() => setMenuAbierto(true)} aria-label="Abrir menú">
            <Menu className="size-5" />
          </button>
          {empresas.length > 0 && (
            <select
              value={empresa?.id ?? ""}
              onChange={(e) => seleccionar(e.target.value)}
              className="h-8 min-w-0 max-w-[9rem] truncate rounded-md border border-slate-300 bg-white px-2 text-sm sm:max-w-[16rem]"
              aria-label="Empresa activa"
            >
              {empresas.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.razon_social}
                </option>
              ))}
            </select>
          )}
          <BusquedaGlobal paginas={paginas} />
          <div className="ml-auto flex shrink-0 items-center gap-1">
            <span className="mr-2 hidden text-right text-xs leading-tight lg:block">
              <span className="block font-medium text-slate-800">{me?.nombre}</span>
              <span className="text-slate-500">{me?.roles.join(", ")}</span>
            </span>
            <CampanaNotificaciones />
            <NavLink to="/cambiar-password" className="hidden rounded p-2 text-slate-600 hover:bg-slate-100 sm:block" title="Cambiar contraseña" aria-label="Cambiar contraseña">
              <KeyRound className="size-4" />
            </NavLink>
            <button onClick={salir} className="rounded p-2 text-slate-600 hover:bg-slate-100" title="Cerrar sesión" aria-label="Cerrar sesión">
              <LogOut className="size-4" />
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 pb-24 md:p-6">
          <Outlet />
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] md:hidden" aria-label="Accesos rápidos">
        {barraMovil.map((i) => (
          <NavLink
            key={i.a}
            to={i.a}
            end={i.a === "/"}
            className={({ isActive }) => cn("flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] text-slate-500", isActive && "font-medium text-marca-700")}
          >
            <i.icono className="size-5" />
            {i.titulo}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
