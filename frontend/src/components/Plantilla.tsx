import {
  Avatar,
  Button,
  Divider,
  makeStyles,
  Menu,
  MenuItem,
  MenuList,
  MenuPopover,
  MenuTrigger,
  mergeClasses,
  NavDrawer,
  NavDrawerBody,
  NavDrawerHeader,
  NavItem,
  Persona,
  Select,
  Text,
  tokens,
  Tooltip,
} from "@fluentui/react-components";
import {
  CalendarLtrRegular,
  ChevronDownRegular,
  ContactCardRegular,
  DismissRegular,
  FingerprintRegular,
  HomeRegular,
  KeyRegular,
  MailInboxRegular,
  MoreHorizontalRegular,
  NavigationRegular,
  SignOutRegular,
  type FluentIcon,
} from "@fluentui/react-icons";
import { letras } from "@/components/Iniciales";
import { Suspense, useEffect, useRef, useState, type MouseEvent } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { BusquedaGlobal } from "@/components/Busqueda";
import { Isotipo, LogoEccosis } from "@/components/Marca";
import { SECCIONES, type SeccionMenu } from "@/components/menu";
import { CampanaNotificaciones } from "@/components/Notificaciones";
import { Cargando } from "@/components/ui";
import { useEmpresa } from "@/lib/empresa";
import { useSesion } from "@/lib/sesion";

const CERRADAS = "th.menu.cerradas";
const PLEGADO = "th.menu.plegado";

function leer<T>(clave: string, defecto: T): T {
  try {
    return (JSON.parse(localStorage.getItem(clave) ?? "null") as T | null) ?? defecto;
  } catch {
    return defecto;
  }
}

function guardar(clave: string, valor: unknown) {
  try {
    localStorage.setItem(clave, JSON.stringify(valor));
  } catch {
    /* preferencia opcional */
  }
}

const useEstilos = makeStyles({
  cajon: { height: "100%", width: "240px", minWidth: "240px", backgroundColor: tokens.colorNeutralBackground4 },
  cajonPlegado: { width: "56px", minWidth: "56px" },
  cuerpo: { paddingTop: "8px", paddingBottom: "16px" },
  cuerpoPlegado: { paddingLeft: "8px", paddingRight: "8px" },
  item: { alignItems: "center", columnGap: "10px", minHeight: "32px" },
  itemPlegado: { minHeight: "36px" },
  iconoItem: { display: "flex", alignItems: "center", width: "20px", height: "20px", fontSize: "20px" },
  itemTactil: { minHeight: "44px" },
  seccion: {
    width: "100%",
    justifyContent: "space-between",
    marginTop: "8px",
    paddingLeft: "10px",
    paddingRight: "8px",
    color: tokens.colorNeutralForeground3,
    fontSize: tokens.fontSizeBase200,
    fontWeight: tokens.fontWeightSemibold,
  },
  flecha: { transitionProperty: "transform", transitionDuration: tokens.durationFast },
  flechaCerrada: { transform: "rotate(-90deg)" },
  separador: { marginTop: "6px", marginBottom: "6px", flexGrow: 0 },
  tactil: { minWidth: "44px", minHeight: "44px" },
  empresa: { maxWidth: "240px" },
  mas: { width: "min(320px, 88vw)", maxWidth: "none", backgroundColor: tokens.colorNeutralBackground4 },
  barra: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    rowGap: "2px",
    flexGrow: 1,
    flexBasis: 0,
    minWidth: "44px",
    minHeight: "56px",
    padding: "0",
    border: "none",
    backgroundColor: "transparent",
    color: tokens.colorNeutralForeground3,
    fontFamily: tokens.fontFamilyBase,
    fontSize: "11px",
    lineHeight: "14px",
    textDecorationLine: "none",
    cursor: "pointer",
  },
  barraActiva: { color: tokens.colorBrandForeground1, fontWeight: tokens.fontWeightSemibold },
  iconoBarra: { fontSize: "24px" },
});

/** Ítems del menú por sección; comparte aspecto entre el menú lateral y el panel «Más». */
function ItemsMenu({ secciones, plegado = false, tactil = false, onIr }: { secciones: SeccionMenu[]; plegado?: boolean; tactil?: boolean; onIr: (ruta: string) => void }) {
  const e = useEstilos();
  const { pathname } = useLocation();
  const [cerradas, setCerradas] = useState(() => new Set(leer<string[]>(CERRADAS, [])));

  const alternar = (titulo: string) => {
    const nuevas = new Set(cerradas);
    if (!nuevas.delete(titulo)) nuevas.add(titulo);
    setCerradas(nuevas);
    guardar(CERRADAS, [...nuevas]);
  };
  // Con Ctrl, Mayús o el botón central el navegador abre el enlace en otra pestaña.
  const ir = (ruta: string) => (ev: MouseEvent<HTMLElement>) => {
    if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
    ev.preventDefault();
    onIr(ruta);
  };

  return secciones.map((s, n) => {
    const abierta = plegado || !s.titulo || !cerradas.has(s.titulo) || s.items.some((i) => i.a !== "/" && pathname.startsWith(i.a));
    return (
      <div key={s.titulo}>
        {plegado && n > 0 && <Divider className={e.separador} />}
        {!plegado && s.titulo && (
          <Button
            appearance="transparent"
            size="small"
            className={mergeClasses(e.seccion, tactil && e.itemTactil)}
            aria-expanded={abierta}
            iconPosition="after"
            icon={<ChevronDownRegular className={mergeClasses(e.flecha, !abierta && e.flechaCerrada)} />}
            onClick={() => alternar(s.titulo)}
          >
            {s.titulo}
          </Button>
        )}
        {abierta &&
          s.items.map((i) => {
            const item = (
              <NavItem
                key={i.a}
                href={i.a}
                value={i.a}
                icon={{ className: e.iconoItem, children: <i.icono /> }}
                aria-label={plegado ? i.titulo : undefined}
                className={mergeClasses(e.item, plegado && e.itemPlegado, tactil && e.itemTactil)}
                onClick={ir(i.a)}
              >
                {plegado ? null : i.titulo}
              </NavItem>
            );
            return plegado ? (
              <Tooltip key={i.a} content={i.titulo} relationship="label" positioning="after">
                {item}
              </Tooltip>
            ) : (
              item
            );
          })}
      </div>
    );
  });
}

export function Plantilla() {
  const e = useEstilos();
  const { me, puede, cerrar } = useSesion();
  const { empresas, empresa, seleccionar } = useEmpresa();
  const navegar = useNavigate();
  const { pathname } = useLocation();
  const [plegado, setPlegado] = useState(() => leer(PLEGADO, false));
  const [masAbierto, setMasAbierto] = useState(false);

  const ficha = me?.colaborador_id ? `/colaboradores/${me.colaborador_id}` : null;
  const directorio = !!me?.colaborador_id || puede("colaboradores:leer", "empresa");
  const secciones = SECCIONES.map((s) => ({
    ...s,
    items: s.items
      .filter(
        (i) =>
          (!i.propio || !!me?.colaborador_id) &&
          (!i.permiso || puede(i.permiso[0], i.permiso[1])) &&
          (s.titulo !== "Nuestra gente" || directorio),
      )
      .map((i) => (i.a === "/mi-ficha" && ficha ? { ...i, a: ficha } : i)),
  })).filter((s) => s.items.length);

  // Pantalla activa: la ruta más larga que coincide (/contratos/plantillas antes que /contratos).
  const seleccionado = secciones
    .flatMap((s) => s.items.map((i) => i.a))
    .filter((a) => pathname === a || (a !== "/" && pathname.startsWith(`${a}/`)))
    .sort((a, b) => b.length - a.length)[0];

  // Título de la pestaña y foco en el contenido al cambiar de pantalla (teclado y lectores de pantalla).
  const contenido = useRef<HTMLElement>(null);
  const rutaPrevia = useRef(pathname);
  const titulo = pathname === "/cambiar-password" ? "Cambiar contraseña" : secciones.flatMap((s) => s.items).find((i) => i.a === seleccionado)?.titulo;
  useEffect(() => {
    document.title = titulo ? `${titulo} · Talento Humano` : "Talento Humano";
    return () => { document.title = "Talento Humano"; };
  }, [titulo]);
  useEffect(() => {
    if (rutaPrevia.current === pathname) return;
    rutaPrevia.current = pathname;
    contenido.current?.focus({ preventScroll: true });
  }, [pathname]);

  const salir = async () => {
    await cerrar();
    navegar("/login");
  };
  const ir = (ruta: string) => {
    setMasAbierto(false);
    navegar(ruta);
  };

  const paginas = [
    ...secciones.flatMap((s) => s.items.map((i) => ({ a: i.a, titulo: i.titulo, seccion: s.titulo || "General", icono: i.icono }))),
    { a: "/cambiar-password", titulo: "Cambiar contraseña", seccion: "Mi cuenta", icono: KeyRegular },
  ];
  const barraMovil: { a: string; titulo: string; icono: FluentIcon }[] = [
    { a: "/", titulo: "Inicio", icono: HomeRegular },
    { a: "/pendientes", titulo: "Pendientes", icono: MailInboxRegular },
    ...(puede("novedades:solicitar") ? [{ a: "/novedades", titulo: "Solicitar", icono: CalendarLtrRegular }] : []),
    ...(me?.colaborador_id && puede("asistencia:marcar")
      ? [{ a: "/marcar", titulo: "Marcar", icono: FingerprintRegular }]
      : directorio
        ? [{ a: "/directorio", titulo: "Personas", icono: ContactCardRegular }]
        : []),
  ];
  const enBarra = new Set(barraMovil.map((i) => i.a));
  const resto = secciones.map((s) => ({ ...s, items: s.items.filter((i) => !enBarra.has(i.a)) })).filter((s) => s.items.length);

  const selectorEmpresa = empresas.length > 0 && (
    <Select value={empresa?.id ?? ""} onChange={(_, d) => seleccionar(d.value)} aria-label="Empresa activa" className={e.empresa}>
      {empresas.map((x) => (
        <option key={x.id} value={x.id}>
          {x.razon_social}
        </option>
      ))}
    </Select>
  );

  return (
    <div className="min-h-screen">
      <a
        href="#contenido"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-marca-800 focus:shadow-lg"
        onClick={(ev) => { ev.preventDefault(); contenido.current?.focus(); }}
      >
        Saltar al contenido
      </a>
      <header className="sticky top-0 z-10 flex h-[52px] items-center gap-2 border-b border-[#e0e0e0] bg-white px-3 lg:h-12 lg:px-2">
        <div className="hidden lg:block">
          <Button
            appearance="subtle"
            icon={<NavigationRegular />}
            aria-label={plegado ? "Expandir menú" : "Plegar menú"}
            aria-expanded={!plegado}
            onClick={() => {
              setPlegado(!plegado);
              guardar(PLEGADO, !plegado);
            }}
          />
        </div>
        <div className="lg:hidden">
          <LogoEccosis alto={24} />
        </div>
        <div className="mr-4 hidden items-center gap-3 lg:flex">
          {plegado ? <Isotipo alto={30} /> : <LogoEccosis alto={30} />}
          <Text weight="semibold" wrap={false}>Talento Humano</Text>
        </div>
        <div className="hidden lg:block">{selectorEmpresa}</div>
        <div className="ml-auto flex shrink-0 items-center gap-1 lg:ml-0 lg:flex-1">
          <BusquedaGlobal paginas={paginas} />
          <div className="hidden flex-1 lg:block" />
          <CampanaNotificaciones />
          <div className="hidden items-center gap-1 lg:flex">
            <Tooltip content="Cambiar contraseña" relationship="label">
              <Button appearance="subtle" icon={<KeyRegular />} onClick={() => navegar("/cambiar-password")} />
            </Tooltip>
            <Tooltip content="Cerrar sesión" relationship="label">
              <Button appearance="subtle" icon={<SignOutRegular />} onClick={salir} />
            </Tooltip>
            <div className="ml-2 pr-2">
              <Persona name={me?.nombre} secondaryText={me?.roles.join(", ")} size="small" avatar={{ color: "brand", initials: letras(me?.nombre ?? "") }} />
            </div>
          </div>
          <div className="lg:hidden">
            <Menu>
              <MenuTrigger disableButtonEnhancement>
                <Button appearance="subtle" shape="circular" className={e.tactil} aria-label="Mi cuenta" icon={<Avatar name={me?.nombre} initials={letras(me?.nombre ?? "")} color="brand" size={32} aria-hidden />} />
              </MenuTrigger>
              <MenuPopover>
                <MenuList>
                  <MenuItem className={e.itemTactil} icon={<KeyRegular />} onClick={() => navegar("/cambiar-password")}>Cambiar contraseña</MenuItem>
                  <MenuItem className={e.itemTactil} icon={<SignOutRegular />} onClick={salir}>Cerrar sesión</MenuItem>
                </MenuList>
              </MenuPopover>
            </Menu>
          </div>
        </div>
      </header>

      <div className="flex">
        <div className="sticky top-12 hidden h-[calc(100vh-48px)] shrink-0 lg:block">
          <NavDrawer type="inline" open separator density="small" tabbable selectedValue={seleccionado ?? ""} aria-label="Menú principal" className={mergeClasses(e.cajon, plegado && e.cajonPlegado)}>
            <NavDrawerBody className={mergeClasses(e.cuerpo, plegado && e.cuerpoPlegado)}>
              <ItemsMenu secciones={secciones} plegado={plegado} onIr={ir} />
            </NavDrawerBody>
          </NavDrawer>
        </div>
        <main ref={contenido} id="contenido" tabIndex={-1} className="min-w-0 outline-none flex-1 p-4 pb-[calc(5rem+env(safe-area-inset-bottom))] md:px-6 lg:p-6">
          <Suspense fallback={<Cargando />}>
            <Outlet />
          </Suspense>
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-[#e0e0e0] bg-white pb-[env(safe-area-inset-bottom)] lg:hidden" aria-label="Accesos rápidos">
        {barraMovil.map((i) => (
          <NavLink key={i.a} to={i.a} end={i.a === "/"} className={({ isActive }) => mergeClasses(e.barra, isActive && e.barraActiva)}>
            <i.icono className={e.iconoBarra} />
            {i.titulo}
          </NavLink>
        ))}
        <button type="button" className={mergeClasses(e.barra, (masAbierto || (!!seleccionado && !enBarra.has(seleccionado))) && e.barraActiva)} aria-haspopup="dialog" aria-expanded={masAbierto} onClick={() => setMasAbierto(true)}>
          <MoreHorizontalRegular className={e.iconoBarra} />
          Más
        </button>
      </nav>
      <NavDrawer type="overlay" position="end" open={masAbierto} onOpenChange={(_, d) => setMasAbierto(d.open)} tabbable selectedValue={seleccionado ?? ""} role="dialog" aria-label="Más opciones" className={e.mas}>
        <NavDrawerHeader>
          <div className="flex items-center justify-between py-2">
            <Text weight="semibold" size={400}>Más opciones</Text>
            <Button appearance="subtle" className={e.tactil} icon={<DismissRegular />} aria-label="Cerrar" onClick={() => setMasAbierto(false)} />
          </div>
          {selectorEmpresa}
        </NavDrawerHeader>
        <NavDrawerBody className={e.cuerpo}>
          <ItemsMenu secciones={resto} tactil onIr={ir} />
        </NavDrawerBody>
      </NavDrawer>
    </div>
  );
}
