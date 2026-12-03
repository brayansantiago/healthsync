<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api } from "@/api";
import { sesion } from "@/sesion";

const route = useRoute();
const esPaciente = computed(() => sesion.usuario?.rol === "paciente");
const profesionales = ref([]);
const consultas = ref([]);
const saldo = ref(0);
const mensaje = ref("");
const error = ref("");

const nueva = ref({
  profesional_id: String(route.query.profesional || ""),
  fecha_hora: "",
  motivo: "",
  consentimiento_wearable: true,
});

const consultaActiva = ref(null);
const notasForm = ref({ diagnostico_resumido: "", notas_clinicas: "", estado: "completada" });
const metricasPaciente = ref(null);
const errorMetricas = ref("");

function fechaPorDefecto() {
  // datetime-local trabaja en hora local: se ajusta el desfase para no mostrar la hora UTC.
  const d = new Date(Date.now() + 24 * 60 * 60 * 1000);
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

function fechaLocal(fechaUtc) {
  // El backend guarda y devuelve la hora en UTC sin zona; se muestra en la hora del navegador.
  if (!fechaUtc) return "";
  const d = new Date(String(fechaUtc).endsWith("Z") ? fechaUtc : `${fechaUtc}Z`);
  return Number.isNaN(d.getTime()) ? fechaUtc : d.toLocaleString();
}

async function cargarDatos() {
  error.value = "";
  try {
    const peticiones = [api("/consultas"), api("/creditos")];
    if (esPaciente.value) {
      peticiones.push(api("/directorio"));
    }
    const resultados = await Promise.all(peticiones);
    consultas.value = resultados[0].consultas;
    saldo.value = resultados[1].saldo_creditos;
    if (esPaciente.value) {
      profesionales.value = resultados[2].resultados;
      if (!nueva.value.profesional_id && profesionales.value.length) {
        nueva.value.profesional_id = String(profesionales.value[0].id);
      }
    }
  } catch (e) {
    error.value = e.message;
  }
}

async function agendar() {
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api("/consultas", {
      metodo: "POST",
      cuerpo: {
        profesional_id: Number(nueva.value.profesional_id),
        fecha_hora: new Date(nueva.value.fecha_hora).toISOString(),
        motivo: nueva.value.motivo,
        consentimiento_wearable: nueva.value.consentimiento_wearable,
      },
    });
    mensaje.value = `${resp.mensaje} Costo: ${resp.costo_creditos} créditos.`;
    nueva.value.motivo = "";
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function cambiarConsentimiento(c) {
  mensaje.value = "";
  error.value = "";
  try {
    await api(`/consultas/${c.id}/consentimiento`, {
      metodo: "PATCH",
      cuerpo: { consentimiento_wearable: !c.consentimiento_wearable },
    });
    mensaje.value = "Consentimiento de acceso a métricas wearable actualizado.";
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function cancelar(c) {
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api(`/consultas/${c.id}/cancelar`, { metodo: "POST" });
    mensaje.value = resp.mensaje;
    if (consultaActiva.value?.id === c.id) consultaActiva.value = null;
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

async function abrirAtencion(c) {
  consultaActiva.value = c;
  notasForm.value = {
    diagnostico_resumido: c.diagnostico_resumido || "",
    notas_clinicas: c.notas_clinicas || "",
    estado: c.estado === "agendada" ? "completada" : c.estado,
  };
  metricasPaciente.value = null;
  errorMetricas.value = "";

  if (c.consentimiento_wearable) {
    try {
      metricasPaciente.value = await api(`/consultas/${c.id}/metricas-paciente`);
    } catch (e) {
      errorMetricas.value = e.message;
    }
  } else {
    errorMetricas.value = "El paciente no ha otorgado consentimiento para compartir sus métricas wearable.";
  }
}

async function guardarAtencion() {
  if (!consultaActiva.value) return;
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api(`/consultas/${consultaActiva.value.id}/atender`, {
      metodo: "PATCH",
      cuerpo: notasForm.value,
    });
    mensaje.value = resp.mensaje;
    consultaActiva.value = null;
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(() => {
  nueva.value.fecha_hora = fechaPorDefecto();
  cargarDatos();
});
</script>

<template>
  <div class="col-lg-11 mx-auto">
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h1 class="h3 mb-0">Consultas médicas virtuales</h1>
      <span class="badge text-bg-dark fs-6">Saldo: {{ saldo }} créditos</span>
    </div>

    <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
    <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>

    <div v-if="esPaciente" class="card card-body mb-4">
      <h2 class="h5 mb-3">Agendar nueva consulta</h2>
      <form @submit.prevent="agendar" class="row g-3">
        <div class="col-md-5">
          <label class="form-label small" for="c-prof">Profesional de salud</label>
          <select id="c-prof" v-model="nueva.profesional_id" class="form-select" required>
            <option v-for="p in profesionales" :key="p.id" :value="String(p.id)">
              {{ p.nombre }} — {{ p.especialidad }} ({{ p.tarifa_consulta }} créditos)
            </option>
          </select>
        </div>
        <div class="col-md-4">
          <label class="form-label small" for="c-fecha">Fecha y hora (UTC)</label>
          <input id="c-fecha" v-model="nueva.fecha_hora" type="datetime-local" class="form-control" required />
        </div>
        <div class="col-md-12">
          <label class="form-label small" for="c-motivo">Motivo de la consulta</label>
          <input id="c-motivo" v-model="nueva.motivo" class="form-control" required minlength="5" maxlength="300" />
        </div>
        <div class="col-md-12">
          <div class="form-check">
            <input id="c-cons" v-model="nueva.consentimiento_wearable" type="checkbox" class="form-check-input" />
            <label class="form-check-label small" for="c-cons">
              Autorizo explícitamente al profesional a consultar mi historial de métricas wearable durante esta consulta.
            </label>
          </div>
        </div>
        <div class="col-12">
          <button class="btn btn-dark">Confirmar y pagar consulta</button>
        </div>
      </form>
    </div>

    <div v-if="!esPaciente && consultaActiva" class="card border-dark mb-4">
      <div class="card-header bg-dark text-white d-flex justify-content-between align-items-center">
        <span>Atención clínica — Consulta #{{ consultaActiva.id }} ({{ consultaActiva.paciente_nombre }})</span>
        <button class="btn btn-sm btn-outline-light" @click="consultaActiva = null">Cerrar</button>
      </div>
      <div class="card-body">
        <div class="mb-3">
          <h3 class="h6">Métricas wearable del paciente</h3>
          <div v-if="errorMetricas" class="alert alert-warning py-2 small mb-0">{{ errorMetricas }}</div>
          <div v-else-if="metricasPaciente" class="row g-2">
            <div class="col-sm-3" v-for="(val, key) in metricasPaciente.resumen" :key="key">
              <div class="border rounded p-2 bg-light small">
                <div class="text-secondary">{{ key }}</div>
                <div class="fw-bold">{{ val.valor }} {{ val.unidad }}</div>
                <div class="text-secondary">{{ val.medido_en }}</div>
              </div>
            </div>
            <div v-if="!Object.keys(metricasPaciente.resumen).length" class="small text-secondary">
              El paciente otorgó consentimiento pero aún no tiene lecturas importadas.
            </div>
          </div>
        </div>

        <form @submit.prevent="guardarAtencion">
          <div class="mb-2">
            <label class="form-label small" for="a-diag">Diagnóstico resumido</label>
            <input id="a-diag" v-model="notasForm.diagnostico_resumido" class="form-control" required maxlength="300" />
          </div>
          <div class="mb-2">
            <label class="form-label small" for="a-notas">Notas clínicas</label>
            <textarea id="a-notas" v-model="notasForm.notas_clinicas" rows="3" class="form-control" required maxlength="4000"></textarea>
          </div>
          <div class="mb-3">
            <label class="form-label small" for="a-estado">Estado</label>
            <select id="a-estado" v-model="notasForm.estado" class="form-select" style="max-width: 220px">
              <option value="en_curso">En curso</option>
              <option value="completada">Completada</option>
            </select>
          </div>
          <button class="btn btn-dark">Guardar registro clínico</button>
        </form>
      </div>
    </div>

    <div class="card card-body">
      <h2 class="h5 mb-3">Historial de consultas</h2>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>#</th>
              <th>Fecha (UTC)</th>
              <th>{{ esPaciente ? "Profesional" : "Paciente" }}</th>
              <th>Motivo y registro clínico</th>
              <th>Costo</th>
              <th>Estado</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in consultas" :key="c.id">
              <td>{{ c.id }}</td>
              <td class="small">{{ fechaLocal(c.fecha_hora) }}</td>
              <td>
                <div class="fw-semibold">{{ esPaciente ? c.profesional_nombre : c.paciente_nombre }}</div>
                <div class="small text-secondary" v-if="esPaciente">{{ c.profesional_especialidad }}</div>
              </td>
              <td class="small">
                <div><strong>Motivo:</strong> {{ c.motivo }}</div>
                <div v-if="c.diagnostico_resumido"><strong>Diagnóstico:</strong> {{ c.diagnostico_resumido }}</div>
                <div v-if="c.notas_clinicas" class="text-secondary">{{ c.notas_clinicas }}</div>
                <div class="mt-1">
                  <span class="badge" :class="c.consentimiento_wearable ? 'text-bg-info' : 'text-bg-light border'">
                    Wearable: {{ c.consentimiento_wearable ? "Autorizado" : "Sin consentimiento" }}
                  </span>
                </div>
              </td>
              <td>{{ c.costo_creditos }}</td>
              <td>
                <span class="badge text-bg-secondary text-capitalize">{{ c.estado }}</span>
              </td>
              <td>
                <div class="d-flex flex-column gap-1">
                  <button
                    v-if="esPaciente && c.estado !== 'cancelada'"
                    class="btn btn-outline-secondary btn-sm"
                    @click="cambiarConsentimiento(c)"
                  >
                    {{ c.consentimiento_wearable ? "Revocar wearable" : "Autorizar wearable" }}
                  </button>
                  <button
                    v-if="!esPaciente && (c.estado === 'agendada' || c.estado === 'en_curso')"
                    class="btn btn-dark btn-sm"
                    @click="abrirAtencion(c)"
                  >
                    Atender / Notas
                  </button>
                  <button
                    v-if="c.estado === 'agendada'"
                    class="btn btn-outline-danger btn-sm"
                    @click="cancelar(c)"
                  >
                    Cancelar
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!consultas.length">
              <td colspan="7" class="text-center text-secondary py-3">Sin consultas registradas.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
