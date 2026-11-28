<script setup>
import { computed, onMounted, ref } from "vue";
import { api } from "@/api";
import { sesion } from "@/sesion";

const esPaciente = computed(() => sesion.usuario?.rol === "paciente");
const alertas = ref([]);
const eventos = ref([]);
const profesionales = ref([]);
const nueva = ref({
  esquema: "heart-rate",
  operador: "mayor_que",
  umbral: 120,
  notificar_profesional: false,
  profesional_id: "",
});
const mensaje = ref("");
const error = ref("");

const etiquetas = {
  "heart-rate": "Frecuencia cardíaca (beats/min)",
  "step-count": "Pasos diarios (steps)",
  "oxygen-saturation": "Oxígeno en sangre (%)",
  "sleep-duration": "Horas de sueño (h)",
};

async function cargarDatos() {
  error.value = "";
  try {
    if (esPaciente.value) {
      const [respA, respH, respP] = await Promise.all([
        api("/alertas"),
        api("/alertas/historial"),
        api("/directorio"),
      ]);
      alertas.value = respA.alertas;
      eventos.value = respH.eventos;
      profesionales.value = respP.resultados;
      if (!nueva.value.profesional_id && profesionales.value.length) {
        nueva.value.profesional_id = String(profesionales.value[0].id);
      }
    } else {
      eventos.value = (await api("/alertas/historial")).eventos;
    }
  } catch (e) {
    error.value = e.message;
  }
}

async function crearAlerta() {
  mensaje.value = "";
  error.value = "";
  try {
    const cuerpo = {
      esquema: nueva.value.esquema,
      operador: nueva.value.operador,
      umbral: Number(nueva.value.umbral),
      notificar_profesional: nueva.value.notificar_profesional,
      profesional_id: nueva.value.notificar_profesional ? Number(nueva.value.profesional_id) : null,
    };
    const resp = await api("/alertas", { metodo: "POST", cuerpo });
    mensaje.value = resp.mensaje;
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function alternarAlerta(a) {
  error.value = "";
  try {
    await api(`/alertas/${a.id}`, { metodo: "PATCH", cuerpo: { activa: !a.activa } });
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function eliminarAlerta(id) {
  error.value = "";
  try {
    await api(`/alertas/${id}`, { metodo: "DELETE" });
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(cargarDatos);
</script>

<template>
  <div class="col-lg-10 mx-auto">
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h1 class="h3 mb-0">Alertas de salud programadas</h1>
      <button class="btn btn-outline-dark btn-sm" @click="cargarDatos">Actualizar</button>
    </div>

    <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
    <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>

    <template v-if="esPaciente">
      <div class="card card-body mb-4">
        <h2 class="h5 mb-3">Configurar nueva alerta</h2>
        <form @submit.prevent="crearAlerta" class="row g-3">
          <div class="col-md-4">
            <label class="form-label small" for="al-esq">Métrica</label>
            <select id="al-esq" v-model="nueva.esquema" class="form-select">
              <option v-for="(etq, clave) in etiquetas" :key="clave" :value="clave">{{ etq }}</option>
            </select>
          </div>
          <div class="col-md-4">
            <label class="form-label small" for="al-op">Condición</label>
            <select id="al-op" v-model="nueva.operador" class="form-select">
              <option value="mayor_que">Supera el umbral (&gt;)</option>
              <option value="menor_que">Cae por debajo del umbral (&lt;)</option>
            </select>
          </div>
          <div class="col-md-4">
            <label class="form-label small" for="al-umb">Umbral</label>
            <input id="al-umb" v-model.number="nueva.umbral" type="number" step="0.01" min="0" class="form-control" required />
          </div>
          <div class="col-md-6">
            <div class="form-check mt-2">
              <input id="al-notif" v-model="nueva.notificar_profesional" type="checkbox" class="form-check-input" />
              <label class="form-check-label small" for="al-notif">
                Autorizar notificación por correo a un profesional vinculado
              </label>
            </div>
          </div>
          <div class="col-md-6" v-if="nueva.notificar_profesional">
            <select v-model="nueva.profesional_id" class="form-select form-select-sm" required>
              <option v-for="p in profesionales" :key="p.id" :value="String(p.id)">
                {{ p.nombre }} ({{ p.especialidad }})
              </option>
            </select>
          </div>
          <div class="col-12">
            <button class="btn btn-dark">Guardar alerta</button>
          </div>
        </form>
      </div>

      <div class="card card-body mb-4">
        <h2 class="h5 mb-3">Mis reglas de alerta</h2>
        <div class="table-responsive">
          <table class="table table-sm align-middle mb-0">
            <thead>
              <tr>
                <th>Métrica</th>
                <th>Regla</th>
                <th>Profesional autorizado</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in alertas" :key="a.id">
                <td>{{ etiquetas[a.esquema] || a.esquema }}</td>
                <td>{{ a.operador === "mayor_que" ? ">" : "<" }} {{ a.umbral }}</td>
                <td class="small">{{ a.notificar_profesional ? a.profesional_nombre : "Solo paciente" }}</td>
                <td>
                  <span class="badge" :class="a.activa ? 'text-bg-success' : 'text-bg-secondary'">
                    {{ a.activa ? "Activa" : "Pausada" }}
                  </span>
                </td>
                <td class="d-flex gap-1">
                  <button class="btn btn-outline-dark btn-sm" @click="alternarAlerta(a)">
                    {{ a.activa ? "Pausar" : "Activar" }}
                  </button>
                  <button class="btn btn-outline-danger btn-sm" @click="eliminarAlerta(a.id)">Eliminar</button>
                </td>
              </tr>
              <tr v-if="!alertas.length">
                <td colspan="5" class="text-center text-secondary py-3">Sin reglas configuradas.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <div class="card card-body">
      <h2 class="h5 mb-3">Historial de alertas disparadas por el robot monitor (C++, cada 1 s)</h2>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Fecha (UTC)</th>
              <th v-if="!esPaciente">Paciente</th>
              <th>Métrica</th>
              <th>Valor registrado</th>
              <th>Regla</th>
              <th>Notificaciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in eventos" :key="e.id">
              <td class="small">{{ e.disparada_en }}</td>
              <td v-if="!esPaciente">{{ e.paciente_nombre }}</td>
              <td>{{ e.esquema }}</td>
              <td class="fw-bold text-danger">{{ e.valor_registrado }} {{ e.unidad }}</td>
              <td class="small">{{ e.operador === "mayor_que" ? ">" : "<" }} {{ e.umbral }}</td>
              <td class="small">
                Paciente{{ e.notificado_profesional ? ` + ${e.profesional_nombre}` : "" }}
              </td>
            </tr>
            <tr v-if="!eventos.length">
              <td :colspan="esPaciente ? 5 : 6" class="text-center text-secondary py-3">
                Aún no se han disparado alertas.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
