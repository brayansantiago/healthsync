let csrfTokenActual = "";

export function establecerCsrfToken(token) {
  csrfTokenActual = typeof token === "string" ? token : "";
}

export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje);
    this.estado = estado;
  }
}

export async function api(ruta, { metodo = "GET", cuerpo, formData = null } = {}) {
  const metodoUpper = metodo.toUpperCase();
  const opciones = {
    method: metodoUpper,
    credentials: "include",
    headers: { Accept: "application/json" },
  };

  if (metodoUpper !== "GET" && metodoUpper !== "HEAD" && metodoUpper !== "OPTIONS") {
    if (csrfTokenActual) {
      opciones.headers["X-CSRF-Token"] = csrfTokenActual;
    }
    if (formData instanceof FormData) {
      opciones.body = formData;
    } else if (cuerpo !== undefined) {
      opciones.headers["Content-Type"] = "application/json";
      opciones.body = JSON.stringify(cuerpo);
    }
  }

  const respuesta = await fetch(`/api${ruta}`, opciones);
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    throw new ErrorApi(datos.error || `Error ${respuesta.status}`, respuesta.status);
  }
  return datos;
}
