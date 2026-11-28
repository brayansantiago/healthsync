<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";

const dispositivos = ref([]);
const resumen = ref({});
const metricas = ref([]);
const filtroEsquema = ref("");
const diasSync = ref(3);
const nuevoDisp = ref({ nombre_dispositivo: "", fabricante: "", identificador_externo: "" });
const mensaje = ref("");
const error = ref("");
const sincronizando = ref(false);

const etiquetas = {
  "heart-rate": "Frecuencia cardíaca",
  "step-count": "Pasos diarios",
  "oxygen-saturation": "Oxígeno en sangre",
  "sleep-duration": "Horas de sueño",
};

async function cargarDatos() {
  error.value = "";
  try {
    const query = filtroEsquema.value ? `?esquema=${encodeURIComponent(filtroEsquema.value)}` : "";
    const [respDisp, respMet] = await Promise.all([
      api("/wearables/dispositivos"),
      api(`/wearables/metricas${query}`),
    ]);
    dispositivos.value = respDisp.dispositivos;
    resumen.value = respMet.resumen;
    metricas.value = respMet.metricas;
  } catch (e) {
    error.value = e.message;
  }
}

async function vincular() {
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api("/wearables/dispositivos", { metodo: "POST", cuerpo: nuevoDisp.value });
    mensaje.value = resp.mensaje;
    nuevoDisp.value = { nombre_dispositivo: "", fabricante: "", identificador_externo: "" };
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function desvincular(id) {
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api(`/wearables/dispositivos/${id}`, { metodo: "DELETE" });
    mensaje.value = resp.mensaje;
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function sincronizar() {
  mensaje.value = "";
  error.value = "";
  sincronizando.value = true;
  try {
    const resp = await api("/wearables/sincronizar", {
      metodo: "POST",
      cuerpo: { dias: Number(diasSync.value) },
    });
    mensaje.value = `${resp.mensaje} Recibidas: ${resp.recibidas}, nuevas importadas: ${resp.nuevas_importadas}.`;
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  } finally {
    sincronizando.value = false;
  }
}

onMounted(cargarDatos);
</script>

<template>
  <div class="col-lg-10 mx-auto">
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
      <h1 class="h3 mb-0">Dispositivos wearables y métricas Open mHealth</h1>
      <div class="d-flex align-items-center gap-2">
        <label class="small text-secondary" for="dias-sync">Días:</label>
        <input id="dias-sync" v-model.number="diasSync" type="number" min="1" max="30" class="form-control form-control-sm" style="width: 75px" />
        <button class="btn btn-dark btn-sm" @click="sincronizar" :disabled="sincronizando">
          {{ sincronizando ? "Sincronizando..." : "Sincronizar Open mHealth" }}
        </button>
      </div>
    </div>

    <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
    <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>

    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-lg-3" v-for="(titulo, clave) in etiquetas" :key="clave">
        <div class="card h-100">
          <div class="card-body">
            <div class="small text-secondary">{{ titulo }}</div>
            <div class="h4 mb-1" v-if="resumen[clave]">
              {{ resumen[clave].valor }} <span class="fs-6 text-secondary">{{ resumen[clave].unidad }}</span>
            </div>
            <div class="text-secondary small" v-else>Sin lecturas</div>
            <div class="small text-secondary" v-if="resumen[clave]">{{ resumen[clave].medido_en }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="row g-4 mb-4">
      <div class="col-lg-5">
        <div class="card card-body">
          <h2 class="h6 mb-3">Vincular nuevo dispositivo</h2>
          <form @submit.prevent="vincular">
            <div class="mb-2">
              <label class="form-label small" for="d-nom">Nombre del dispositivo</label>
              <input id="d-nom" v-model="nuevoDisp.nombre_dispositivo" class="form-control form-control-sm" required placeholder="Ej. Watch Pulse 5" />
            </div>
            <div class="mb-2">
              <label class="form-label small" for="d-fab">Fabricante</label>
              <input id="d-fab" v-model="nuevoDisp.fabricante" class="form-control form-control-sm" required placeholder="Ej. HealthWear" />
            </div>
            <div class="mb-3">
              <label class="form-label small" for="d-ext">ID de serie / externo</label>
              <input id="d-ext" v-model="nuevoDisp.identificador_externo" class="form-control form-control-sm" required placeholder="Ej. SN-994821" />
            </div>
            <button class="btn btn-outline-dark btn-sm">Vincular dispositivo</button>
          </form>
        </div>
      </div>

      <div class="col-lg-7">
        <div class="card card-body h-100">
          <h2 class="h6 mb-3">Mis dispositivos vinculados</h2>
          <ul class="list-group list-group-flush small" v-if="dispositivos.length">
            <li v-for="d in dispositivos" :key="d.id" class="list-group-item px-0 d-flex justify-content-between align-items-center">
              <div>
                <div class="fw-semibold">{{ d.nombre_dispositivo }} ({{ d.fabricante }})</div>
                <div class="text-secondary">
                  ID: {{ d.identificador_externo }} ·
                  {{ d.activo ? "Activo" : "Desvinculado" }}
                  <span v-if="d.ultima_sincronizacion">· Última sync: {{ d.ultima_sincronizacion }}</span>
                </div>
              </div>
              <button v-if="d.activo" class="btn btn-outline-danger btn-sm" @click="desvincular(d.id)">
                Desvincular
              </button>
            </li>
          </ul>
          <p v-else class="small text-secondary mb-0">No tienes dispositivos vinculados.</p>
        </div>
      </div>
    </div>

    <div class="card card-body">
      <div class="d-flex justify-content-between align-items-center mb-3">
        <h2 class="h6 mb-0">Historial de métricas almacenadas</h2>
        <select v-model="filtroEsquema" @change="cargarDatos" class="form-select form-select-sm" style="max-width: 240px">
          <option value="">Todas las métricas</option>
          <option v-for="(titulo, clave) in etiquetas" :key="clave" :value="clave">{{ titulo }}</option>
        </select>
      </div>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Métrica</th>
              <th>Valor</th>
              <th>Fecha de medición (UTC)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in metricas" :key="m.id">
              <td>{{ etiquetas[m.esquema] || m.esquema }}</td>
              <td class="fw-semibold">{{ m.valor }} {{ m.unidad }}</td>
              <td class="small text-secondary">{{ m.medido_en }}</td>
            </tr>
            <tr v-if="!metricas.length">
              <td colspan="3" class="text-center text-secondary py-3">Sin métricas registradas todavía.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
