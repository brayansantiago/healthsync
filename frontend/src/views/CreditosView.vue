<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";

const saldo = ref(0);
const movimientos = ref([]);
const form = ref({ email_destino: "", monto: 10, concepto: "" });
const mensaje = ref("");
const error = ref("");
const enviando = ref(false);

async function cargarDatos() {
  error.value = "";
  try {
    const resp = await api("/creditos");
    saldo.value = resp.saldo_creditos;
    movimientos.value = resp.movimientos;
  } catch (e) {
    error.value = e.message;
  }
}

async function transferir() {
  mensaje.value = "";
  error.value = "";
  enviando.value = true;
  try {
    const resp = await api("/creditos/transferir", {
      metodo: "POST",
      cuerpo: {
        email_destino: form.value.email_destino,
        monto: Number(form.value.monto),
        concepto: form.value.concepto,
      },
    });
    mensaje.value = `${resp.mensaje} Saldo restante: ${resp.saldo_restante} créditos.`;
    form.value = { email_destino: "", monto: 10, concepto: "" };
    await cargarDatos();
  } catch (e) {
    error.value = e.message;
  } finally {
    enviando.value = false;
  }
}

onMounted(cargarDatos);
</script>

<template>
  <div class="col-lg-10 mx-auto">
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h1 class="h3 mb-0">Créditos y transferencias</h1>
      <span class="badge text-bg-dark fs-6">Saldo actual: {{ saldo }} créditos</span>
    </div>

    <div class="card card-body mb-4">
      <h2 class="h5 mb-3">Transferir saldo a otro usuario</h2>
      <form @submit.prevent="transferir" class="row g-3">
        <div class="col-md-5">
          <label class="form-label small" for="t-email">Correo del destinatario</label>
          <input id="t-email" v-model="form.email_destino" type="email" class="form-control" required placeholder="usuario@healthsync.test" />
        </div>
        <div class="col-md-3">
          <label class="form-label small" for="t-monto">Monto (créditos)</label>
          <input id="t-monto" v-model.number="form.monto" type="number" step="0.01" min="0.01" class="form-control" required />
        </div>
        <div class="col-md-4">
          <label class="form-label small" for="t-conc">Concepto</label>
          <input id="t-conc" v-model="form.concepto" class="form-control" maxlength="200" placeholder="Ej. Apoyo para consulta familiar" />
        </div>
        <div class="col-12">
          <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>
          <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
          <button class="btn btn-dark" :disabled="enviando">
            {{ enviando ? "Transfiriendo..." : "Enviar créditos" }}
          </button>
        </div>
      </form>
    </div>

    <div class="card card-body">
      <h2 class="h5 mb-3">Historial de movimientos</h2>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Fecha (UTC)</th>
              <th>Tipo</th>
              <th>Contraparte</th>
              <th>Concepto</th>
              <th class="text-end">Monto</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in movimientos" :key="m.id">
              <td class="small">{{ m.creado_en }}</td>
              <td class="text-capitalize small">{{ m.tipo }}</td>
              <td class="small">
                <span v-if="m.contraparte_nombre">{{ m.contraparte_nombre }} ({{ m.contraparte_email }})</span>
                <span v-else class="text-secondary">Sistema</span>
              </td>
              <td class="small">{{ m.concepto }}</td>
              <td class="text-end fw-semibold" :class="m.direccion === 'entrada' ? 'text-success' : 'text-danger'">
                {{ m.direccion === "entrada" ? "+" : "-" }}{{ m.monto }}
              </td>
            </tr>
            <tr v-if="!movimientos.length">
              <td colspan="5" class="text-center text-secondary py-3">Sin movimientos registrados.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
