<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "@/api";
import { sesion } from "@/sesion";

const router = useRouter();
const email = ref("");
const password = ref("");
const error = ref("");
const cargando = ref(false);

async function ingresar() {
  error.value = "";
  cargando.value = true;
  try {
    const datos = await api("/auth/ingresar", {
      metodo: "POST",
      cuerpo: { email: email.value, password: password.value },
    });
    sesion.iniciar(datos.usuario, datos.csrf_token);
    router.push({ name: datos.usuario.rol === "admin" ? "admin" : "panel" });
  } catch (e) {
    error.value = e.message;
  } finally {
    cargando.value = false;
  }
}
</script>

<template>
  <div class="col-md-5 mx-auto">
    <h1 class="h3 mb-3">Ingresar a HealthSync</h1>
    <form @submit.prevent="ingresar" class="card card-body">
      <div class="mb-3">
        <label class="form-label" for="email">Correo electrónico</label>
        <input id="email" v-model="email" type="email" class="form-control" autocomplete="username" required />
      </div>
      <div class="mb-3">
        <label class="form-label" for="password">Contraseña</label>
        <input id="password" v-model="password" type="password" class="form-control" autocomplete="current-password" required />
      </div>
      <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
      <button class="btn btn-dark w-100" :disabled="cargando">
        {{ cargando ? "Ingresando..." : "Ingresar" }}
      </button>
    </form>
  </div>
</template>
