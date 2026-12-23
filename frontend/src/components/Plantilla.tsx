import {
  Avatar,
  Button,
  makeStyles,
  Menu,
  MenuGroup,
  MenuGroupHeader,
  MenuItem,
  MenuItemLink,
  MenuItemRadio,
  MenuDivider,
  MenuList,
  MenuPopover,
  MenuTrigger,
  mergeClasses,
  NavDrawer,
  NavDrawerBody,
  NavDrawerHeader,
  NavItem,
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
import { Suspense, useEffect, useRef, useState, useSyncExternalStore, type CSSProperties, type MouseEvent } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { BusquedaGlobal } from "@/components/Busqueda";
import { Isotipo, LogoEccosis } from "@/components/Marca";
import { SECCIONES, type SeccionMenu } from "@/components/menu";
import { CampanaNotificaciones } from "@/components/Notificaciones";
import { usePendientes } from "@/components/Pendientes";
import { Cargando, movimientoGlobo, movimientoPanel, Plegable } from "@/components/ui";
import { useEmpresa } from "@/lib/empresa";
import { cn } from "@/lib/formato";
import { useSesion } from "@/lib/sesion";

const ABIERTA = "th.menu.abierta";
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
  cajon: { height: "100%", width: "248px", minWidth: "248px", backgroundColor: "#fbfbfc", transitionProperty: "width, min-width", transitionDuration: tokens.durationNormal, "@media (prefers-reduced-motion: reduce)": { transitionDuration: "1ms" } },
  cajonPlegado: { width: "56px", minWidth: "56px" },
  cuerpo: { paddingTop: "8px", paddingBottom: "16px" },
  item: {
    alignItems: "center",
    columnGap: "10px",
    minHeight: "34px",
    backgroundColor: "transparent",
    fontSize: tokens.fontSizeBase300,
    ":hover": { backgroundColor: tokens.colorNeutralBackground3 },
  },
  itemActivo: {
    backgroundColor: "var(--fondo)",
    color: "var(--color)",
    ":hover": { backgroundColor: "var(--fondo)", color: "var(--color)" },
    "::after": { display: "none" },
  },
  iconoItem: { display: "flex", alignItems: "center", width: "18px", height: "18px", fontSize: "18px", color: "inherit" },
  itemTactil: { minHeight: "44px" },
  itemMenu: { "@media (max-width: 1023px)": { minHeight: "44px" } },
  seccion: {
    display: "flex",
    alignItems: "center",
    columnGap: "10px",
    width: "100%",
    minHeight: "38px",
    padding: "4px 8px 4px 6px",
    border: "none",
    borderRadius: tokens.borderRadiusMedium,
    backgroundColor: "transparent",
    color: tokens.colorNeutralForeground1,
    fontFamily: tokens.fontFamilyBase,
    fontSize: tokens.fontSizeBase300,
    fontWeight: tokens.fontWeightMedium,
    textAlign: "left",
    cursor: "pointer",
    ":hover": { backgroundColor: tokens.colorNeutralBackground3 },
  },
  seccionFicha: { ":hover > span": { filter: "none" } },
  seccionActiva: { fontWeight: tokens.fontWeightSemibold },
  ficha: {
    display: "grid",
    placeItems: "center",
    flexShrink: 0,
    width: "26px",
    height: "26px",
    borderRadius: tokens.borderRadiusLarge,
    backgroundColor: "var(--fondo)",
    color: "var(--color)",
    fontSize: "16px",
  },
  // El menú retrocede: el color de cada categoría aparece pleno al acercarse o al estar en ella.
  fichaTenue: { filter: "saturate(0.55)", transitionProperty: "filter", transitionDuration: tokens.durationFast },
  // Con el menú plegado, la categoría de la pantalla abierta va en su color pleno.
  fichaPlegada: { width: "36px", height: "36px", border: "none", cursor: "pointer", fontSize: "20px" },
  fichaActiva: { backgroundColor: "var(--color)", color: tokens.colorNeutralForegroundOnBrand },
  sinColor: { backgroundColor: "transparent", color: tokens.colorNeutralForeground2, ":hover": { backgroundColor: tokens.colorNeutralBackground3 } },
  flecha: { marginLeft: "auto", flexShrink: 0, color: tokens.colorNeutralForeground3, transitionProperty: "transform", transitionDuration: tokens.durationNormal },
  flechaCerrada: { transform: "rotate(-90deg)" },
  tactil: { minWidth: "44px", minHeight: "44px" },
  cuenta: { fontWeight: tokens.fontWeightMedium, columnGap: "8px", minHeight: "40px", padding: "4px 8px", maxWidth: "260px" },
  mas: { width: "min(320px, 88vw)", maxWidth: "none", backgroundColor: tokens.colorNeutralBackground1 },
  barra: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    rowGap: "2px",
    flexGrow: 1,
    flexBasis: 0,
    minWidth: "44px",
    minHeight: "60px",
    padding: "0",
    touchAction: "manipulation",
    WebkitTapHighlightColor: "transparent",
    border: "none",
    backgroundColor: "transparent",
    color: tokens.colorNeutralForeground3,
    fontFamily: tokens.fontFamilyBase,
    fontSize: "11px",
    lineHeight: "14px",
    textDecorationLine: "none",
    cursor: "pointer",
  },
  barraActiva: { color: tokens.colorBrandForeground1, fontWeight: tokens.fontWeightSemibold, "& .pildora": { backgroundColor: tokens.colorBrandBackground2 } },
  iconoBarra: { fontSize: "24px" },
});

const colores = (s: SeccionMenu) => ({ "--color": s.color ?? "#16468c", "--fondo": s.fondo ?? "#ebf3fc" }) as CSSProperties;

// Con Ctrl, Mayús o el botón central el navegador abre el enlace en otra pestaña.
const alIr = (ruta: string, onIr: (ruta: string) => void) => (ev: MouseEvent<HTMLElement>) => {
  if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
  ev.preventDefault();
  onIr(ruta);
};

/** Menú por categorías: una abierta a la vez, y siempre la de la pantalla actual al llegar a ella. */
function ItemsMenu({ secciones, seleccionado, tactil = false, onIr }: { secciones: SeccionMenu[]; seleccionado?: string; tactil?: boolean; onIr: (ruta: string) => void }) {
  const e = useEstilos();
  // Por usuario: en un equipo compartido, cada quien conserva la suya.
  const clave = `${ABIERTA}.${useSesion().me?.id ?? ""}`;
  const activa = secciones.find((s) => s.titulo && s.items.some((i) => i.a === seleccionado))?.titulo;
  const [abierta, setAbierta] = useState<string | null>(() => activa ?? leer<string | null>(clave, null) ?? secciones.find((s) => s.titulo)?.titulo ?? null);
  useEffect(() => {
    if (activa) setAbierta(activa);
  }, [activa, seleccionado]);
  const alternar = (titulo: string) => {
    const nueva = abierta === titulo ? null : titulo;
    setAbierta(nueva);
    guardar(clave, nueva);
  };

  return secciones.map((s) => {
    const items = s.items.map((i) => (
      <NavItem
        key={i.a}
        href={i.a}
        value={i.a}
        icon={{ className: e.iconoItem, children: <i.icono /> }}
        className={mergeClasses(e.item, tactil && e.itemTactil, i.a === seleccionado && e.itemActivo)}
        onClick={alIr(i.a, onIr)}
      >
        {i.titulo}
      </NavItem>
    ));
    if (!s.titulo || !s.icono) return <div key="general" className="mb-2 border-b border-gray-100 pb-2" style={colores(s)}>{items}</div>;
    const visible = abierta === s.titulo;
    return (
      <div key={s.titulo} style={colores(s)} className="mb-0.5">
        <button type="button" className={mergeClasses(e.seccion, e.seccionFicha, tactil && e.itemTactil, s.titulo === activa && e.seccionActiva)} aria-expanded={visible} onClick={() => alternar(s.titulo)}>
          <span className={mergeClasses(e.ficha, s.titulo !== activa && !visible && e.fichaTenue)}><s.icono /></span>
          {s.titulo}
          <ChevronDownRegular className={mergeClasses(e.flecha, !visible && e.flechaCerrada)} />
        </button>
        <Plegable abierto={visible}>
          <div className="mt-0.5 mb-2 ml-[18px] border-l border-gray-200 pl-2">{items}</div>
        </Plegable>
      </div>
    );
  });
}

/** Menú plegado: un ícono por categoría, que abre sus opciones al lado. */
function MenuPlegado({ secciones, seleccionado, onIr }: { secciones: SeccionMenu[]; seleccionado?: string; onIr: (ruta: string) => void }) {
  const e = useEstilos();
  return (
    <div className="flex flex-col items-center gap-1.5">
      {secciones.map((s) => {
        if (!s.titulo || !s.icono) {
          return s.items.map((i) => (
            <Tooltip key={i.a} content={i.titulo} relationship="label" positioning="after">
              <a href={i.a} aria-current={i.a === seleccionado ? "page" : undefined} style={colores(s)} className={mergeClasses(e.ficha, e.fichaPlegada, i.a === seleccionado ? e.fichaActiva : e.sinColor)} onClick={alIr(i.a, onIr)}><i.icono /></a>
            </Tooltip>
          ));
        }
        const activa = s.items.some((i) => i.a === seleccionado);
        return (
          <Menu key={s.titulo} positioning={{ position: "after", align: "top", offset: 8 }} openOnHover hoverDelay={120} surfaceMotion={movimientoGlobo}>
            <MenuTrigger disableButtonEnhancement>
              <button type="button" aria-label={s.titulo} style={colores(s)} className={mergeClasses(e.ficha, e.fichaPlegada, activa && e.fichaActiva)}><s.icono /></button>
            </MenuTrigger>
            <MenuPopover>
              <MenuList>
                <MenuGroup>
                  <MenuGroupHeader>{s.titulo}</MenuGroupHeader>
                  {s.items.map((i) => (
                    <MenuItemLink key={i.a} href={i.a} icon={<i.icono />} aria-current={i.a === seleccionado ? "page" : undefined} onClick={alIr(i.a, onIr)}>{i.titulo}</MenuItemLink>
                  ))}
                </MenuGroup>
              </MenuList>
            </MenuPopover>
          </Menu>
        );
      })}
    </div>
  );
}

const ESCRITORIO = "(min-width: 1024px)";
/** El mismo corte que `lg:` de Tailwind. */
const useMediaEscritorio = () =>
  useSyncExternalStore(
    (avisar) => {
      const m = matchMedia(ESCRITORIO);
      m.addEventListener("change", avisar);
      return () => m.removeEventListener("change", avisar);
    },
    () => matchMedia(ESCRITORIO).matches,
  );

/** Pendientes en la barra del celular; hasta «9+», para que quepa junto al ícono. */
function CuentaPendientes() {
  const n = usePendientes().data?.length ?? 0;
  if (!n) return null;
  return <span className="absolute top-0 right-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-marca-700 px-1 text-[10px] leading-none font-semibold text-white tabular-nums">{n > 9 ? "9+" : n}</span>;
}

export function Plantilla() {
  const e = useEstilos();
  const { me, puede, cerrar } = useSesion();
  const { empresas, empresa, seleccionar } = useEmpresa();
  const navegar = useNavigate();
  const { pathname } = useLocation();
  const [plegado, setPlegado] = useState(() => leer(PLEGADO, false));
  const [masAbierto, setMasAbierto] = useState(false);
  const escritorio = useMediaEscritorio();

  const ficha = me?.colaborador_id ? `/colaboradores/${me.colaborador_id}` : null;
  const directorio = !!me?.colaborador_id || puede("colaboradores:leer", "empresa");
  const secciones = SECCIONES.map((s) => ({
    ...s,
    items: s.items
      .filter(
        (i) =>
          (!i.propio || !!me?.colaborador_id) &&
          (!i.permiso || puede(i.permiso[0], i.permiso[1])) &&
          (!i.directorio || directorio),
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

  const cuenta = (
    <MenuList checkedValues={{ empresa: empresa ? [empresa.id] : [] }} onCheckedValueChange={(_, d) => d.checkedItems[0] && seleccionar(d.checkedItems[0])}>
      <div className="px-2 pt-1 pb-2 text-sm">
        <p className="font-semibold">{me?.nombre}</p>
        <p className="text-xs text-slate-500">{me?.email}</p>
      </div>
      <MenuDivider />
      {empresas.length > 0 && (
        <>
          <MenuGroup>
            <MenuGroupHeader>Empresa</MenuGroupHeader>
            {empresas.map((x) => <MenuItemRadio key={x.id} name="empresa" value={x.id} className={e.itemMenu}>{x.razon_social}</MenuItemRadio>)}
          </MenuGroup>
          <MenuDivider />
        </>
      )}
      <MenuItem className={e.itemMenu} icon={<KeyRegular />} onClick={() => navegar("/cambiar-password")}>Cambiar contraseña</MenuItem>
      <MenuItem className={e.itemMenu} icon={<SignOutRegular />} onClick={salir}>Cerrar sesión</MenuItem>
    </MenuList>
  );
  const avatar = <Avatar name={me?.nombre} initials={letras(me?.nombre ?? "")} color="brand" size={32} aria-hidden />;

  return (
    <div className="flex min-h-screen">
      <a
        href="#contenido"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-marca-800 focus:shadow-lg"
        onClick={(ev) => { ev.preventDefault(); contenido.current?.focus(); }}
      >
        Saltar al contenido
      </a>
      <div className="sticky top-0 hidden h-screen shrink-0 lg:block">
        <NavDrawer type="inline" open separator density="small" tabbable selectedValue={seleccionado ?? ""} aria-label="Menú principal" className={mergeClasses(e.cajon, plegado && e.cajonPlegado)}>
          <div className={cn("flex shrink-0 items-center gap-2 pt-3 pb-2", plegado ? "flex-col" : "justify-between pr-2 pl-4")}>
            {plegado ? <Isotipo alto={30} /> : <LogoEccosis alto={32} />}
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
          <NavDrawerBody className={e.cuerpo}>
            {plegado ? <MenuPlegado secciones={secciones} seleccionado={seleccionado} onIr={ir} /> : <ItemsMenu secciones={secciones} seleccionado={seleccionado} onIr={ir} />}
          </NavDrawerBody>
        </NavDrawer>
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-[52px] items-center gap-2 border-b border-[#e0e0e0] bg-white px-3 lg:h-14 lg:border-gray-100 lg:bg-[#fafafa]/90 lg:px-6 lg:backdrop-blur-md">
          <div className="lg:hidden">
            <LogoEccosis alto={24} />
          </div>
          <div className="ml-auto flex shrink-0 items-center gap-1 lg:ml-0 lg:flex-1">
            <BusquedaGlobal paginas={paginas} />
            <div className="hidden flex-1 lg:block" />
            <CampanaNotificaciones />
            <Menu surfaceMotion={movimientoGlobo} positioning="below-end">
              <MenuTrigger disableButtonEnhancement>
                {escritorio
                  ? <Button appearance="subtle" className={e.cuenta} icon={avatar}><span className="truncate">{me?.nombre}</span><ChevronDownRegular className="shrink-0" /></Button>
                  : <Button appearance="subtle" shape="circular" className={e.tactil} aria-label="Mi cuenta" icon={avatar} />}
              </MenuTrigger>
              <MenuPopover>{cuenta}</MenuPopover>
            </Menu>
          </div>
        </header>
        <main ref={contenido} id="contenido" tabIndex={-1} className="min-w-0 outline-none flex-1 p-4 pb-[calc(5rem+env(safe-area-inset-bottom))] md:px-6 lg:px-6 lg:pt-3 lg:pb-6">
          <Suspense fallback={<Cargando />}>
            <Outlet />
          </Suspense>
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-[#e0e0e0] bg-white pb-[env(safe-area-inset-bottom)] lg:hidden" aria-label="Accesos rápidos">
        {barraMovil.map((i) => (
          <NavLink key={i.a} to={i.a} end={i.a === "/"} className={({ isActive }) => mergeClasses(e.barra, isActive && e.barraActiva)}>
            <span className="pildora relative grid h-7 w-14 place-items-center rounded-full"><i.icono className={e.iconoBarra} />{i.a === "/pendientes" && !escritorio && <CuentaPendientes />}</span>
            {i.titulo}
          </NavLink>
        ))}
        <button type="button" className={mergeClasses(e.barra, (masAbierto || (!!seleccionado && !enBarra.has(seleccionado))) && e.barraActiva)} aria-haspopup="dialog" aria-expanded={masAbierto} onClick={() => setMasAbierto(true)}>
          <span className="pildora grid h-7 w-14 place-items-center rounded-full"><MoreHorizontalRegular className={e.iconoBarra} /></span>
          Más
        </button>
      </nav>
      <NavDrawer type="overlay" position="end" surfaceMotion={movimientoPanel} open={masAbierto} onOpenChange={(_, d) => setMasAbierto(d.open)} tabbable selectedValue={seleccionado ?? ""} role="dialog" aria-label="Más opciones" className={e.mas}>
        <NavDrawerHeader>
          <div className="flex items-center justify-between py-2">
            <Text weight="semibold" size={400}>Más opciones</Text>
            <Button appearance="subtle" className={e.tactil} icon={<DismissRegular />} aria-label="Cerrar" onClick={() => setMasAbierto(false)} />
          </div>
        </NavDrawerHeader>
        <NavDrawerBody className={e.cuerpo}>
          <ItemsMenu secciones={resto} seleccionado={seleccionado} tactil onIr={ir} />
        </NavDrawerBody>
      </NavDrawer>
    </div>
  );
}
