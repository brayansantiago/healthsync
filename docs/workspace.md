# Identificación y análisis de vulnerabilidades reportadas

Documento de trabajo correspondiente al punto **1.2** de [roadmap.md](./roadmap.md), elaborado a partir de la matriz consolidada en [matriz riesgos.md](./matriz%20riesgos.md) y **verificado directamente contra el código fuente del repositorio**.

## Alcance y criterios de clasificación

- **Fuente analizada:** 9 hallazgos y observaciones (`H01`–`H09`) obtenidos mediante análisis estático (SonarQube), dinámico (OWASP ZAP 2.17.1 y Burp Proxy/Repeater), revisión manual de código/configuración e inspección de logs.
- **Estado de confirmación:** Se distinguen hallazgos **confirmados** en código, configuración o ejecución; hallazgos **potenciales** que requieren verificación dinámica (`H01`, `H06`); y una **incidencia operativa** sin vulnerabilidad explotable demostrada (`H09`).
- **Criterio de criticidad:** La severidad reportada es **cualitativa** (Alta, Media, Baja, Informativa) basada en exposición e impacto CID (Confidencialidad, Integridad, Disponibilidad), sin asignación de puntaje CVSS numérico ante ausencia de explotación confirmada.

---

## Matriz resumen de vulnerabilidades, características, criticidad e implicaciones

| ID | Vulnerabilidad / Observación | Clasificación (OWASP / CWE) | Estado (según informe y código) | Severidad | Prioridad inicial | Impacto CID principal |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **H02** | Credenciales semilla predeterminadas en código fuente | A07:2021 / CWE-798 | Confirmado en código (incluye `ADMIN_PASSWORD` adicional) | **Alta** | P1 | Confidencialidad e Integridad |
| **H05** | Transporte HTTP en claro y cookie de sesión sin atributo `Secure` | A02:2021 / CWE-319, CWE-614 | Confirmado en configuración y código | **Alta (condicional)** | P1 producción | Confidencialidad e Integridad |
| **H06** | Ausencia de revocación de sesión en servidor tras cierre de sesión | A07:2021 / CWE-613 | Confirmado en código; *replay* pendiente de prueba dinámica | **Alta (potencial)** | P1 verificar | Confidencialidad e Integridad |
| **H01** | Protección CSRF personalizada / alerta S4502 | A01:2021 / CWE-352 | Control presente en código; pendiente verificación dinámica | **Media (potencial)** | P1 verificar | Integridad |
| **H03** | Contenedor Nginx sin usuario no privilegiado (`USER`) | A05:2021 / CWE-250 | Confirmado por configuración | **Media** | P2 | Integridad y Confidencialidad |
| **H04** | Política CSP permisiva (`unsafe-inline`) y cabeceras duplicadas | A05:2021 / CWE-693 | Confirmado en código y configuración (`server_tokens off` ya activo) | **Media** | P2 | Integridad |
| **H07** | Limitación de intentos de autenticación en memoria por proceso | A07:2021 / CWE-307 | Confirmado por diseño y código | **Media** | P2 | Confidencialidad |
| **H08** | Validación insuficiente de token Bearer en servicio simulador | A07:2021 / CWE-287 | Confirmado por código (interno) | **Baja** | P3 | Confidencialidad (datos sintéticos) |
| **H09** | Respuestas HTTP 401 recurrentes en workers internos | Incidencia operativa (sin CWE) | Confirmada lógica de rechazo en código; requiere logs de entorno | **Informativa** | P1 diagnóstico | Disponibilidad operativa |

---

## Resumen de discrepancias y hallazgos adicionales detectados al verificar el código

1. **Rutas y nombres de archivo corregidos respecto a `matriz riesgos.md`:**
   - En `H06`, el archivo real es `backend/app/controllers/auth.py` (no `backend/app/routes/auth.py`).
   - En `H08`, el archivo real es `docker-compose.yml` (no `dockercompose.yml`).
   - En `H04`, el encabezado HTTP en el código es `X-Frame-Options` (no `XFrame-Options`).
2. **Credenciales adicionales por defecto (`H02`):** Además de `SEED_PASSWORD` en `backend/app/seed.py:180`, la línea `195` define una contraseña fija de respaldo para `ADMIN_PASSWORD`, y `docker-compose.yml:10,47,66` define un valor por defecto para `MYSQL_PASSWORD`.
3. **Aclaración sobre `Server: nginx` (`H04`):** `frontend/nginx.conf:4` ya incluye `server_tokens off;`, por lo que Nginx no expone su número de versión (solo el nombre genérico `Server: nginx`, estándar en Nginx sin módulos de terceros). Asimismo, se confirmaron **7 usos puntuales** de `style="..."` en vistas Vue que hoy obligan a mantener `style-src 'self' 'unsafe-inline'`.
4. **Cobertura CSRF verificada (`H01`):** Todas las rutas mutantes de usuarios autenticados en `backend/app/controllers/*.py` pasan por `@app.before_request proteger_csrf` (`backend/app/__init__.py:34-36`), reforzado por `SESSION_COOKIE_SAMESITE = "Lax"` (`backend/app/config.py:127`) y CORS vacío por defecto (`CORS_ALLOWED_ORIGINS`).
5. **Contexto de código para `H09`:** `backend/app/controllers/internas.py:20-24` devuelve HTTP `401` si `WORKER_TOKEN` está vacío en `backend` o no coincide exactamente con `X-Internal-Token`. En `docker-compose.yml`, `backend` usa `env_file: .env`, mientras los workers dependen de interpolación `${WORKER_TOKEN}` sin `env_file`.

---

## Detalle por nivel de criticidad (verificado en código)

### 1. Criticidad Alta (confirmada, condicional y potencial)

#### H02 — Credenciales semilla predeterminadas en código fuente
- **Clasificación y criticidad:** `OWASP A07:2021` / `CWE-798` | Severidad **Alta** | Prioridad `P1` | **Confirmado en código**.
- **Características:**
  - **Ubicación verificada:** `backend/app/seed.py:180` (`os.environ.get("SEED_PASSWORD", "PruebaHealthSync2026!")`), `backend/app/seed.py:195` (`os.environ.get("ADMIN_PASSWORD", "AdminHealthSync2026!")`), `docker-compose.yml:10, 38-56, 74-75` (`seed` se ejecuta automáticamente antes de `backend`, y `MYSQL_PASSWORD` usa un valor por defecto), `.env.example:4-13` y `ENTREGA.md:23-34`.
  - **Causa técnica:** El script `seed.py` mantiene contraseñas fijas como respaldo (*fallback*) tanto para cuentas de prueba como para la cuenta administrativa cuando no se inyectan variables de entorno, y Compose ejecuta el sembrado automáticamente al levantar el stack.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** En un despliegue compartido o de producción donde no se sobrescriban `SEED_PASSWORD` / `ADMIN_PASSWORD` o siga activo el servicio `seed`, un atacante con acceso al repositorio o conocimiento de las credenciales predeterminadas puede autenticarse en `POST /api/auth/ingresar` como administrador o profesional sin fuerza bruta.
  - **Impacto CID:** Compromiso directo de la **confidencialidad** e **integridad** de cuentas administrativas, datos clínicos de pacientes y saldos de créditos.

#### H05 — Transporte HTTP en claro y cookie de sesión sin atributo `Secure`
- **Clasificación y criticidad:** `OWASP A02:2021` / `CWE-319`, `CWE-614` | Severidad **Alta (condicional a despliegue)** | Prioridad `P1 producción` | **Confirmado en código y configuración**.
- **Características:**
  - **Ubicación verificada:** `backend/app/config.py:125-128` (`SESSION_COOKIE_NAME = "hs_sesion"`, `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = "Lax"`, `SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"`), `frontend/nginx.conf:1-2` (`listen 80;`) y `docker-compose.yml:121` (`127.0.0.1:${WEB_PORT:-8081}:80`).
  - **Causa técnica:** `SESSION_COOKIE_SECURE` queda en `False` por defecto y Nginx solo sirve por HTTP sin terminación TLS. En entorno local el puerto está enlazado a `127.0.0.1`, pero la aplicación carece de configuración HTTPS obligatoria.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Si la aplicación se expone fuera de loopback (`127.0.0.1`) sin terminación TLS obligatoria y con `SESSION_COOKIE_SECURE=false`, un atacante en la misma red o en posición *Man-in-the-Middle* puede interceptar en texto claro credenciales enviadas a `POST /api/auth/ingresar` y la cookie `hs_sesion`, logrando secuestro completo de sesión.
  - **Impacto CID:** Pérdida de **confidencialidad** e **integridad** sobre credenciales, sesiones activas, datos clínicos y operaciones de créditos.

#### H06 — Ausencia de revocación de sesión en servidor tras cierre de sesión
- **Clasificación y criticidad:** `OWASP A07:2021` / `CWE-613` | Severidad **Alta (potencial)** | Prioridad `P1 verificar` | **Confirmado en código; *replay* pendiente de prueba dinámica**.
- **Características:**
  - **Ubicación verificada:** `backend/app/controllers/auth.py:193-196, 201-204`, `backend/app/config.py:111-116, 129` (`PERMANENT_SESSION_LIFETIME = timedelta(hours=8)`) y `backend/app/services/seguridad.py:82-106`.
  - **Causa técnica:** El endpoint `POST /api/auth/salir` ejecuta únicamente `session.clear()`. Al usar la sesión estándar de Flask basada en cookie firmada en cliente (`hs_sesion`) con duración de 8 horas (`session.permanent = True`), no existe identificador de sesión (`jti`/`sid`) ni lista de revocación en servidor. La única invalidación del lado servidor ocurre si la cuenta pasa a estado distinto de `activo` (`seguridad.py:100`) o si cambia `SECRET_KEY` (si se autogenera al reiniciar, `config.py:114-115`).
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Un atacante que obtenga copia de `hs_sesion` antes del cierre de sesión (p. ej., equipo compartido o intercepción HTTP) podría reenviarla después de `POST /api/auth/salir`; al permanecer válida su firma criptográfica hasta su expiración, el servidor aceptaría la sesión como legítima.
  - **Impacto CID:** Compromiso de **confidencialidad** e **integridad** por acceso no autorizado persistente tras el cierre voluntario de sesión.

---

### 2. Criticidad Media (confirmada y potencial)

#### H01 — Protección CSRF personalizada y alerta S4502
- **Clasificación y criticidad:** `OWASP A01:2021` / `CWE-352` | Severidad **Media (potencial)** | Prioridad `P1 verificar` | **Control confirmado en código; pendiente verificación dinámica**.
- **Características:**
  - **Ubicación verificada:** `backend/app/__init__.py:16, 34-36`, `backend/app/services/seguridad.py:47-60`, `backend/app/controllers/*.py`, `frontend/src/api.js:22-25` y `mock-api/app.py:16, 40-46`.
  - **Causa técnica:** `proteger_csrf` ejecuta `validar_csrf_peticion()` en `@app.before_request`, validando `X-CSRF-Token` mediante `hmac.compare_digest` para toda petición mutante con sesión activa (`"id_cuenta" in session`), excluyendo únicamente `GET`, `HEAD`, `OPTIONS`, `/api/internal/*` (protegidas por `X-Internal-Token`), `/api/auth/ingresar` y `/api/auth/registro`. Las rutas mutantes autenticadas de todos los controladores quedan cubiertas, y `mock-api` solo expone endpoints `GET` sin cookies. La alerta `python:S4502` responde a que SonarQube no reconoce el mecanismo personalizado en reemplazo de `Flask-WTF`.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Únicamente si existiera una ruta mutante con efecto de sesión excluida indebidamente o un debilitamiento futuro de `SameSite=Lax` / CORS (`CORS_ALLOWED_ORIGINS`), un atacante podría inducir al usuario autenticado a enviar solicitudes forjadas aprovechando `hs_sesion`.
  - **Impacto CID:** Afectación potencial a la **integridad** de operaciones clínicas, consentimientos y transferencias de créditos sin autorización del usuario.

#### H03 — Contenedor Nginx sin usuario no privilegiado
- **Clasificación y criticidad:** `OWASP A05:2021` / `CWE-250` | Severidad **Media** | Prioridad `P2` | **Confirmado por configuración**.
- **Características:**
  - **Ubicación verificada:** `frontend/Dockerfile:8-11` (`FROM nginx:1.30-alpine`, `EXPOSE 80`) frente a `backend/Dockerfile:8-9, 22` (que sí implementa `USER appuser`) y `docker-compose.yml:118-127` (aplica `no-new-privileges:true`, pero sin usuario no privilegiado en Nginx).
  - **Causa técnica:** La imagen del frontend no declara `USER` no privilegiado y escucha en el puerto privilegiado `80`, incumpliendo el principio de mínimo privilegio.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Ante una vulnerabilidad futura en Nginx o en la configuración del proxy inverso que habilite ejecución de comandos o escritura arbitraria, el atacante obtendría privilegios de `root` dentro del contenedor, facilitando manipular el frontend servido, capturar tráfico hacia el backend o pivotar hacia la red interna de Compose.
  - **Impacto CID:** Compromiso de la **integridad** de archivos estáticos y del proxy, y de la **confidencialidad** del tráfico enrutado por Nginx.

#### H04 — Política CSP permisiva para estilos y cabeceras duplicadas
- **Clasificación y criticidad:** `OWASP A05:2021` / `CWE-693` | Severidad **Media** | Prioridad `P2` | **Confirmado en código y configuración**.
- **Características:**
  - **Ubicación verificada:** `frontend/nginx.conf:4, 11-15`, `backend/app/__init__.py:40-42` y 7 atributos `style="..."` en vistas Vue (`AdminView.vue:59, 107`, `ConsultasView.vue:232`, `PanelView.vue:137, 161`, `WearablesView.vue:90, 163`).
  - **Causa técnica:** `Content-Security-Policy` define `style-src 'self' 'unsafe-inline'` (mientras `script-src` permanece en `'self'`). Además, tanto Nginx (`add_header ... always`) como Flask (`setdefault`) emiten `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy` en respuestas `/api/*`, provocando duplicidad. Por otro lado, `server_tokens off;` (`nginx.conf:4`) ya oculta la versión de Nginx.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Si un atacante logra inyectar HTML o atributos de estilo en alguna vista de Vue 3, `style-src 'unsafe-inline'` habilita inyección CSS (*UI redressing*, ocultamiento de avisos o exfiltración lateral mediante selectores de atributos y peticiones externas), debilitando la defensa en profundidad frente a XSS (no confirma XSS explotable).
  - **Impacto CID:** Riesgo sobre la **integridad** de la interfaz de usuario y reducción de barreras de contención en el navegador.

#### H07 — Limitación de intentos de autenticación en memoria por proceso
- **Clasificación y criticidad:** `OWASP A07:2021` / `CWE-307` | Severidad **Media** | Prioridad `P2` | **Confirmado por diseño y código**.
- **Características:**
  - **Ubicación verificada:** `backend/app/services/seguridad.py:15-16, 63-79`, `backend/gunicorn.conf.py:2-3` (`workers = 2`, `threads = 2`) y `backend/app/controllers/auth.py:41, 169-171` (12 intentos cada 300 s por `ip_cliente():email` en login; 15 cada 300 s por IP en registro).
  - **Causa técnica:** `_VENTANAS_RL` reside en memoria local de cada proceso Python. Con 2 workers independientes de Gunicorn, los contadores no se comparten entre procesos y se pierden al reiniciar el contenedor. Además, la clave en login incluye el correo, por lo que no existe bloqueo por IP frente a rotación de cuentas (*password spraying*).
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** En ataques de fuerza bruta o *credential stuffing* contra `POST /api/auth/ingresar`, las peticiones concurrentes se reparten entre los workers de Gunicorn —duplicando en la práctica el umbral efectivo por cuenta— o se reinician ante caídas/reinicios del servicio.
  - **Impacto CID:** Riesgo sobre la **confidencialidad** de cuentas frente a adivinación automatizada de contraseñas (sin fuerza bruta exitosa acreditada en laboratorio).

---

### 3. Criticidad Baja

#### H08 — Validación insuficiente de token Bearer en servicio simulador
- **Clasificación y criticidad:** `OWASP A07:2021` / `CWE-287` | Severidad **Baja** | Prioridad `P3` | **Confirmado por código (interno)**.
- **Características:**
  - **Ubicación verificada:** `mock-api/app.py:30-37`, `docker-compose.yml:32-36` y `backend/app/services/api_externa.py:12-17`.
  - **Causa técnica:** El simulador de Open mHealth únicamente verifica que el encabezado `Authorization` comience con `Bearer ` y tenga longitud mayor al prefijo (`len(encabezado) <= len("Bearer ")`), sin compararlo contra `EXTERNAL_API_KEY`. En `docker-compose.yml`, el servicio no expone puertos al host.
- **Implicaciones para la seguridad:**
  - **Vector de ataque:** Si el servicio llegara a exponerse fuera de la red privada de Compose o un atacante pivotara desde otro contenedor comprometido, podría consultar datos simulados enviando cualquier cadena arbitraria tras `Bearer `.
  - **Impacto CID:** Exposición de **confidencialidad** limitada a datos sintéticos (no acredita acceso a información clínica real).

---

### 4. Incidencia operativa / Informativa (sin vulnerabilidad explotable demostrada)

#### H09 — Respuestas HTTP 401 recurrentes en workers internos
- **Clasificación y criticidad:** Incidencia operativa de disponibilidad (sin CWE de vulnerabilidad demostrada) | Severidad **Informativa** | Prioridad `P1 diagnóstico` | **Mecanismo confirmado en código; requiere logs del entorno de ejecución**.
- **Características:**
  - **Ubicación verificada:** `backend/app/controllers/internas.py:19-24`, `worker/src/robot.cpp:74, 102-113, 156-167, 186, 194` y `docker-compose.yml:58-63, 90-116`.
  - **Causa técnica:** El backend rechaza con `401` cualquier petición a `/api/internal/*` si `WORKER_TOKEN` está vacío (`if not esperado`) o no coincide exactamente con `X-Internal-Token` recibido desde los robots C++. En `docker-compose.yml`, `backend` carga `.env` con `env_file: .env`, mientras `worker-validador` y `worker-monitor` reciben `WORKER_TOKEN: ${WORKER_TOKEN}` por interpolación de Compose (si la variable no existe en el entorno del host o difiere de `.env`, se produce desincronización o token vacío).
- **Implicaciones para la seguridad:**
  - **Vector / falla operativa:** No representa un vector ofensivo demostrado, pero la desincronización del token interno impide que `worker-monitor` evalúe alertas clínicas y que `worker-validador` apruebe automáticamente a profesionales.
  - **Impacto CID:** Degradación de la **disponibilidad** de alertas automatizadas y del flujo de validación de profesionales (impacto clínico únicamente hipotético en laboratorio).

---

## Fase 2 — Evaluación y priorización (CVSS v3.1 + Impacto de negocio)

Para cumplir con los puntos **2.1** y **2.2** de [roadmap.md](./roadmap.md), los hallazgos se clasifican combinando dos marcos complementarios:
- **CVSS v3.1 (FIRST):** Puntaje base técnico (`0.0 – 10.0`) y nivel de severidad estándar (`Crítica 9.0–10.0`, `Alta 7.0–8.9`, `Media 4.0–6.9`, `Baja 0.1–3.9`, `Informativa 0.0`).
- **Contexto de negocio e impacto potencial (criterio OWASP Risk Rating):** Ajuste por exposición real del entorno (local `127.0.0.1` vs. despliegue compartido/producción), sensibilidad de datos clínicos/financieros de HealthSync y estado de confirmación en código.

### 2.1 Clasificación estandarizada por criticidad e impacto potencial

| Orden | ID | Hallazgo | Vector CVSS v3.1 Base | Score CVSS | Severidad CVSS | Impacto potencial en negocio (HealthSync) | Prioridad final |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- | :---: |
| **1** | **H02** | Credenciales semilla predeterminadas (`SEED_PASSWORD`, `ADMIN_PASSWORD`, `MYSQL_PASSWORD`) | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` *(Nota 1)* | **7.4** *(9.1 si AC:L)* | **Alta** *(Crítica en despliegue por defecto)* | **Muy Alto:** acceso administrativo/profesional directo, lectura/alteración de datos clínicos y saldos de créditos. | **P1 (Inmediata)** |
| **2** | **H05** | Transporte HTTP en claro y cookie `hs_sesion` sin atributo `Secure` | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** *(condicional a exposición)* | **Muy Alto (en red no local):** secuestro de sesión y robo de credenciales en texto claro; en `127.0.0.1` queda mitigado localmente. | **P1 (Pre-producción / Inmediata)** |
| **3** | **H06** | Ausencia de revocación de sesión en servidor tras cierre de sesión | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` *(Nota 2)* | **7.4** | **Alta** *(potencial)* | **Alto:** persistencia de sesión hasta 8 horas tras `/api/auth/salir` si una cookie `hs_sesion` fue capturada previamente. | **P1 (Verificar y remediar)** |
| **4** | **H09** | Respuestas HTTP 401 recurrentes en workers internos | N/A *(incidencia operativa)* | **0.0** | **Informativa** *(operativa)* | **Alto (operativo):** bloquea evaluación automática de alertas clínicas y validación automática de profesionales. | **P1 (Diagnóstico inmediato)** |
| **5** | **H01** | Protección CSRF personalizada / alerta `S4502` | `AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:H/A:N` *(hipotético)* | **5.3** | **Media** *(potencial / probable FP)* | **Medio-Alto si fallara:** acciones forjadas (créditos/consultas). En código `proteger_csrf` cubre todas las rutas mutantes autenticadas. | **P1 (Verificación dinámica de cierre)** |
| **6** | **H07** | Limitación de intentos de autenticación en memoria por proceso | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N` | **5.9** | **Media** | **Medio:** duplica el umbral efectivo entre los 2 workers de Gunicorn y se reinicia con el contenedor; facilita fuerza bruta/password spraying. | **P2 (Corto plazo)** |
| **7** | **H03** | Contenedor Nginx sin usuario no privilegiado (`USER`) | `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` | **4.8** | **Media** | **Medio (defensa en profundidad):** sin vector directo por sí sola, pero aumenta impacto post-compromiso en Nginx (`no-new-privileges` ya activo). | **P2 (Corto plazo)** |
| **8** | **H04** | Política CSP permisiva (`style-src 'unsafe-inline'`) y cabeceras duplicadas | `AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.2** | **Media** | **Bajo-Medio:** requiere punto previo de inyección HTML/CSS (`script-src 'self'` sigue activo); 7 `style="..."` en Vue bloquean endurecimiento. | **P2 (Corto plazo)** |
| **9** | **H08** | Validación insuficiente de token Bearer en simulador `mock-api` | `AV:A/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N` | **3.1** | **Baja** | **Bajo:** servicio aislado en red interna Docker sin puertos al host y únicamente con datos sintéticos. | **P3 (Mantenimiento)** |

> **Notas metodológicas del cálculo CVSS v3.1:**
> - **Nota 1 (`H02`):** Se modela `AC:H` (**7.4 Alta**) asumiendo que la explotación depende de que el despliegue no sobrescriba los valores por defecto ni desactive `seed`. Si el sistema se expone manteniendo las credenciales de `.env.example` / fallback intactas, pasa a `AC:L` (**9.1 Crítica**).
> - **Nota 2 (`H06`):** Modelado con `UI:N` (**7.4 Alta**) porque la captura previa ya se refleja en `AC:H`; si se exige acción adicional específica del usuario al cerrar sesión (`UI:R`), el puntaje sería **6.8 (Media)**.

---

### 2.2 Orden de atención y justificación de prioridades

El orden de atención no sigue únicamente el puntaje numérico aislado, sino la combinación de **severidad CVSS**, **facilidad de explotación real**, **dependencia operativa** y **esfuerzo de verificación**:

#### Etapa 1 — Verificación rápida y remediación crítica (`P1`)
1. **Verificación y diagnóstico previo (`H09`, `H01`, `H06`):**
   - **`H09` (diagnóstico operativo):** aunque su CVSS de vulnerabilidad es `0.0`, impide la operación de dos componentes centrales (`worker-monitor` y `worker-validador`) y puede resolverse revisando/sincronizando `WORKER_TOKEN` entre `.env` y `docker-compose.yml`.
   - **`H01` (verificación dinámica):** confirmar con prueba controlada (`HTTP 403` sin `X-CSRF-Token`) si la alerta `S4502` queda oficialmente descartada como falso positivo, evitando trabajo innecesario de refactorización.
   - **`H06` (confirmación de *replay* + remediación):** validar dinámicamente la reutilización de `hs_sesion` tras `/api/auth/salir`; al confirmarse la ausencia de revocación en código (`7.4 Alta`), debe corregirse en esta primera etapa.
2. **Corrección de hallazgos críticos de despliegue (`H02`, `H05`):**
   - **`H02` (CVSS 7.4 / 9.1 potencial):** es el riesgo más directo de compromiso total (cuentas admin, profesionales y BD) por credenciales conocidas en código (`seed.py:180,195` y `docker-compose.yml:10`).
   - **`H05` (CVSS 7.4):** indispensable antes de cualquier exposición fuera de `127.0.0.1`, pues el transporte en claro anula la confidencialidad de credenciales y cookies de sesión.

#### Etapa 2 — Endurecimiento estructural y defensa en profundidad (`P2`)
3. **`H07` (CVSS 5.9):** el rate-limit en memoria por worker permite evadir parcialmente el bloqueo contra fuerza bruta/credential stuffing y además se beneficia si se introduce un almacén compartido (como Redis o BD), que también puede servir para la revocación de sesiones de `H06`.
4. **`H03` (CVSS 4.8):** ejecutar Nginx con usuario no privilegiado en `frontend/Dockerfile` alinea el frontend con el estándar ya aplicado en `backend/Dockerfile` (`USER appuser`).
5. **`H04` (CVSS 4.2):** migrar los 7 estilos en línea en Vue a clases CSS, retirar `'unsafe-inline'` de `style-src` y eliminar la duplicación de cabeceras de seguridad entre Nginx y Flask.

#### Etapa 3 — Higiene interna y cierre (`P3`)
6. **`H08` (CVSS 3.1):** validar en tiempo constante el token Bearer contra `EXTERNAL_API_KEY` en `mock-api/app.py` (y asegurar que no se incluya en despliegues productivos), dado que ya está aislado en la red interna de Compose y maneja únicamente datos sintéticos.

---

## Fase 3 — Plan de remediación

Documento de planificación correspondiente al punto **3** de [roadmap.md](./roadmap.md). Integra los 9 hallazgos verificados (`H01`–`H09`), las correcciones concretas sobre los archivos reales del repositorio, su prioridad según la **Fase 2**, roles responsables sugeridos, cronograma estimado a partir del `2026-12-12`, justificación técnica/de negocio y criterio de cierre verificable.

> **Nota sobre responsables y fechas:** Los responsables se expresan por rol técnico para asignarlos al equipo ejecutor; las fechas corresponden a un cronograma estimado de 5 días (`2026-12-13` al `2026-12-17`) sujeto a ajuste según la entrega del proyecto.

### 3.1 Matriz del plan de remediación

| Etapa / Orden | ID | Vulnerabilidad / Hallazgo | Prioridad (CVSS v3.1) | Acciones correctivas propuestas | Responsable | Fecha estimada | Justificación de la intervención |
| :---: | :---: | :--- | :---: | :--- | :--- | :---: | :--- |
| **Etapa 1** | **H09** | Respuestas HTTP 401 recurrentes en workers internos | **P1 diagnóstico** (`0.0` Operativa) | 1. Verificar `.env` y logs de `worker-monitor`, `worker-validador` y `backend`.<br>2. Asegurar `env_file: .env` (o sincronización explícita de `WORKER_TOKEN` no vacío) en `docker-compose.yml` para ambos workers y `backend`.<br>3. Confirmar respuestas HTTP `200` en `/api/internal/*`. | DevOps / Backend | `2026-12-13` | Aunque no es una vulnerabilidad explotable, bloquea la evaluación automática de alertas clínicas y la validación programada de profesionales (disponibilidad operativa). |
| **Etapa 1** | **H01** | Protección CSRF personalizada / alerta `S4502` | **P1 verificar** (`5.3` Media potencial) | 1. Mantener `proteger_csrf` (`backend/app/__init__.py:34-36` y `services/seguridad.py:47-60`).<br>2. Ejecutar pruebas dinámicas en todas las rutas mutantes con `X-CSRF-Token` ausente, inválido y válido.<br>3. Documentar descarte formal de falso positivo (o corregir si apareciera alguna excepción). | Seguridad / QA + Backend | `2026-12-13` | El código ya protege las rutas mutantes autenticadas y usa `SameSite=Lax`; una prueba rápida confirma si `S4502` es falso positivo antes de invertir esfuerzo en refactorizar. |
| **Etapa 1** | **H02** | Credenciales semilla predeterminadas (`SEED_PASSWORD`, `ADMIN_PASSWORD`, `MYSQL_PASSWORD`) | **P1** (`7.4` Alta / `9.1` si AC:L) | 1. Eliminar los fallbacks literales en `backend/app/seed.py:180,195` (exigir variables de entorno obligatorias o fallar al iniciar si faltan).<br>2. Eliminar contraseñas por defecto en `docker-compose.yml:10,47,66`.<br>3. Condicionar o deshabilitar la ejecución automática de `seed` en entornos no locales (p. ej. perfil Compose `dev`).<br>4. Rotar credenciales de prueba y admin. | Backend + DevOps | `2026-12-14` | Evita el acceso directo sin fuerza bruta a cuentas administrativas, profesionales y de BD mediante secretos conocidos presentes en el repositorio. |
| **Etapa 1** | **H05** | Transporte HTTP en claro y cookie `hs_sesion` sin atributo `Secure` | **P1 producción** (`7.4` Alta condicional) | 1. Añadir configuración de terminación TLS/HTTPS con redirección HTTP→HTTPS y cabecera `Strict-Transport-Security` para despliegue fuera de `127.0.0.1` (`frontend/nginx.conf` / proxy de ingreso).<br>2. Establecer `SESSION_COOKIE_SECURE=true` por defecto fuera de desarrollo local (`backend/app/config.py:128`).<br>3. Validar emisión de `hs_sesion` con `HttpOnly; Secure; SameSite=Lax`. | DevOps + Backend | `2026-12-14` | Sin cifrado en tránsito ni bandera `Secure`, un atacante en red (MitM) captura credenciales y cookies de sesión, comprometiendo datos clínicos y créditos. |
| **Etapa 1** | **H06** | Ausencia de revocación de sesión en servidor tras cierre de sesión | **P1 verificar y remediar** (`7.4` Alta potencial) | 1. Verificar dinámicamente el *replay* de `hs_sesion` tras `POST /api/auth/salir`.<br>2. Incorporar un identificador de sesión (`sid`/`jti`) validado en servidor (tabla de sesiones activas/revocadas en MySQL o caché Redis) en `seguridad.py:usuario_actual()` e invalidarlo en `controllers/auth.py:201-204`.<br>3. Verificar respuesta `401` al reutilizar la cookie tras logout. | Backend + Seguridad / QA | `2026-12-14` | Actualmente `session.clear()` solo borra la cookie en el navegador, permitiendo reutilizar una cookie copiada hasta por 8 horas (`PERMANENT_SESSION_LIFETIME`). |
| **Etapa 2** | **H07** | Limitación de intentos de autenticación en memoria por proceso | **P2** (`5.9` Media) | 1. Migrar `_VENTANAS_RL` (`backend/app/services/seguridad.py:15-16, 63-74`) desde memoria local a un almacén compartido con TTL (tabla en MySQL o Redis) compartido entre los 2 workers de `gunicorn.conf.py`.<br>2. Añadir límite complementario por IP sola en `/api/auth/ingresar` para mitigar *password spraying*.<br>3. Verificar bloqueo `429` consistente entre workers y tras reinicios. | Backend | `2026-12-15` | El estado por proceso duplica en la práctica el límite permitido con 2 workers, se borra al reiniciar el contenedor y hoy no frena rotación de correos desde una misma IP. |
| **Etapa 2** | **H03** | Contenedor Nginx sin usuario no privilegiado (`USER`) | **P2** (`4.8` Media) | 1. Actualizar `frontend/Dockerfile` para usar una imagen no privilegiada (p. ej. `nginxinc/nginx-unprivileged` o configurar `USER` no root) escuchando en puerto `>1024` (p. ej. `8080`).<br>2. Ajustar `listen 8080;` en `frontend/nginx.conf` y el mapeo de puertos en `docker-compose.yml:121`.<br>3. Verificar `id -u` distinto de `0` y funcionamiento del proxy `/api/`. | DevOps | `2026-12-16` | Aplica el principio de mínimo privilegio en el contenedor frontal (alineándolo con `backend/Dockerfile`) y reduce impacto ante un compromiso de Nginx. |
| **Etapa 2** | **H04** | Política CSP permisiva (`style-src 'unsafe-inline'`) y cabeceras duplicadas | **P2** (`4.2` Media) | 1. Reemplazar los 7 atributos `style="..."` en vistas Vue (`AdminView.vue`, `ConsultasView.vue`, `PanelView.vue`, `WearablesView.vue`) por clases CSS.<br>2. Probar `Content-Security-Policy-Report-Only` y luego retirar `'unsafe-inline'` de `style-src` en `frontend/nginx.conf:15`.<br>3. Centralizar `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy` en una sola capa (Nginx o Flask) eliminando la duplicación entre `nginx.conf:11-13` y `backend/app/__init__.py:40-42` (manteniendo `server_tokens off`). | Frontend + DevOps / Backend | `2026-12-16` | Fortalece la defensa en profundidad contra inyección CSS / *UI redressing* en el navegador y elimina inconsistencias de cabeceras duplicadas en `/api/*`. |
| **Etapa 3** | **H08** | Validación insuficiente de token Bearer en simulador `mock-api` | **P3** (`3.1` Baja) | 1. Exigir y comparar el token Bearer en tiempo constante (`hmac.compare_digest`) contra una variable de entorno (`EXTERNAL_API_KEY` / secreto configurado) en `mock-api/app.py:30-37`.<br>2. Mantener `mock-api` sin puertos publicados en `docker-compose.yml` y restringirlo a perfiles de desarrollo/pruebas. | Backend + DevOps | `2026-12-17` | Aunque `mock-api` está aislado en red interna y maneja solo datos sintéticos, validar el secreto real evita acceso arbitrario ante un pivote interno. |

---

### 3.2 Criterios de verificación y evidencias requeridas (Fase 4 y Fase 5)

Para habilitar el paso a la **Fase 4 (Implementación)** y **Fase 5 (Re-escaneo)** de [roadmap.md](./roadmap.md):
- Cada intervención debe quedar respaldada por un **commit atómico** (o conjunto de commits por hallazgo `H01`–`H09`) y su `diff` verificable.
- Ningún hallazgo `P1` ni `P2` se considerará cerrado sin ejecutar su **prueba funcional/seguridad de cierre** (HTTP `403` sin CSRF en `H01`; fallo de arranque sin secreto en `H02`; cookie `Secure` sobre HTTPS en `H05`; HTTP `401` tras logout en `H06`; HTTP `429` entre workers en `H07`; UID `!= 0` en `H03`; CSP sin `'unsafe-inline'` ni cabeceras duplicadas en `H04`; HTTP `200` en workers para `H09`) y confirmar en la suite de pruebas (`pytest` / build frontend) que no hay regresiones.

---

## Fase 4 — Implementación de remediaciones y evidencias verificables

Registro correspondiente al punto **4** de [roadmap.md](./roadmap.md). Todas las intervenciones fueron implementadas priorizando hallazgos **Críticos/Altos (`P1`)** y luego **Medios/Bajos (`P2`/`P3`)**, conservando trazabilidad mediante commits locales atómicos sobre `main` a partir del commit base `e6eed20`.

### 4.1 Registro de commits y trazabilidad por hallazgo

| Commit | Alcance | Hallazgos cubiertos | Archivos modificados / creados | Resumen técnico de cambios |
| :--- | :--- | :---: | :--- | :--- |
| `d94cd10` | Backend, esquema SQL y pruebas | `H02`, `H05`, `H06`, `H07`, `H01` | `database/init/02-healthsync.sql`, `backend/app/seed.py`, `backend/app/config.py`, `backend/app/__init__.py`, `backend/app/services/seguridad.py`, `backend/app/controllers/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_remediaciones.py` | Eliminación de contraseñas fallback en `seed.py` y bloqueo por defecto en `APP_ENV=production` (`H02`); `SESSION_COOKIE_SECURE=True` por defecto fuera de entorno local y cabecera `Strict-Transport-Security` solo sobre HTTPS (`H05`); tabla `sesiones_revocadas` + `sid` obligatorio validado en servidor y revocado en `/api/auth/salir` (`H06`); tabla `rate_limit_intentos` con `autocommit=True` compartida entre workers + límite por IP `login-ip:{ip}` contra *password spraying* (`H07`); 17 pruebas nuevas cubriendo `H01`–`H08`. |
| `1d5f15f` | Frontend y Nginx | `H03`, `H04`, `H05` | `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/nginx.tls.conf`, `frontend/src/styles.css`, `frontend/src/main.js`, `frontend/src/views/AdminView.vue`, `frontend/src/views/ConsultasView.vue`, `frontend/src/views/PanelView.vue`, `frontend/src/views/WearablesView.vue` | Migración de Nginx a usuario no privilegiado `USER nginx` (`uid=101`) en puerto `8080` con `pid /tmp/nginx.pid` (`H03`); migración de los 7 `style="..."` en vistas Vue a clases CSS en `styles.css`, retiro de `'unsafe-inline'` en `style-src` y `proxy_hide_header` en `/api/` para evitar cabeceras duplicadas (`H04`); incorporación de plantilla TLS `frontend/nginx.tls.conf` con redirección HTTP→HTTPS y HSTS (`H05`). |
| `414571c` | Simulador e infraestructura Compose | `H08`, `H09`, `H02`, `H03` | `mock-api/app.py`, `docker-compose.yml`, `.env.example` | Validación en tiempo constante (`hmac.compare_digest`) de `Authorization: Bearer` contra `EXTERNAL_API_KEY` y bloqueo en `APP_ENV=production` en `mock-api/app.py` (`H08`); `env_file: .env` y `${WORKER_TOKEN:?...}` obligatorio para `worker-validador` y `worker-monitor` (`H09`); eliminación de contraseñas literales por defecto en `docker-compose.yml` y `.env.example` (`H02`); `cap_drop: [ALL]` y mapeo de puerto `8080` para `web` (`H03`). |

### 4.2 Comandos para inspeccionar las comparaciones (`diff`)

```bash
# Resumen de commits de remediación desde el estado base e6eed20
git log --stat e6eed20..414571c

# Diff completo consolidado de todas las remediaciones
git diff e6eed20..414571c

# Inspección individual por bloque
git show d94cd10
git show 1d5f15f
git show 414571c
```

### 4.3 Evidencia de verificación ejecutada tras los cambios

1. **Suite completa de pruebas backend (`pytest`):**
   - Resultado: **`247 passed`** (230 pruebas existentes + 17 pruebas nuevas en `backend/tests/test_remediaciones.py`), `0` fallos.
   - Verificaciones automatizadas confirmadas:
     - `H01`: rechazo HTTP `403` sin `X-CSRF-Token` o con token inválido en rutas mutantes (`/api/creditos/transferir`, `/api/alertas`, `/api/auth/salir`) y `200` con token válido.
     - `H02`: fallo inmediato (`SystemExit`) de `seed.main()` si faltan `SEED_PASSWORD`/`ADMIN_PASSWORD`, si son débiles/valores de ejemplo o si `APP_ENV=production`.
     - `H05`: `SESSION_COOKIE_SECURE=True` por defecto en producción, `False` en `development`, y cabecera `Strict-Transport-Security` emitida únicamente sobre HTTPS (`X-Forwarded-Proto: https`).
     - `H06`: emisión de `sid` en `/api/auth/ingresar`, invocación de `revocar_sesion` en `/api/auth/salir`, rechazo HTTP `401` ante *replay* de `sid` revocado o sesión sin `sid`.
     - `H07`: persistencia en BD con `autocommit=True` en `_verificar_rate_limit_db` y bloqueo HTTP `429` por IP frente a rotación de correos.
     - `H08`: rechazo HTTP `401` ante tokens Bearer arbitrarios en `mock-api`, `200` solo con `EXTERNAL_API_KEY` exacto y `403` en `APP_ENV=production`.
2. **Verificación de contenedor frontend (`H03`) y CSP (`H04`):**
   - Búsqueda de atributos `style=` / `:style` en `frontend/index.html` y `frontend/src/**/*.vue`: **`0` ocurrencias**.
   - Construcción de imagen Docker (`docker build ./frontend`, incluyendo `vite build`) y ejecución con `--cap-drop ALL --security-opt no-new-privileges:true`:
     - `uid=101(nginx) gid=101(nginx)` (confirmado UID distinto de `0`).
     - `nginx -t`: `syntax is ok` y `test is successful`.
3. **Consistencia de variables de entorno (`H02`, `H09`):**
   - Verificado que el 100 % de las variables referenciadas en `docker-compose.yml` están declaradas en `.env.example` (sin contraseñas operativas literales).

---

## Fase 5 — Ejecución de escaneos automatizados de seguridad

Registro correspondiente al punto **5** de [roadmap.md](./roadmap.md). Se ejecutaron **tres herramientas automatizadas** (dos de análisis estático y una de análisis dinámico sobre la aplicación desplegada en Docker Compose), complementadas con pruebas dinámicas dirigidas a cada hallazgo remediado.

### 5.1 Herramientas ejecutadas y resultados brutos

| Tipo | Herramienta | Alcance escaneado | Resultado post-remediación |
| :--- | :--- | :--- | :--- |
| **Estático (SAST)** | **Bandit `1.9.4`** | `backend/app/` y `mock-api/app.py` (`2,667` LOC Python) | **0 Críticas/Altas**, **0 Medias**, **2 Bajas** (`B311` en `mock-api/app.py:71`, `B112` en `backend/app/controllers/wearables.py:173`). |
| **Estático (SCA / Secretos / IaC)** | **Trivy `0.74.0`** (`vuln,secret,misconfig`) | Repositorio completo (`backend/requirements.txt`, `frontend/package-lock.json`, `mock-api/requirements.txt`, 4 `Dockerfile`) | **0 vulnerabilidades** (`MEDIUM+`) en dependencias pip/npm, **0 secretos** detectados, **0 misconfiguraciones** (`MEDIUM+`) en los 4 Dockerfiles. |
| **Dinámico (DAST)** | **OWASP ZAP `stable`** (`zap-baseline.py`) | Aplicación viva en `http://host.docker.internal:8081` (`6` URLs base + activos SPA) | **`65 PASS`**, **`0 FAIL`**, **`3 WARN`** (bajas/informativas: `[10049]`, `[10109]`, `[90004]`). **`PASS: CSP [10055]`** y **`PASS: Absence of Anti-CSRF Tokens [10202]`**. |
| **Verificación dinámica dirigida** | Pruebas HTTP/Docker contra stack vivo | Endpoints `/`, `/api/config`, `/api/auth/*`, `/api/creditos/transferir`, `mock-api`, workers C++, contenedor `web` | `H01`: `403` sin/con CSRF inválido; `H03`: `uid=101(nginx)`; `H04`: `0` cabeceras duplicadas y `style-src 'self'`; `H06`: `401` al reenviar cookie tras `/salir`; `H07`: `12`×`401` y `429` en intento 13 entre 2 workers; `H08`: `401` inválido / `200` válido; `H09`: HTTP `200` en `worker-monitor` y `worker-validador`. |

### 5.2 Comparación antes vs. después de la remediación

| ID | Hallazgo original | Estado ANTES (Auditoría inicial) | Estado DESPUÉS (Post-remediación y escaneos) | Evidencia de cambio |
| :---: | :--- | :--- | :--- | :--- |
| **H01** | Protección CSRF personalizada (`S4502`) | Media potencial (alerta estática SonarQube sin prueba dinámica) | **Verificado / Descartado como riesgo activo** | HTTP `403` en vivo sin/con `X-CSRF-Token` inválido; `PASS [10202]` en ZAP; pruebas automatizadas en `test_remediaciones.py`. |
| **H02** | Credenciales semilla predeterminadas (`S2068`) | Alta confirmada (`seed.py:180,195` y `docker-compose.yml` con fallbacks) | **Corregido** | `0` secretos en Trivy y Bandit; fallo de arranque (`SystemExit`) si faltan secretos o si `APP_ENV=production`. |
| **H03** | Imagen Nginx sin `USER` (`S6471`) | Media confirmada (`nginx:1.30-alpine` como `root` en puerto `80`) | **Corregido** | `0` misconfigs en Trivy para `frontend/Dockerfile`; contenedor vivo ejecutando como `uid=101(nginx)` en puerto `8080` con `cap_drop: ALL`. |
| **H04** | CSP con `'unsafe-inline'` y cabeceras duplicadas | Media confirmada (`2` alertas medias en ZAP + duplicidad en Burp) | **Corregido** | `PASS: CSP [10055]` en OWASP ZAP; `0` estilos en línea en Vue; `dups=set()` en `/` y `/api/config`. |
| **H05** | Transporte HTTP y cookie sin `Secure` | Alta condicional (`SESSION_COOKIE_SECURE=false` por defecto, sin TLS) | **Mitigado en código; pendiente activación TLS en despliegue real** | `SESSION_COOKIE_SECURE=True` por defecto en `APP_ENV=production`, HSTS sobre HTTPS y plantilla `frontend/nginx.tls.conf` lista; laboratorio local sigue sobre HTTP `127.0.0.1`. |
| **H06** | Ausencia de revocación de sesión en servidor | Alta potencial (`session.clear()` sin registro en servidor) | **Corregido y verificado en vivo** | Tabla `sesiones_revocadas` + `sid`; prueba en vivo: `200` antes de logout → `200` en `/salir` → **`401`** al reenviar cookie capturada. |
| **H07** | Rate-limit en memoria por proceso | Media confirmada (`_VENTANAS_RL` aislado por worker) | **Corregido y verificado en vivo** | Tabla `rate_limit_intentos` (`autocommit=True`) + límite por IP `login-ip:{ip}`; prueba en vivo entre 2 workers: `12`×`401`, intento `13` → **`429`**. |
| **H08** | Validación débil de Bearer en `mock-api` | Baja confirmada (solo validaba prefijo `Bearer ` no vacío) | **Corregido y verificado en vivo** | Comparación constante `hmac.compare_digest` contra `EXTERNAL_API_KEY` + bloqueo en producción; en vivo: `401` inválido / `200` válido. |
| **H09** | Workers internos con HTTP `401` recurrentes | Informativa operativa (`401` en logs de ambos workers) | **Corregido y verificado en vivo** | `env_file: .env` + `${WORKER_TOKEN:?...}`; logs en vivo muestran ciclos exitosos (`Latido activo` / `Ciclo completado`) sin errores `401`. |

---

## Fase 6 — Análisis e interpretación de resultados de los escaneos

Análisis correspondiente al punto **6** de [roadmap.md](./roadmap.md).

### 6.1 Vulnerabilidades corregidas, pendientes y hallazgos adicionales

1. **Corregidas / cerradas (`8` de `9` ítems):**
   - **Corregidas en código/configuración y confirmadas en escaneos o ejecución viva:** `H02`, `H03`, `H04`, `H06`, `H07`, `H08` y la incidencia operativa `H09`.
   - **Verificada y descartada como brecha activa:** `H01` (control CSRF operativo y validado dinámicamente con `403`).
2. **Parcialmente mitigadas / pendientes de entorno productivo (`1` de `9` ítems):**
   - **`H05` (TLS en producción):** El código y la configuración ya aplican *secure by default* (`SESSION_COOKIE_SECURE=True` en producción, HSTS condicional a HTTPS y plantilla `frontend/nginx.tls.conf`), pero el cierre definitivo requiere provisión de certificados TLS válidos y despliegue del proxy HTTPS en el entorno productivo destino.
3. **Hallazgos adicionales detectados en los nuevos escaneos (bajos / informativos):**
   - **Bandit `B311` (Bajo — `mock-api/app.py:71`):** Uso de `random.Random(semilla)` para generar lecturas deterministas de wearables sintéticos. **Evaluación:** falso positivo funcional (no tiene propósito criptográfico ni de seguridad).
   - **Bandit `B112` (Bajo — `backend/app/controllers/wearables.py:173`):** Bloque `except Exception: continue` al omitir fechas malformadas de métricas externas. **Evaluación:** deuda técnica menor de mantenibilidad (recomendable acotar a `(ValueError, TypeError)` con registro de advertencia en futuras iteraciones).
   - **OWASP ZAP `[90004]` (Bajo — `COEP/COOP/CORP`):** Ausencia de cabeceras de aislamiento de procesos contra ataques de canal lateral (*Spectre*). **Evaluación:** oportunidad de endurecimiento adicional de baja prioridad, sin impacto directo sobre vulnerabilidades explotables en la aplicación.
   - **OWASP ZAP `[10049]` y `[10109]` (Informativas):** Caché de estáticos JS/CSS compilados (comportamiento esperado; `/api/*` mantiene `Cache-Control: no-store`) y detección de SPA Vue 3.

### 6.2 Interpretación global de mejora de postura de seguridad

- **Reducción de riesgo técnico:** Los hallazgos de criticidad **Alta** confirmados o potenciales en código (`H02` y `H06`, CVSS `7.4`–`9.1`) quedaron remediados y verificados; los cuatro hallazgos **Medios** (`H01`, `H03`, `H04`, `H07`) quedaron cerrados o validados sin alertas `MEDIUM+` en Trivy, Bandit ni OWASP ZAP (`0` fallos críticos/altos/medios en los 3 escáneres).
- **Defensa en profundidad y operación:** El 100 % de los contenedores propios (`backend`, `web`, `mock-api`, `worker-monitor`, `worker-validador`) ejecutan ahora como usuarios no privilegiados, el control de sesiones y fuerza bruta es persistente y consistente entre workers de Gunicorn, y los robots internos operan sin fallos de autenticación (`H09`).
- **Riesgo residual controlado:** El principal requisito previo al paso a producción queda acotado a la activación operativa de TLS (`H05`, usando `frontend/nginx.tls.conf` y `APP_ENV=production`) y la gestión externa de secretos de `.env`.
