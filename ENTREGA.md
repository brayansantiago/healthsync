# Ficha de entrega

## Datos del grupo

- **Integrantes:** Sebastián Andrés González, Jorge Eduardo Díaz, Brayan Santiago Chaparro, Jorge Ivan Figueroa
- **Caso:** `healthsync`
- **Versión entregada:** Fase 1
- **Fecha:** 2026-11-28

## Cómo levantar la aplicación

Seguir `GUIA_AUDITOR.md`:

```bash
cp .env.example .env
docker compose down -v
docker compose up --build
```

- Aplicación web: [http://localhost:8081](http://localhost:8081) (configurable mediante `WEB_PORT` en `.env`)
- Correos (Mailpit): [http://localhost:8025](http://localhost:8025)

## Cuentas de prueba

Todas las cuentas de prueba usan la contraseña `SEED_PASSWORD` del `.env`, salvo el administrador, que usa `ADMIN_PASSWORD`.

| Rol | Correo | Datos semilla asociados |
|---|---|---|
| admin | `admin@healthsync.test` | Acceso al panel `/admin` para aprobar o rechazar solicitudes de profesionales. |
| paciente | `paciente1@healthsync.test` | Saldo: 500 créditos, 200 puntos de referido, código `HS-PACIENTE1`, wearable `VitalSync Watch Pro`, 5 métricas iniciales, 1 consulta completada, 1 consulta agendada con consentimiento y 1 alerta configurada. |
| paciente | `paciente2@healthsync.test` | Saldo: 500 créditos, código `HS-PACIENTE2` (referido de `paciente1`), wearable `PulseFit Band 4`. |
| profesional | `profesional1@healthsync.test` | Cardiología, tarifa 60 créditos, saldo 100 créditos, tarjeta profesional de ejemplo, 1 consulta completada. |
| profesional | `profesional2@healthsync.test` | Medicina Interna, tarifa 45 créditos, saldo 100 créditos, tarjeta profesional de ejemplo, 1 consulta agendada con consentimiento de `paciente1`. |
| profesional (pendiente) | `pendiente.manual@healthsync.test` | Solicitud pendiente con documentación incompleta para probar aprobación o rechazo manual desde `/admin`. |

## Cómo probar rápidamente los robots C++ y Mailpit

1. **Mailpit**: abra `http://localhost:8025`. Todos los correos de registro, validación, consultas, alertas y transferencias llegan allí.
2. **Robot monitor de alertas (`worker-monitor`, cada 1 s)**: inicie sesión como `paciente1@healthsync.test`, vaya a **Alertas** (`/alertas`), cree una alerta con `heart-rate` `mayor_que` `50` autorizando a `Dra. Ana Martínez`, espere ~2 segundos y pulse **Actualizar**. Verá el evento en el historial y ambos correos en Mailpit (`docker compose logs -f worker-monitor`).
3. **Robot validador (`worker-validador`, cada 60 s)**: en **Registrarse** (`/registro`), cree un **Profesional de salud** con todos los campos y una imagen ficticia `.png`/`.jpg` de tarjeta profesional. En máximo 60 segundos el robot activará la cuenta, enviará el correo a Mailpit y la publicará en `/directorio` (`docker compose logs -f worker-validador`).

## Estado de los módulos

| Módulo | Estado | Observaciones |
|---|---|---|
| Registro y verificación de usuarios (20 %) | completo | Registro de pacientes y profesionales, tarjeta profesional, panel `/admin`, referidos con canje premium y bot validador en C++. |
| Sincronización de dispositivos wearables (10 %) | completo | Vinculación de dispositivos e importación normalizada de las 4 métricas desde Open mHealth (`mock-api`). |
| Consultas médicas virtuales (30 %) | completo | Directorio, agenda, cobro en créditos, consentimiento wearable, notas clínicas, cancelación con reembolso e historial. |
| Alertas de salud programadas (30 %) | completo | Reglas por métrica y umbral, notificación a paciente y profesional autorizado, y robot monitor en C++. |
| Transferencias de crédito (10 %) | completo | Saldos, transferencias entre usuarios activos e historial de movimientos. |

## Limitaciones conocidas

Ninguna limitación funcional conocida. El envío de correos y los datos de wearables operan con los simuladores locales incluidos (`mailpit` y `mock-api`).
