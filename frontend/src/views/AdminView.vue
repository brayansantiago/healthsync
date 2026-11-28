<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";

const filtro = ref("pendiente");
const solicitudes = ref([]);
const motivos = ref({});
const mensaje = ref("");
const error = ref("");

async function cargarSolicitudes() {
  error.value = "";
  try {
    solicitudes.value = (await api(`/admin/solicitudes?estado=${encodeURIComponent(filtro.value)}`)).solicitudes;
  } catch (e) {
    error.value = e.message;
  }
}

async function aprobar(id) {
  mensaje.value = "";
  error.value = "";
  try {
    const resp = await api(`/admin/solicitudes/${id}/aprobar`, { metodo: "POST" });
    mensaje.value = resp.mensaje;
    await cargarSolicitudes();
  } catch (e) {
    error.value = e.message;
  }
}

async function rechazar(id) {
  mensaje.value = "";
  error.value = "";
  const motivo = (motivos.value[id] || "").trim();
  if (motivo.length < 5) {
    error.value = "Indique un motivo de rechazo (mínimo 5 caracteres).";
    return;
  }
  try {
    const resp = await api(`/admin/solicitudes/${id}/rechazar`, {
      metodo: "POST",
      cuerpo: { motivo },
    });
    mensaje.value = resp.mensaje;
    await cargarSolicitudes();
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(cargarSolicitudes);
</script>

<template>
  <div class="col-lg-11 mx-auto">
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
      <h1 class="h3 mb-0">Panel de administración — Validación de profesionales</h1>
      <select v-model="filtro" @change="cargarSolicitudes" class="form-select form-select-sm" style="max-width: 220px">
        <option value="pendiente">Pendientes</option>
        <option value="activo">Activos</option>
        <option value="rechazado">Rechazados</option>
        <option value="todos">Todos</option>
      </select>
    </div>

    <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
    <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>

    <div v-if="!solicitudes.length" class="alert alert-light border">
      No hay solicitudes de profesionales en estado "{{ filtro }}".
    </div>

    <div class="row g-3">
      <div class="col-md-6" v-for="s in solicitudes" :key="s.id">
        <div class="card h-100">
          <div class="card-body">
            <div class="d-flex justify-content-between align-items-start mb-2">
              <div>
                <h2 class="h6 mb-0">{{ s.nombre }}</h2>
                <div class="small text-secondary">{{ s.email }}</div>
              </div>
              <span class="badge text-bg-secondary text-capitalize">{{ s.estado }}</span>
            </div>

            <div class="small mb-2">
              <div><strong>Especialidad:</strong> {{ s.especialidad || "Sin especificar" }}</div>
              <div><strong>Fecha nacimiento:</strong> {{ s.fecha_nacimiento || "No registrada" }}</div>
              <div><strong>Tarifa consulta:</strong> {{ s.tarifa_consulta }} créditos</div>
              <div>
                <strong>Documentación:</strong>
                <span :class="s.documentacion_completa ? 'text-success' : 'text-warning'">
                  {{ s.documentacion_completa ? "Completa (elegible para bot C++)" : "Incompleta (revisión manual)" }}
                </span>
              </div>
              <div v-if="s.motivo_rechazo" class="text-danger">
                <strong>Motivo rechazo:</strong> {{ s.motivo_rechazo }}
              </div>
            </div>

            <div v-if="s.tiene_tarjeta_profesional" class="mb-3">
              <div class="small text-secondary mb-1">Tarjeta profesional adjunta:</div>
              <img
                :src="`/api/archivos/tarjeta/${s.id}`"
                alt="Tarjeta profesional"
                class="img-thumbnail"
                style="max-height: 150px"
              />
            </div>
            <div v-else class="small text-muted mb-3">Sin imagen de tarjeta profesional adjunta.</div>

            <div v-if="s.estado === 'pendiente'" class="border-top pt-2">
              <div class="d-flex gap-2 mb-2">
                <button class="btn btn-success btn-sm" @click="aprobar(s.id)">Aprobar y activar</button>
              </div>
              <div class="input-group input-group-sm">
                <input
                  v-model="motivos[s.id]"
                  class="form-control"
                  placeholder="Motivo de rechazo (mín. 5 caracteres)"
                />
                <button class="btn btn-outline-danger" @click="rechazar(s.id)">Rechazar</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
