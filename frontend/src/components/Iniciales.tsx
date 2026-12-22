import { Avatar } from "@fluentui/react-components";

export function letras(nombre: string) {
  const partes = nombre.split(" ").filter(Boolean);
  const apellido = partes.length > 3 ? partes[2] : partes[1];
  return ((partes[0]?.[0] ?? "") + (apellido?.[0] ?? "")).toUpperCase();
}

/** Avatar con iniciales de nombre y primer apellido (con dos nombres, el apellido es la tercera palabra). */
export function Iniciales({ nombre, tamano = 40 }: { nombre: string; tamano?: 28 | 32 | 40 | 48 | 56 }) {
  return <Avatar name={nombre} initials={letras(nombre)} color="colorful" size={tamano} aria-hidden />;
}
