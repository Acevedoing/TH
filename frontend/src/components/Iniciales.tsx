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

/** Avatares superpuestos; los que no caben quedan en un círculo «+N». */
export function PilaAvatares({ nombres, maximo = 4 }: { nombres: string[]; maximo?: number }) {
  if (!nombres.length) return null;
  const resto = nombres.length - maximo;
  return (
    <div className="flex -space-x-2" role="img" aria-label={nombres.join(", ")}>
      {nombres.slice(0, maximo).map((n) => <span key={n} title={n} className="rounded-full ring-2 ring-white"><Iniciales nombre={n} tamano={32} /></span>)}
      {resto > 0 && <span className="grid size-8 place-items-center rounded-full bg-gray-100 text-xs font-medium text-slate-700 ring-2 ring-white">+{resto}</span>}
    </div>
  );
}
