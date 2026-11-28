<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { sesion } from "@/sesion";

const cuenta = ref(null);
const referidos = ref(null);
const formPerfil = ref({ nombre: "", fecha_nacimiento: "", especialidad: "", tarifa_consulta: 50 });
const mesesCanje = ref(1);
const mensaje = ref("");
const error = ref("");
const msgCanje = ref("");
const errCanje = ref("");

async function cargarTodo() {
  error.value = "";
  try {
    const [respCuenta, respRef] = await Promise.all([
      api(`/cuentas/${sesion.usuario.id}`),
      api("/referidos"),
    ]);
    cuenta.value = respCuenta.cuenta;
    referidos.value = respRef;
    formPerfil.value = {
      nombre: cuenta.value.nombre || "",
      fecha_nacimiento: cuenta.value.fecha_nacimiento || "",
      especialidad: cuenta.value.especialidad || "",
      tarifa_consulta: cuenta.value.tarifa_consulta || 50,
    };
    sesion.iniciar(cuenta.value);
  } catch (e) {
    error.value = e.message;
  }
}

async function guardarPerfil() {
  mensaje.value = "";
  error.value = "";
  try {
    const cuerpo = {
      nombre: formPerfil.value.nombre,
      fecha_nacimiento: formPerfil.value.fecha_nacimiento || undefined,
    };
    if (cuenta.value?.rol === "profesional") {
      cuerpo.especialidad = formPerfil.value.especialidad;
      cuerpo.tarifa_consulta = Number(formPerfil.value.tarifa_consulta);
    }
    const resp = await api(`/cuentas/${sesion.usuario.id}`, { metodo: "PUT", cuerpo });
    cuenta.value = resp.cuenta;
    sesion.iniciar(cuenta.value);
    mensaje.value = "Perfil actualizado correctamente.";
  } catch (e) {
    error.value = e.message;
  }
}

async function canjearPuntos() {
  msgCanje.value = "";
  errCanje.value = "";
  try {
    const resp = await api("/referidos/canjear", {
      metodo: "POST",
      cuerpo: { meses: Number(mesesCanje.value) },
    });
    msgCanje.value = resp.mensaje;
    await cargarTodo();
  } catch (e) {
    errCanje.value = e.message;
  }
}

onMounted(cargarTodo);
</script>

<template>
  <div class="col-lg-10 mx-auto" v-if="cuenta">
    <h1 class="h3 mb-3">Mi panel</h1>

    <div class="row g-3 mb-4">
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <div class="small text-secondary">Rol / Estado</div>
            <div class="h5 mb-0 text-capitalize">{{ cuenta.rol }} ({{ cuenta.estado }})</div>
            <div class="small text-secondary mt-1">{{ cuenta.email }}</div>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <div class="small text-secondary">Saldo disponible</div>
            <div class="h5 mb-0">{{ cuenta.saldo_creditos }} créditos</div>
            <RouterLink v-if="cuenta.rol !== 'admin'" class="small" to="/creditos">Gestionar transferencias</RouterLink>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <div class="small text-secondary">Suscripción Premium</div>
            <div class="h5 mb-0">{{ cuenta.premium_hasta ? `Activa hasta ${cuenta.premium_hasta}` : "Plan estándar" }}</div>
            <div class="small text-secondary mt-1">Puntos de referido: {{ cuenta.puntos_referido }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="row g-4">
      <div class="col-lg-6">
        <div class="card card-body">
          <h2 class="h5 mb-3">Mi perfil</h2>
          <form @submit.prevent="guardarPerfil">
            <div class="mb-3">
              <label class="form-label" for="p-nombre">Nombre</label>
              <input id="p-nombre" v-model="formPerfil.nombre" class="form-control" required maxlength="120" />
            </div>
            <div class="mb-3">
              <label class="form-label" for="p-fnac">Fecha de nacimiento</label>
              <input id="p-fnac" v-model="formPerfil.fecha_nacimiento" type="date" class="form-control" />
            </div>
            <template v-if="cuenta.rol === 'profesional'">
              <div class="mb-3">
                <label class="form-label" for="p-esp">Especialidad</label>
                <input id="p-esp" v-model="formPerfil.especialidad" class="form-control" required />
              </div>
              <div class="mb-3">
                <label class="form-label" for="p-tarifa">Tarifa por consulta (créditos)</label>
                <input id="p-tarifa" v-model="formPerfil.tarifa_consulta" type="number" min="1" step="0.01" class="form-control" required />
              </div>
              <div v-if="cuenta.tiene_tarjeta_profesional" class="mb-3">
                <div class="small text-secondary mb-1">Tarjeta profesional registrada:</div>
                <img
                  :src="`/api/archivos/tarjeta/${cuenta.id}`"
                  alt="Tarjeta profesional"
                  class="img-thumbnail"
                  style="max-height: 140px"
                />
              </div>
            </template>
            <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
            <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
            <button class="btn btn-dark">Guardar cambios</button>
          </form>
        </div>
      </div>

      <div class="col-lg-6" v-if="referidos">
        <div class="card card-body">
          <h2 class="h5 mb-2">Programa de referidos</h2>
          <p class="small text-secondary mb-2">
            Comparte tu código y gana <strong>{{ referidos.puntos_por_referido }} puntos</strong> por cada nuevo usuario activo.
            Canjea <strong>{{ referidos.puntos_por_mes_premium }} puntos</strong> por 1 mes de suscripción premium.
          </p>
          <div class="input-group mb-3">
            <span class="input-group-text">Tu código</span>
            <input class="form-control fw-bold" :value="referidos.codigo_referido" readonly />
          </div>

          <form class="d-flex gap-2 align-items-center mb-3" @submit.prevent="canjearPuntos">
            <input v-model.number="mesesCanje" type="number" min="1" max="12" class="form-control" style="max-width: 90px" />
            <button class="btn btn-outline-dark" :disabled="referidos.puntos_referido < referidos.puntos_por_mes_premium">
              Canjear mes(es) premium
            </button>
          </form>
          <div v-if="msgCanje" class="alert alert-success py-2">{{ msgCanje }}</div>
          <div v-if="errCanje" class="alert alert-danger py-2">{{ errCanje }}</div>

          <h3 class="h6 mt-2">Usuarios referidos ({{ referidos.referidos.length }})</h3>
          <ul class="list-group list-group-flush small mb-3" v-if="referidos.referidos.length">
            <li v-for="(r, idx) in referidos.referidos" :key="idx" class="list-group-item px-0 d-flex justify-content-between">
              <span>{{ r.nombre }} ({{ r.rol }}) — {{ r.estado }}</span>
              <span class="badge text-bg-success">+{{ r.puntos_otorgados }} pts</span>
            </li>
          </ul>
          <p v-else class="small text-secondary">Aún no tienes usuarios referidos.</p>

          <h3 class="h6 mt-2">Historial de canjes</h3>
          <ul class="list-group list-group-flush small" v-if="referidos.canjes.length">
            <li v-for="c in referidos.canjes" :key="c.id" class="list-group-item px-0">
              {{ c.meses_agregados }} mes(es) por {{ c.puntos_usados }} pts (premium hasta {{ c.premium_hasta_resultante }})
            </li>
          </ul>
          <p v-else class="small text-secondary mb-0">Sin canjes registrados.</p>
        </div>
      </div>
    </div>
  </div>
</template>
