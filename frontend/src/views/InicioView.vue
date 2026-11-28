<script setup>
import { sesion } from "@/sesion";
</script>

<template>
  <div class="col-lg-10 mx-auto">
    <div class="p-4 p-md-5 mb-4 bg-light border rounded-3">
      <h1 class="display-6 fw-bold">HealthSync</h1>
      <p class="lead mb-3">
        Plataforma de salud digital con integración de wearables Open mHealth, consultas médicas
        virtuales con consentimiento informado, monitoreo automatizado de alertas y gestión segura de créditos.
      </p>
      <div class="d-flex flex-wrap gap-2" v-if="!sesion.usuario">
        <RouterLink class="btn btn-dark" to="/ingresar">Iniciar sesión</RouterLink>
        <RouterLink class="btn btn-outline-dark" to="/registro">Crear cuenta</RouterLink>
        <RouterLink class="btn btn-outline-secondary" to="/directorio">Explorar profesionales</RouterLink>
      </div>
      <div class="d-flex flex-wrap gap-2" v-else>
        <RouterLink class="btn btn-dark" to="/panel">Ir a mi panel</RouterLink>
        <RouterLink v-if="sesion.usuario.rol === 'paciente'" class="btn btn-outline-dark" to="/wearables">
          Mis wearables
        </RouterLink>
        <RouterLink v-if="sesion.usuario.rol !== 'admin'" class="btn btn-outline-dark" to="/consultas">
          Consultas virtuales
        </RouterLink>
        <RouterLink v-if="sesion.usuario.rol === 'admin'" class="btn btn-outline-dark" to="/admin">
          Validar profesionales
        </RouterLink>
      </div>
    </div>

    <div class="row g-3">
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <h2 class="h6 card-title">Wearables Open mHealth</h2>
            <p class="card-text small text-secondary">
              Vincula dispositivos y normaliza frecuencia cardíaca, pasos, oxigenación y sueño en tu historial personal.
            </p>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <h2 class="h6 card-title">Consultas con consentimiento</h2>
            <p class="card-text small text-secondary">
              Agenda citas virtuales con cobro en créditos, control explícito de tus datos wearable y notas clínicas.
            </p>
          </div>
        </div>
      </div>
      <div class="col-md-4">
        <div class="card h-100">
          <div class="card-body">
            <h2 class="h6 card-title">Alertas y monitoreo continuo</h2>
            <p class="card-text small text-secondary">
              Robots periódicos en C++ validan profesionales y monitorean umbrales de salud cada segundo con avisos por correo.
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
