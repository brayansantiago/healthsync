import { reactive } from "vue";
import { api, establecerCsrfToken } from "./api";

let promesaCarga = null;

export const sesion = reactive({
  usuario: null,
  cargada: false,

  iniciar(usuario, csrfToken) {
    this.usuario = usuario;
    this.cargada = true;
    if (csrfToken) {
      establecerCsrfToken(csrfToken);
    }
  },

  async cargar(forzar = false) {
    if (this.cargada && !forzar) {
      return this.usuario;
    }
    if (promesaCarga && !forzar) {
      return promesaCarga;
    }
    promesaCarga = api("/auth/yo")
      .then((datos) => {
        this.usuario = datos.usuario;
        establecerCsrfToken(datos.csrf_token || "");
        this.cargada = true;
        return this.usuario;
      })
      .catch(() => {
        this.usuario = null;
        establecerCsrfToken("");
        this.cargada = true;
        return null;
      })
      .finally(() => {
        promesaCarga = null;
      });
    return promesaCarga;
  },

  async salir() {
    await api("/auth/salir", { metodo: "POST" }).catch(() => {});
    this.usuario = null;
    establecerCsrfToken("");
    this.cargada = true;
  },

  activa() {
    return this.usuario !== null;
  },
});
