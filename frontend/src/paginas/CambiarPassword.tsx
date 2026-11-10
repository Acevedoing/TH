import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AlertaError, Boton, Campo, EncabezadoPagina, Entrada, Tarjeta } from "@/components/ui";
import { api } from "@/lib/api";
import { useSesion } from "@/lib/sesion";

export function CambiarPassword() {
  const { me, cerrar } = useSesion();
  const navegar = useNavigate();
  const [actual, setActual] = useState("");
  const [nueva, setNueva] = useState("");
  const [confirmacion, setConfirmacion] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (nueva !== confirmacion) {
      setError(new Error("La confirmación no coincide con la nueva contraseña"));
      return;
    }
    setError(null);
    setEnviando(true);
    try {
      await api("/auth/cambiar-password", { method: "POST", body: { actual, nueva } });
      // El backend cierra todas las sesiones al cambiar la contraseña.
      toast.success("Contraseña actualizada. Ingrese de nuevo.");
      await cerrar().catch(() => undefined);
      navegar("/login", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="max-w-md">
      <EncabezadoPagina
        titulo="Cambiar contraseña"
        descripcion={me?.debe_cambiar_password ? "Debe definir una contraseña propia antes de continuar." : undefined}
      />
      <Tarjeta className="p-5">
        <form onSubmit={enviar} className="space-y-4">
          <Campo etiqueta="Contraseña actual">
            <Entrada type="password" autoComplete="current-password" required value={actual} onChange={(e) => setActual(e.target.value)} />
          </Campo>
          <Campo etiqueta="Nueva contraseña" ayuda="Mínimo 10 caracteres, con letras y números.">
            <Entrada type="password" autoComplete="new-password" required minLength={10} value={nueva} onChange={(e) => setNueva(e.target.value)} />
          </Campo>
          <Campo etiqueta="Confirmar nueva contraseña">
            <Entrada
              type="password"
              autoComplete="new-password"
              required
              value={confirmacion}
              onChange={(e) => setConfirmacion(e.target.value)}
            />
          </Campo>
          <AlertaError error={error} />
          <Boton type="submit" cargando={enviando}>
            Guardar
          </Boton>
        </form>
      </Tarjeta>
    </div>
  );
}
