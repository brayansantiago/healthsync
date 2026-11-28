<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "@/api";
import { sesion } from "@/sesion";

const route = useRoute();
const router = useRouter();
const termino = ref(String(route.query.q || ""));
const buscado = ref("");
const resultados = ref([]);
const error = ref("");

async function buscar() {
  error.value = "";
  router.replace({ query: termino.value ? { q: termino.value } : {} });
  try {
    resultados.value = (await api(`/directorio?q=${encodeURIComponent(termino.value)}`)).resultados;
    buscado.value = termino.value;
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(buscar);
</script>

<template>
  <div class="col-lg-9 mx-auto">
    <h1 class="h3 mb-3">Directorio de profesionales de salud</h1>
    <form class="d-flex gap-2 mb-3" @submit.prevent="buscar">
      <input v-model="termino" class="form-control" placeholder="Buscar por nombre o especialidad" />
      <button class="btn btn-dark">Buscar</button>
    </form>

    <p v-if="buscado" class="text-secondary">
      Resultados para: <strong>{{ buscado }}</strong>
    </p>
    <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>

    <div v-if="!resultados.length && !error" class="alert alert-light border">
      No se encontraron profesionales activos con ese criterio.
    </div>

    <div class="list-group">
      <div
        v-for="prof in resultados"
        :key="prof.id"
        class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2"
      >
        <div>
          <div class="fw-semibold">{{ prof.nombre }}</div>
          <div class="small text-secondary">{{ prof.especialidad }}</div>
        </div>
        <div class="d-flex align-items-center gap-3">
          <span class="badge text-bg-light border">{{ prof.tarifa_consulta }} créditos / consulta</span>
          <RouterLink
            v-if="sesion.usuario?.rol === 'paciente'"
            class="btn btn-sm btn-dark"
            :to="{ name: 'consultas', query: { profesional: prof.id } }"
          >
            Agendar
          </RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
