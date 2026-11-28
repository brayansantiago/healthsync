<script setup>
import { computed, onMounted, ref } from "vue";
import { api } from "@/api";

const roles = ref({});
const formulario = ref({
  nombre: "",
  email: "",
  password: "",
  fecha_nacimiento: "",
  rol: "paciente",
  codigo_referido: "",
  especialidad: "",
  tarifa_consulta: "50",
});
const archivoTarjeta = ref(null);
const mensaje = ref("");
const error = ref("");
const enviando = ref(false);

const rolesPublicos = computed(() =>
  Object.entries(roles.value)
    .filter(([, datos]) => datos.registro_publico)
    .map(([clave, datos]) => ({ clave, etiqueta: datos.etiqueta })),
);

const esProfesional = computed(() => formulario.value.rol === "profesional");

onMounted(async () => {
  try {
    roles.value = (await api("/config")).roles;
    if (rolesPublicos.value.length) {
      formulario.value.rol = rolesPublicos.value[0].clave;
    }
  } catch (e) {
    error.value = e.message;
  }
});

function alSeleccionarArchivo(evento) {
  archivoTarjeta.value = evento.target.files?.[0] || null;
}

async function registrar() {
  mensaje.value = "";
  error.value = "";
  enviando.value = true;
  try {
    let respuesta;
    if (esProfesional.value) {
      const fd = new FormData();
      fd.append("nombre", formulario.value.nombre);
      fd.append("email", formulario.value.email);
      fd.append("password", formulario.value.password);
      fd.append("fecha_nacimiento", formulario.value.fecha_nacimiento);
      fd.append("rol", formulario.value.rol);
      if (formulario.value.codigo_referido) {
        fd.append("codigo_referido", formulario.value.codigo_referido);
      }
      fd.append("especialidad", formulario.value.especialidad);
      fd.append("tarifa_consulta", formulario.value.tarifa_consulta);
      if (archivoTarjeta.value) {
        fd.append("tarjeta_profesional", archivoTarjeta.value);
      }
      respuesta = await api("/auth/registro", { metodo: "POST", formData: fd });
    } else {
      respuesta = await api("/auth/registro", {
        metodo: "POST",
        cuerpo: {
          nombre: formulario.value.nombre,
          email: formulario.value.email,
          password: formulario.value.password,
          fecha_nacimiento: formulario.value.fecha_nacimiento,
          rol: formulario.value.rol,
          codigo_referido: formulario.value.codigo_referido || undefined,
        },
      });
    }
    mensaje.value = `${respuesta.mensaje} Tu código de referido es: ${respuesta.codigo_referido}`;
    formulario.value.password = "";
    archivoTarjeta.value = null;
  } catch (e) {
    error.value = e.message;
  } finally {
    enviando.value = false;
  }
}
</script>

<template>
  <div class="col-md-7 mx-auto">
    <h1 class="h3 mb-3">Crear cuenta en HealthSync</h1>
    <form @submit.prevent="registrar" class="card card-body">
      <div class="row g-3">
        <div class="col-md-6">
          <label class="form-label" for="nombre">Nombre completo</label>
          <input id="nombre" v-model="formulario.nombre" class="form-control" required maxlength="120" />
        </div>
        <div class="col-md-6">
          <label class="form-label" for="email">Correo electrónico</label>
          <input id="email" v-model="formulario.email" type="email" class="form-control" autocomplete="email" required />
        </div>
        <div class="col-md-6">
          <label class="form-label" for="password">Contraseña</label>
          <input
            id="password"
            v-model="formulario.password"
            type="password"
            class="form-control"
            autocomplete="new-password"
            required
            minlength="8"
          />
          <div class="form-text">Mínimo 8 caracteres, incluyendo letras y números.</div>
        </div>
        <div class="col-md-6">
          <label class="form-label" for="fecha_nacimiento">Fecha de nacimiento</label>
          <input id="fecha_nacimiento" v-model="formulario.fecha_nacimiento" type="date" class="form-control" required />
        </div>
        <div class="col-md-6">
          <label class="form-label" for="rol">Tipo de cuenta</label>
          <select id="rol" v-model="formulario.rol" class="form-select">
            <option v-for="rol in rolesPublicos" :key="rol.clave" :value="rol.clave">{{ rol.etiqueta }}</option>
          </select>
        </div>
        <div class="col-md-6">
          <label class="form-label" for="codigo_referido">Código de referido (opcional)</label>
          <input id="codigo_referido" v-model="formulario.codigo_referido" class="form-control" placeholder="Ej. HS-PACIENTE1" />
        </div>

        <template v-if="esProfesional">
          <div class="col-12">
            <hr class="my-1" />
            <p class="small text-secondary mb-2">
              Los profesionales quedan en estado pendiente hasta la validación de sus credenciales (por administrador o bot de verificación).
            </p>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="especialidad">Especialidad médica</label>
            <input id="especialidad" v-model="formulario.especialidad" class="form-control" required maxlength="100" />
          </div>
          <div class="col-md-6">
            <label class="form-label" for="tarifa">Tarifa por consulta (créditos)</label>
            <input id="tarifa" v-model="formulario.tarifa_consulta" type="number" min="1" step="0.01" class="form-control" required />
          </div>
          <div class="col-12">
            <label class="form-label" for="tarjeta">Foto de tarjeta profesional (PNG, JPG o WebP, máx. 5 MB)</label>
            <input
              id="tarjeta"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              class="form-control"
              required
              @change="alSeleccionarArchivo"
            />
            <div class="form-text">Use únicamente imágenes ficticias o de ejemplo. No suba documentos reales.</div>
          </div>
        </template>
      </div>

      <div v-if="mensaje" class="alert alert-success py-2 mt-3">{{ mensaje }}</div>
      <div v-if="error" class="alert alert-danger py-2 mt-3">{{ error }}</div>

      <button class="btn btn-dark mt-3" :disabled="enviando">
        {{ enviando ? "Registrando..." : "Registrarse" }}
      </button>
    </form>
  </div>
</template>
