import { createDarkTheme, createLightTheme, type BrandVariants, type Theme } from "@fluentui/react-components";

/** Paleta de marca ECCOSIS. `--color-marca-*` de index.css usa estos mismos tonos: cámbielos juntos. */
const eccosisBrand: BrandVariants = {
  10: "#020A17",
  20: "#06162E",
  30: "#0A2247",
  40: "#0D2854", // azul profundo corporativo
  50: "#103269",
  60: "#133C7A", // presionado
  70: "#113873", // al pasar el cursor
  80: "#16468C", // primario
  90: "#1E56A3",
  100: "#2868BA",
  110: "#3B7CD1",
  120: "#5893E0",
  130: "#7CAEEB",
  140: "#A5C8F3",
  150: "#CCE0F9",
  160: "#EBF3FC", // tinte suave
};

const fontFamilyBase = '"Segoe UI Variable", "Segoe UI", system-ui, sans-serif';

export const eccosisLightTheme: Theme = {
  ...createLightTheme(eccosisBrand),
  fontFamilyBase,
  colorBrandBackgroundPressed: eccosisBrand[60], // Fluent usa el tono 40 por defecto
  // Verde corporativo para éxito y aprobaciones (contraste WCAG AA)
  colorStatusSuccessForeground1: "#007338",
  colorStatusSuccessBackground1: "#E8F7EF",
  colorStatusSuccessBorder1: "#A7E3C2",
};

/** Reservado para un modo oscuro futuro. */
export const eccosisDarkTheme: Theme = { ...createDarkTheme(eccosisBrand), fontFamilyBase };
