import {
  ArrowLeftRight,
  BellRing,
  ClipboardCheck,
  Target,
  TrendingDown,
  CalendarDays,
  CalendarRange,
  Inbox,
  Clock,
  FileSpreadsheet,
  FileText,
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
import { NavLink, Outlet, useNavigate } from "react-router-dom";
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
}

const SECCIONES: { titulo: string; items: Item[] }[] = [
  { titulo: "", items: [{ a: "/", titulo: "Inicio", icono: Home }, { a: "/pendientes", titulo: "Mis pendientes", icono: Inbox }] },
  {
    titulo: "Personal",
    items: [
      { a: "/colaboradores", titulo: "Colaboradores", icono: Users, permiso: ["colaboradores:leer", "equipo"] },
      { a: "/contratos", titulo: "Contratos", icono: FileSignature, permiso: ["contratos:leer", "equipo"] },
      { a: "/contratos/vencimientos", titulo: "Vencimientos", icono: BellRing, permiso: ["contratos:leer", "equipo"] },
      { a: "/documentos", titulo: "Documentos y firmas", icono: FileText, permiso: ["colaboradores:gestionar", "empresa"] },
      { a: "/ciclo-vida", titulo: "Ingresos y retiros", icono: ArrowLeftRight, permiso: ["ciclo_vida:gestionar", "empresa"] },
      { a: "/paz-salvo", titulo: "Paz y salvo", icono: ClipboardCheck, permiso: ["paz_salvo:aprobar", "equipo"] },
    ],
  },
  {
    titulo: "Tiempos",
    items: [
      { a: "/novedades", titulo: "Vacaciones y permisos", icono: CalendarDays, permiso: ["novedades:solicitar"] },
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
      { a: "/desempeno", titulo: "Desempeño", icono: Target, permiso: ["desempeno:gestionar", "empresa"] },
      { a: "/bienestar", titulo: "Bienestar", icono: PartyPopper, permiso: ["bienestar:gestionar", "empresa"] },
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

export function Plantilla() {
  const { me, puede, cerrar } = useSesion();
  const { empresas, empresa, seleccionar } = useEmpresa();
  const navegar = useNavigate();
  const [menuAbierto, setMenuAbierto] = useState(false);

  const secciones = SECCIONES.map((s) => ({
    ...s,
    items: s.items.filter((i) => !i.permiso || puede(i.permiso[0], i.permiso[1])),
  })).filter((s) => s.items.length);

  const salir = async () => {
    await cerrar();
    navegar("/login");
  };

  return (
    <div className="flex min-h-screen">
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-30 flex w-60 flex-col border-r border-slate-200 bg-white transition-transform md:static md:translate-x-0",
          menuAbierto ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-14 items-center gap-2 border-b border-slate-200 px-4">
          <div className="grid size-8 place-items-center rounded-md bg-marca-700 text-sm font-bold text-white">TH</div>
          <span className="font-semibold">Talento Humano</span>
        </div>
        <nav className="flex-1 overflow-y-auto p-3">
          {secciones.map((s) => (
            <div key={s.titulo} className="mb-4">
              {s.titulo && <p className="mb-1 px-2 text-xs font-semibold uppercase tracking-wide text-slate-400">{s.titulo}</p>}
              {s.items.map((i) => (
                <NavLink
                  key={i.a}
                  to={i.a}
                  end={i.a === "/" || i.a === "/contratos"}
                  onClick={() => setMenuAbierto(false)}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100",
                      isActive && "bg-marca-50 font-medium text-marca-800",
                    )
                  }
                >
                  <i.icono className="size-4" />
                  {i.titulo}
                </NavLink>
              ))}
            </div>
          ))}
          {me?.colaborador_id && (
            <NavLink
              to="/firmas"
              className={({ isActive }) =>
                cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800")
              }
            >
              <PenLine className="size-4" /> Mis firmas
            </NavLink>
          )}
          {me?.colaborador_id && (
            <NavLink
              to="/mi-formacion"
              className={({ isActive }) =>
                cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800")
              }
            >
              <GraduationCap className="size-4" /> Mi formación
            </NavLink>
          )}
          {me?.colaborador_id && puede("comites:votar") && (
            <NavLink
              to="/votaciones"
              className={({ isActive }) =>
                cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800")
              }
            >
              <Vote className="size-4" /> Votaciones
            </NavLink>
          )}
          {me?.colaborador_id && puede("desempeno:evaluar") && (
            <NavLink
              to="/mis-evaluaciones"
              className={({ isActive }) =>
                cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800")
              }
            >
              <Target className="size-4" /> Mis evaluaciones
            </NavLink>
          )}
          {me?.colaborador_id && (
            <NavLink
              to="/mis-encuestas"
              className={({ isActive }) =>
                cn("flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100", isActive && "bg-marca-50 font-medium text-marca-800")
              }
            >
              <MessageSquareHeart className="size-4" /> Mis encuestas
            </NavLink>
          )}
          {me?.colaborador_id && (
            <NavLink
              to={`/colaboradores/${me.colaborador_id}`}
              className="flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
            >
              <UserRound className="size-4" /> Mi expediente
            </NavLink>
          )}
        </nav>
      </aside>
      {menuAbierto && <div className="fixed inset-0 z-20 bg-slate-900/30 md:hidden" onClick={() => setMenuAbierto(false)} />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-3 border-b border-slate-200 bg-white px-4">
          <button className="rounded p-1.5 hover:bg-slate-100 md:hidden" onClick={() => setMenuAbierto(true)} aria-label="Abrir menú">
            <Menu className="size-5" />
          </button>
          {empresas.length > 0 && (
            <select
              value={empresa?.id ?? ""}
              onChange={(e) => seleccionar(e.target.value)}
              className="h-8 max-w-[16rem] truncate rounded-md border border-slate-300 bg-white px-2 text-sm"
              aria-label="Empresa activa"
            >
              {empresas.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.razon_social}
                </option>
              ))}
            </select>
          )}
          <div className="ml-auto flex items-center gap-1">
            <span className="mr-2 hidden text-right text-xs leading-tight sm:block">
              <span className="block font-medium text-slate-800">{me?.nombre}</span>
              <span className="text-slate-500">{me?.roles.join(", ")}</span>
            </span>
            <CampanaNotificaciones />
            <NavLink to="/cambiar-password" className="rounded p-2 text-slate-600 hover:bg-slate-100" title="Cambiar contraseña">
              <KeyRound className="size-4" />
            </NavLink>
            <button onClick={salir} className="rounded p-2 text-slate-600 hover:bg-slate-100" title="Cerrar sesión">
              <LogOut className="size-4" />
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
