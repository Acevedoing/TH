import { Button, makeStyles, Popover, PopoverSurface, PopoverTrigger, tokens } from "@fluentui/react-components";
import { QuestionCircleRegular } from "@fluentui/react-icons";
import type { ReactNode } from "react";
import { movimientoGlobo } from "./movimiento";

const useEstilos = makeStyles({
  boton: { minWidth: "24px", width: "24px", height: "24px", padding: "0", color: tokens.colorNeutralForeground3, flexShrink: 0 },
  globo: { maxWidth: "280px", padding: "8px 12px", fontSize: tokens.fontSizeBase200, lineHeight: tokens.lineHeightBase200 },
});

/** Aclaración oculta tras un ícono «?»: se abre al pasar el mouse, con el teclado o al tocarla en el celular. */
export function Ayuda({ children }: { children: ReactNode }) {
  const e = useEstilos();
  return (
    <Popover withArrow openOnHover mouseLeaveDelay={150} positioning="above" size="small" surfaceMotion={movimientoGlobo}>
      <PopoverTrigger disableButtonEnhancement>
        <Button type="button" appearance="transparent" size="small" className={e.boton} icon={<QuestionCircleRegular fontSize={16} />} aria-label="Ayuda" />
      </PopoverTrigger>
      <PopoverSurface className={e.globo}>{children}</PopoverSurface>
    </Popover>
  );
}
