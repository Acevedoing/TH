/* Service worker de la PWA. Nunca guarda respuestas de la API: los datos del talento humano
   son personales y deben pedirse siempre al servidor con la sesión vigente. */
const VERSION = "th-v2";
const CASCARON = ["/", "/manifest.webmanifest", "/favicon.png", "/icono-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(CASCARON)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((claves) => Promise.all(claves.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;

  // Navegación: primero la red (versión más reciente); sin conexión, el cascarón guardado.
  if (e.request.mode === "navigate") {
    e.respondWith(
      fetch(e.request)
        .then((r) => {
          const copia = r.clone();
          caches.open(VERSION).then((c) => c.put("/", copia));
          return r;
        })
        .catch(() => caches.match("/")),
    );
    return;
  }

  // Recursos con huella en el nombre (/assets/*): primero la caché.
  if (url.pathname.startsWith("/assets/") || CASCARON.includes(url.pathname)) {
    e.respondWith(
      caches.match(e.request).then(
        (guardada) =>
          guardada ||
          fetch(e.request).then((r) => {
            if (r.ok) {
              const copia = r.clone();
              caches.open(VERSION).then((c) => c.put(e.request, copia));
            }
            return r;
          }),
      ),
    );
  }
});
