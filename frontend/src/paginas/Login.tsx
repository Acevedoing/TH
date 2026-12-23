import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { LogoEccosis } from "@/components/Marca";
import { AlertaError, Boton, Campo, Entrada } from "@/components/ui";
import { useSesion } from "@/lib/sesion";

export function Login() {
  const { me, iniciar } = useSesion();
  const navegar = useNavigate();
  const anterior = (useLocation().state as { desde?: string } | null)?.desde;
  // Tras cambiar la contraseña la sesión se cierra estando en /cambiar-password: no volver ahí.
  const desde = !anterior || anterior === "/cambiar-password" ? "/" : anterior;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);

  if (me) return <Navigate to={desde} replace />;

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setEnviando(true);
    try {
      const sesion = await iniciar(email, password);
      navegar(sesion.debe_cambiar_password ? "/cambiar-password" : desde, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-white lg:grid lg:grid-cols-[1.1fr_1fr]">
      <div className="aurora grid min-h-52 place-items-center p-8">
        <LogoEccosis alto={64} blanco />
      </div>
      <main className="flex flex-1 justify-center px-5 py-10 lg:items-center">
        <form onSubmit={enviar} className="w-full max-w-sm">
          <h1 className="mb-6 text-2xl">Talento Humano</h1>
          <div className="space-y-4">
            <Campo etiqueta="Correo">
              <Entrada type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Campo>
            <Campo etiqueta="Contraseña">
              <Entrada type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </Campo>
            <AlertaError error={error} />
            <Boton type="submit" className="w-full!" cargando={enviando}>Ingresar</Boton>
          </div>
        </form>
      </main>
    </div>
  );
}
