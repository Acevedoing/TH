import { makeStyles, mergeClasses, Spinner } from "@fluentui/react-components";
import isotipo from "@/assets/isotipo.png";
import logoBlanco from "@/assets/logo-eccosis-blanco.png";
import logo from "@/assets/logo-eccosis.png";

const useEstilos = makeStyles({
  imagen: { display: "block", width: "auto", maxWidth: "none", flexShrink: 0 },
});

/** Logo completo. `blanco` solo va sobre el azul profundo (#0D2854). */
export function LogoEccosis({ alto = 32, blanco, className }: { alto?: number; blanco?: boolean; className?: string }) {
  const e = useEstilos();
  return <img src={blanco ? logoBlanco : logo} alt="ECCOSIS Ingeniería S.A.S." style={{ height: alto }} className={mergeClasses(e.imagen, className)} />;
}

export function Isotipo({ alto = 32 }: { alto?: number }) {
  const e = useEstilos();
  return <img src={isotipo} alt="ECCOSIS" style={{ height: alto }} className={e.imagen} />;
}

/** Pantalla inicial mientras se valida la sesión. */
export function PantallaInicial() {
  return (
    <div className="grid min-h-screen place-items-center">
      <div className="flex flex-col items-center gap-6">
        <Isotipo alto={96} />
        <Spinner size="small" label="Verificando sesión…" />
      </div>
    </div>
  );
}
