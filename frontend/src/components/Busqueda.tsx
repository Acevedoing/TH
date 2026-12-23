import { Button, Dialog, DialogSurface, makeStyles, mergeClasses, SearchBox, Text, tokens } from "@fluentui/react-components";
import { ArrowEnterLeftRegular, PersonRegular, SearchRegular, type FluentIcon } from "@fluentui/react-icons";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useEmpresa } from "@/lib/empresa";
import type { ResultadoBusqueda } from "@/lib/tipos";

interface PaginaBuscable {
  a: string;
  titulo: string;
  seccion: string;
  icono: FluentIcon;
}

const useEstilos = makeStyles({
  disparador: { width: "256px", justifyContent: "flex-start", color: tokens.colorNeutralForeground3, fontWeight: tokens.fontWeightRegular },
  // El atajo va como adorno: el nombre del botón sigue siendo lo que se lee en él.
  atajo: { marginLeft: "auto", color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase100, fontWeight: tokens.fontWeightRegular, "::after": { content: "'Ctrl K'" } },
  tactil: { minWidth: "44px", minHeight: "44px" },
  superficie: { maxWidth: "576px", marginTop: "12vh", padding: "8px" },
  campo: { width: "100%", maxWidth: "none" },
  grupo: { display: "block", padding: "8px 8px 4px", color: tokens.colorNeutralForeground3 },
  opcion: {
    display: "flex",
    alignItems: "center",
    columnGap: "12px",
    width: "100%",
    minHeight: "44px",
    padding: "4px 8px",
    border: "none",
    borderRadius: tokens.borderRadiusMedium,
    backgroundColor: "transparent",
    color: tokens.colorNeutralForeground1,
    textAlign: "left",
    cursor: "pointer",
  },
  opcionActiva: { backgroundColor: tokens.colorBrandBackground2 },
  icono: { flexShrink: 0, fontSize: "20px", color: tokens.colorNeutralForeground3 },
  detalle: { color: tokens.colorNeutralForeground3 },
});

const sinTildes = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function useDiferido(valor: string, ms = 250) {
  const [v, setV] = useState(valor);
  useEffect(() => {
    const t = setTimeout(() => setV(valor), ms);
    return () => clearTimeout(t);
  }, [valor, ms]);
  return v;
}

/** Búsqueda global (Ctrl/⌘ + K): pantallas del menú y personas, según los permisos del usuario. */
export function BusquedaGlobal({ paginas }: { paginas: PaginaBuscable[] }) {
  const e = useEstilos();
  const [abierta, setAbierta] = useState(false);
  const [texto, setTexto] = useState("");
  const [activo, setActivo] = useState(0);
  const navegar = useNavigate();
  const { empresa } = useEmpresa();
  const q = useDiferido(texto.trim());

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setAbierta((a) => !a);
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, []);

  const personas = useQuery({
    queryKey: ["buscar", empresa?.id, q],
    queryFn: () => api<ResultadoBusqueda[]>("/personas/buscar", { query: { q, empresa_id: empresa?.id } }),
    enabled: abierta && q.length >= 2,
    staleTime: 30_000,
  });

  const resultados = useMemo(() => {
    const t = sinTildes(texto.trim());
    const pantallas = paginas
      .filter((p) => !t || sinTildes(`${p.titulo} ${p.seccion}`).includes(t))
      .slice(0, t ? 6 : 8)
      .map((p) => ({ clave: `p${p.a}`, titulo: p.titulo, detalle: p.seccion, enlace: p.a, icono: p.icono, grupo: "Pantallas" }));
    const gente = (q.length >= 2 ? (personas.data ?? []) : []).map((r) => ({
      clave: `c${r.id}`,
      titulo: r.titulo,
      detalle: r.detalle ?? (r.tipo === "persona" ? "Directorio" : ""),
      enlace: r.enlace,
      icono: PersonRegular,
      grupo: "Personas",
    }));
    return [...gente, ...pantallas];
  }, [texto, q, paginas, personas.data]);

  useEffect(() => setActivo(0), [texto, resultados.length]);

  const ir = (enlace: string) => {
    setAbierta(false);
    setTexto("");
    navegar(enlace);
  };
  const teclas = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActivo((i) => Math.min(i + 1, resultados.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActivo((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter" && resultados[activo]) {
      e.preventDefault();
      ir(resultados[activo].enlace);
    }
  };

  return (
    <>
      <div className="hidden lg:block">
        <Button className={e.disparador} icon={<SearchRegular />} onClick={() => setAbierta(true)} aria-label="Buscar personas y pantallas" aria-keyshortcuts="Control+K">
          Buscar
          <span className={e.atajo} />
        </Button>
      </div>
      <div className="lg:hidden">
        <Button appearance="subtle" className={e.tactil} icon={<SearchRegular />} onClick={() => setAbierta(true)} aria-label="Buscar personas y pantallas" />
      </div>
      {/* Se usa muchas veces al día y con el teclado: aparece al instante. */}
      <Dialog surfaceMotion={null} open={abierta} onOpenChange={(_, d) => setAbierta(d.open)}>
        <DialogSurface backdropMotion={null} className={e.superficie} aria-label="Búsqueda global">
          <SearchBox
            autoFocus
            size="large"
            appearance="filled-lighter"
            className={e.campo}
            value={texto}
            onChange={(_, d) => setTexto(d.value)}
            onKeyDown={teclas}
            placeholder="Nombre, documento o pantalla…"
            role="combobox"
            aria-expanded
            aria-controls="resultados-busqueda"
            aria-activedescendant={resultados[activo] ? `res-${activo}` : undefined}
          />
          <ul id="resultados-busqueda" role="listbox" className="mt-2 max-h-[60vh] overflow-y-auto">
            {resultados.length === 0 && (
              <li className="py-6 text-center">
                <Text className={e.detalle}>{personas.isFetching ? "Buscando…" : "Sin resultados"}</Text>
              </li>
            )}
            {resultados.map((r, i) => (
              <li key={r.clave}>
                {(i === 0 || resultados[i - 1].grupo !== r.grupo) && <Text size={200} weight="semibold" className={e.grupo}>{r.grupo}</Text>}
                <button
                  id={`res-${i}`}
                  role="option"
                  aria-selected={i === activo}
                  onMouseEnter={() => setActivo(i)}
                  onClick={() => ir(r.enlace)}
                  className={mergeClasses(e.opcion, i === activo && e.opcionActiva)}
                >
                  <r.icono className={e.icono} />
                  <span className="min-w-0 flex-1">
                    <Text block truncate wrap={false} weight="semibold">{r.titulo}</Text>
                    {r.detalle && <Text block truncate wrap={false} size={200} className={e.detalle}>{r.detalle}</Text>}
                  </span>
                  {i === activo && <ArrowEnterLeftRegular className={e.icono} />}
                </button>
              </li>
            ))}
          </ul>
        </DialogSurface>
      </Dialog>
    </>
  );
}
