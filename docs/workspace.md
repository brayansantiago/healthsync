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

---

## Fase 7 — Estándares y marcos de referencia aplicables

Análisis correspondiente al punto **7** de [roadmap.md](./roadmap.md) para seleccionar los marcos normativos y técnicos pertinentes al contexto de negocio de **HealthSync**.

### 7.1 Contexto de negocio y activos críticos de HealthSync

A partir de la revisión del código y el esquema de base de datos (`01-esquema-base.sql`, `02-healthsync.sql`), HealthSync es una plataforma de **salud digital y telemedicina** que procesa:
- **Datos personales y clínicos sensibles:** diagnósticos resumidos, notas clínicas, fechas de nacimiento, consentimientos de pacientes, alertas de salud y métricas fisiológicas importadas de wearables (`heart-rate`, `oxygen-saturation`, `sleep-duration`, `step-count`).
- **Control de identidad y roles profesionales:** cuentas diferenciadas (`paciente`, `profesional` con validación de tarjeta profesional y `admin`).
- **Economía interna de créditos:** saldos (`saldo_creditos`), cobros por consulta, reembolsos y transferencias entre usuarios (`transferencias_credito`), **sin procesamiento ni almacenamiento de datos de tarjetas de pago (PAN/CVV)**.
- **Superficie tecnológica:** SPA en Vue 3 detrás de Nginx, API REST en Flask/Gunicorn, MySQL 8.4, simulador externo (`mock-api`) y workers internos en C++ comunicados por red Docker.

### 7.2 Evaluación de estándares y selección de marcos aplicables

| Estándar / Marco | Aplicabilidad a HealthSync | Decisión | Justificación en el contexto del proyecto |
| :--- | :---: | :---: | :--- |
| **ISO/IEC 27001:2022** (Anexo A — Controles de seguridad) | **Alta (Directa)** | **Seleccionado (Marco 1)** | Estándar internacional de gestión de seguridad de la información (CID). Sus controles tecnológicos (`A.8`) y organizacionales cubren directamente gestión de identidades, privilegios mínimos, secretos, criptografía en tránsito, desarrollo seguro, registro de eventos y gestión de vulnerabilidades sobre datos clínicos. |
| **OWASP ASVS v4.0** (*Application Security Verification Standard*) | **Alta (Directa)** | **Seleccionado (Marco 2)** | Marco técnico específico para verificación de seguridad en aplicaciones web y APIs REST. Permite auditar a nivel de código controles de autenticación (`V2`), sesión (`V3`), control de acceso/CSRF (`V4`), validación/SSRF (`V5`/`V12`), manejo de secretos (`V6`/`V14`) y cabeceras HTTP/CSP (`V14`). |
| **HIPAA Security Rule** (`45 CFR §164.312` y `§164.308(a)(7)` — Salvaguardas técnicas y contingencia en salud) | **Alta (Sectorial)** | **Seleccionado (Marco 3 — Sectorial)** | Pertinente por tratarse de una plataforma con información clínica de pacientes (*ePHI* en contexto equivalente). Refuerza requisitos de control de acceso, cierre automático, cifrado en reposo y tránsito, controles de auditoría clínica, integridad, autenticación y respaldo de datos. |
| **PCI DSS v4.0** | **No aplicable en el alcance actual** | **Descartado (Justificado)** | Tras verificar `02-healthsync.sql`, `creditos.py` y `consultas.py`, el sistema gestiona únicamente créditos virtuales internos y **no procesa, almacena ni transmite datos de tarjetas de pago**. Pasaría a ser obligatorio solo si en el futuro se integrara compra de créditos con tarjeta. |

### 7.3 Alcance de los marcos seleccionados para la Fase 8

Para construir la lista de chequeo y medir el nivel de cumplimiento en las **Fases 8 y 9**, se evaluará la aplicación frente a:
1. **ISO/IEC 27001:2022 (Anexo A — Controles tecnológicos y operacionales pertinentes al aplicativo)**, cubriendo gestión de acceso y autenticación, secretos, cifrado, endurecimiento de infraestructura/contenedores, desarrollo seguro y respaldo de integridad.
2. **OWASP ASVS v4.0 (Nivel 2 — Aplicaciones estándar que manejan datos sensibles)** en sus capítulos críticos (`V2` Autenticación, `V3` Gestión de sesiones, `V4` Control de acceso, `V5/V12` Validación y archivos/SSRF, `V6/V9` Criptografía y comunicaciones, `V14` Configuración y cabeceras HTTP).
3. **HIPAA Security Rule (`45 CFR §164.312` — Technical Safeguards y `§164.308(a)(7)` — Contingency Plan)** sobre la información clínica equivalente a *ePHI* (`consultas`, `metricas_wearable`, `alertas`, tarjetas profesionales).

---

## Fase 8 — Lista de chequeo de cumplimiento normativo (Evaluación estricta contra código)

Evaluación sistemática correspondiente al punto **8** de [roadmap.md](./roadmap.md), aplicando con **criterio estricto de auditoría (Nivel 2 / producción en sector salud)** los controles de **ISO/IEC 27001:2022 (Anexo A)**, **OWASP ASVS v4.0 (Nivel 2)** y **HIPAA Security Rule (`45 CFR §164.312` / `§164.308(a)(7)`)** mediante inspección detallada línea por línea de todos los controladores, servicios, utilidades, infraestructura Docker y workers del repositorio.

Criterio de evaluación exigente:
- **Cumple:** Control implementado íntegramente según el estándar, verificado en código/pruebas y sin brechas funcionales ni de despliegue relevantes.
- **Parcial:** Control con base técnica implementada, pero con brechas concretas de diseño, cobertura, endurecimiento o activación operativa detectadas en el código.
- **No cumple:** Control ausente o con incumplimientos críticos frente a los requisitos mínimos del marco para datos clínicos.

### 8.1 Lista de chequeo — ISO/IEC 27001:2022 (Anexo A)

| ID | Control ISO/IEC 27001:2022 | Requisito evaluado | Estado | Evidencia verificada en código | Brechas concretas detectadas (auditoría estricta) |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **ISO-01** | `A.5.15` Control de acceso | RBAC, principio de necesidad de conocer, expiración de permisos y control en operaciones críticas. | **Parcial** | Roles (`config.py:11-15`), `@login_requerido`/`@rol_requerido` (`seguridad.py:165-189`), validación de propiedad en `generales.py`, `alertas.py`, `wearables.py`, `creditos.py`. | 1) En `consultas.py:219-239`, el profesional conserva acceso indefinido a métricas wearable del paciente aun cuando la consulta pasa a `completada` (solo bloquea `cancelada`).<br>2) `creditos.py:72-78` permite enumerar correos activos (`404`) sin rate-limit ni re-autenticación al transferir créditos.<br>3) `admin.py:60-76` (`aprobar_solicitud`) no usa bloqueo `FOR UPDATE` (a diferencia de `internas.py:54-60`). |
| **ISO-02** | `A.8.2` Derechos de acceso privilegiados | Mínimo privilegio en ejecución de contenedores, capacidades del kernel y aislamiento de recursos. | **Parcial** | 100 % de contenedores propios sin `root`: `appuser` (`backend/Dockerfile:22`), `USER nginx` (`frontend/Dockerfile:14`), `USER mock` (`mock-api/Dockerfile:8`), `USER workeruser` (`worker/Dockerfile:16`); `cap_drop: ALL` en `web` y `no-new-privileges:true` en Compose. | 1) Solo `web` aplica `cap_drop: [ALL]`; `backend`, `seed`, `mock-api`, `worker-*`, `db` y `mailpit` conservan capacidades por defecto.<br>2) Ningún contenedor usa `read_only: true` ni límites de CPU/memoria/PIDs contra agotamiento de recursos (`docker-compose.yml`). |
| **ISO-03** | `A.8.5` Autenticación segura | Política robusta, MFA, protección anti-fuerza bruta, gestión completa de ciclo de credenciales y sesiones. | **Parcial** | `scrypt` (`seguridad.py:20`), rate-limit persistido en MySQL (`rate_limit_intentos`) y revocación individual de `sid` (`sesiones_revocadas`). | 1) **Sin MFA/2FA**, crítico para rol `admin` y datos clínicos.<br>2) Política de solo `8` caracteres sin validación contra contraseñas filtradas/comunes (`seguridad.py:29-36`).<br>3) No existe cambio ni recuperación segura de contraseña (`controllers/auth.py`).<br>4) Sin timeout de inactividad (`config.py:129` fija `8h` absolutas) ni revocación masiva de sesiones concurrentes. |
| **ISO-04** | `A.8.8` Gestión de vulnerabilidades técnicas | Escaneos continuos SAST/SCA/DAST, pruebas automatizadas y cobertura sobre flujos autenticados. | **Parcial** | `247` pruebas `pytest`; escaneos manuales con Trivy `0.74.0`, Bandit `1.9.4` y OWASP ZAP sin hallazgos `MEDIUM+`. | 1) No existe pipeline CI/CD (`.github/workflows/` ausente) que ejecute pruebas y escaneos automáticamente.<br>2) El escaneo ZAP fue *baseline* pasivo sin autenticación (no cubrió endpoints protegidos como `/api/consultas` o `/api/admin`).<br>3) Imágenes Docker sin pineo por digest `@sha256`. |
| **ISO-05** | `A.8.9` Gestión de la configuración | Separación estricta desarrollo/producción, fail-closed y endurecimiento consistente. | **Parcial** | Guardias `APP_ENV=production` en `seed.py` y `mock-api/app.py`, sin contraseñas fallback, `${VAR:?...}` en Compose y `server_tokens off`. | 1) `docker-compose.yml` acopla servicios de desarrollo (`seed`, `mock-api`, `mailpit`) en el mismo archivo sin perfiles/override de producción.<br>2) `config.py:114-115` genera `SECRET_KEY` aleatoria silenciosamente si viene débil, en vez de fallar el arranque en producción.<br>3) `generales.py:189` y `nginx.conf:15` producen doble `Content-Security-Policy` en `/api/archivos/tarjeta/<id>`. |
| **ISO-06** | `A.8.13` Respaldo de información | Respaldos automatizados, cifrados y probados para BD clínica y archivos adjuntos. | **No cumple** | Volúmenes locales `db-datos` y `uploads-datos` en `docker-compose.yml:129-131`. | Ausencia total de política, automatización, cifrado y pruebas de respaldo/restauración en el repositorio. |
| **ISO-07** | `A.8.15` Registro de eventos (*Logging*) | Bitácora de auditoría de seguridad, trazabilidad clínica y retención/rotación segura. | **No cumple** | Logs técnicos básicos en `gunicorn.conf.py:5-7`, excepciones en `__init__.py:64` y archivo local en `worker/src/robot.cpp:35`. | 1) No existe registro de eventos de seguridad (logins fallidos, bloqueos `429`, aprobaciones/rechazos admin, transferencias o accesos a notas clínicas/tarjetas).<br>2) Sin formato estructurado ni centralización.<br>3) `/var/log/worker/robot-*.log` (`robot.cpp:35`) carece de rotación de logs (riesgo de llenado de disco). |
| **ISO-08** | `A.8.20` Seguridad de redes | Segmentación de capas de red y aislamiento estricto de BD y servicios internos. | **Parcial** | `db`, `backend`, `mock-api` y workers sin puertos al host; Nginx bloquea `/api/internal/*` (`403`); `X-Internal-Token` validado con `hmac.compare_digest`. | Todos los contenedores comparten una única red Docker plana (`healthsync_default`) sin redes segmentadas (`frontend_net` vs. `internal_net` con `internal: true`), permitiendo que `web` alcance directamente `db:3306` o `mock-api:9000`. |
| **ISO-09** | `A.8.24` Uso de criptografía | Cifrado en tránsito extremo a extremo y cifrado en reposo de información clínica sensible. | **No cumple** | `scrypt` en contraseñas, `hmac.compare_digest` en tokens, `SESSION_COOKIE_SECURE=True` en producción y plantilla `frontend/nginx.tls.conf`. | 1) TLS no activo por defecto en Nginx (`H05`).<br>2) `services/correo.py:22` usa SMTP en texto claro sin `STARTTLS` ni autenticación mientras `consultas.py:335` envía **diagnósticos clínicos** en el cuerpo del correo.<br>3) `models/db.py:8` (MySQL) y `services/api_externa.py:27` (admite `http://`) no exigen TLS.<br>4) Notas clínicas, métricas y tarjetas en BD/disco carecen de cifrado en reposo. |
| **ISO-10** | `A.8.25 / A.8.28` Codificación segura | Defensa contra inyecciones, manejo seguro de archivos, excepciones y privacidad por diseño. | **Parcial** | SQL 100 % parametrizado (`models/db.py`), `proteger_csrf`, prevención SSRF (`api_externa.py`), sanitización de cabeceras SMTP y `247` pruebas. | 1) `services/archivos.py:14-48` valida solo magic bytes sin re-codificar imágenes ni eliminar metadatos EXIF (GPS/dispositivo).<br>2) `wearables.py:173` usa `except Exception: continue` (`Bandit B112`).<br>3) `generales.py:43` no escapa comodines `%`/`_` en `LIKE`.<br>4) Exposición de diagnósticos en correos (`consultas.py:335`). |

### 8.2 Lista de chequeo — OWASP ASVS v4.0 (Nivel 2)

| ID | Capítulo / Requisito ASVS | Control verificado | Estado | Evidencia verificada en código | Brechas concretas detectadas (auditoría estricta) |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **ASVS-01** | `V2.1 / V2.4 / V2.8` Autenticación y MFA | Contraseñas >=12 chars/anti-brechas, ciclo de credenciales, KDF robusto y MFA para Nivel 2. | **Parcial** | `scrypt` (`seguridad.py:20`) y eliminación de fallbacks en `seed.py`. | Exige solo `8` caracteres sin lista de contraseñas comprometidas (`seguridad.py:30`), **sin MFA (`V2.8`)**, sin cambio ni recuperación de contraseña (`auth.py`). |
| **ASVS-02** | `V2.2` Anti-automatización y enumeración | Rate-limit consistente, prevención de enumeración de usuarios e IP confiable. | **Parcial** | `rate_limit_intentos` en MySQL compartido entre workers en `/ingresar` (`12/300s` por cuenta, `30/300s` por IP) y `/registro` (`15/300s`). | 1) `/api/auth/registro` (`auth.py:100`, HTTP `409`) y `/api/creditos/transferir` (`creditos.py:78`, HTTP `404` sin rate-limit) permiten enumerar correos registrados.<br>2) `ip_cliente()` (`seguridad.py:78`) confía en `X-Real-IP` sin validar proxy confiable. |
| **ASVS-03** | `V3.2 / V3.3` Sesión y revocación | `sid` criptográfico, *idle timeout*, revocación individual y revocación masiva. | **Parcial** | `sid` (`secrets.token_urlsafe(32)`), revocación en `sesiones_revocadas` al hacer logout y rechazo `401` ante *replay*. | Falta *timeout* por inactividad (`V3.3.2`; `config.py:129` solo aplica `8h` absolutas) y revocación global de todas las sesiones activas de un usuario (`V3.3.3`). |
| **ASVS-04** | `V3.4` Cookies de sesión | `HttpOnly`, `SameSite`, `Secure` y prefijo `__Host-`. | **Parcial** | `HttpOnly=True`, `SameSite=Lax` y `SESSION_COOKIE_SECURE=True` en producción (`config.py:125-128`). | En entorno local HTTP `Secure` es `False` y la cookie `hs_sesion` no usa prefijo `__Host-` (`V3.4.4`). |
| **ASVS-05** | `V4.1` Control de acceso y autorización | Autorización granular, revocación temporal de consentimiento y re-autenticación sensible. | **Parcial** | `@login_requerido`/`@rol_requerido` y validación de propiedad por ID en controladores. | 1) Consentimiento wearable no expira tras consulta `completada` (`consultas.py:235`).<br>2) Sin re-autenticación para transferencias de créditos (`creditos.py:50`).<br>3) Sin `FOR UPDATE` en `admin.py:60`. |
| **ASVS-06** | `V4.2` Protección CSRF | Defensa anti-CSRF en todas las peticiones mutantes autenticadas. | **Cumple** | `@app.before_request proteger_csrf` (`__init__.py:34-36`), `hmac.compare_digest` sobre `X-CSRF-Token` (`seguridad.py:47-60`), `SameSite=Lax`, verificado con `403` en vivo y `PASS [10202]` en ZAP. | — |
| **ASVS-07** | `V5.3 / V12.6` Prevención de SQLi y SSRF | Consultas parametrizadas y validación estricta de destinos HTTP salientes. | **Cumple** | 100 % consultas parametrizadas (`models/db.py`); `api_externa.py:url_segura()` con `allow_redirects=False`, lista blanca de esquemas y pruebas dedicadas (`test_api_externa.py`). | — |
| **ASVS-08** | `V12.1 / V12.5` Carga y entrega de archivos | Validación real de contenido, sanitización/re-codificación y cabeceras de entrega segura. | **Parcial** | Magic bytes (`PNG/JPG/WEBP`), límite `5 MB`, nombres UUID y `ruta_tarjeta_segura()` contra path traversal (`archivos.py:10-58`). | 1) No re-codifica imágenes ni elimina metadatos EXIF.<br>2) `generales.py:185-189` sirve inline con CSP propio que se duplica con Nginx. |
| **ASVS-09** | `V6.4 / V14.1` Gestión de secretos y entorno | Cero secretos en código, falla segura ante secretos faltantes y bóveda externa. | **Parcial** | `0` secretos en Trivy; `seed.py` y `docker-compose.yml` exigen variables obligatorias. | `config.py:114-115` autogenera `SECRET_KEY` en silencio si es débil (no falla en producción) y los secretos residen en `.env` plano sin gestor de secretos ni rotación. |
| **ASVS-10** | `V7.1 / V7.2` Registro de eventos de seguridad | Auditoría de autenticación, autorización y operaciones críticas con protección de logs. | **No cumple** | Solo logging técnico de excepciones (`__init__.py:64`) y accesos Gunicorn. | Sin bitácora de eventos de seguridad ni accesos clínicos; logs de workers en `robot.cpp:35` sin rotación. |
| **ASVS-11** | `V9.1 / V9.2` Cifrado en tránsito | TLS 1.2/1.3 en ingreso y comunicaciones internas (BD, SMTP, API externa). | **No cumple** | Plantilla `frontend/nginx.tls.conf` y HSTS condicional en `__init__.py:43-44`. | Nginx en HTTP por defecto; `correo.py:22` sin `STARTTLS`/auth enviando diagnósticos clínicos (`consultas.py:335`); `db.py:8` y `api_externa.py:27` sin TLS obligatorio. |
| **ASVS-12** | `V14.4` Cabeceras HTTP y CSP | CSP estricta sin duplicados y cabeceras de aislamiento moderno. | **Parcial** | `style-src 'self'`, `script-src 'self'`, `server_tokens off`, `PASS: CSP [10055]` en ZAP y `0` duplicados en `/` y `/api/config`. | 1) Duplicidad residual de `Content-Security-Policy` en `/api/archivos/tarjeta/<id>` (`generales.py:189` vs. `nginx.conf:15`, falta `proxy_hide_header Content-Security-Policy` o manejo condicional).<br>2) Ausencia de `COOP`/`COEP`/`CORP` (`ZAP [90004]`). |

### 8.3 Lista de chequeo — HIPAA Security Rule (`45 CFR §164.312` y `§164.308(a)(7)`)

| ID | Salvaguarda HIPAA (`45 CFR`) | Especificación evaluada | Estado | Evidencia verificada en código | Brechas concretas detectadas (auditoría estricta) |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **HIPAA-01** | `§164.312(a)(1)` *Access Control* | Identificación única de usuario, RBAC, consentimiento y acceso de emergencia (`(a)(2)(i)-(ii)`). | **Parcial** | Identificador único `id`/`email` (`01-esquema-base.sql`), roles (`config.py:11-15`), `@login_requerido`/`@rol_requerido` y verificación de `consentimiento_wearable` (`consultas.py:237-238`). | 1) Acceso indefinido del profesional a métricas wearable tras consulta `completada` (`consultas.py:235`, solo bloquea `cancelada`).<br>2) Sin procedimiento técnico ni bitácora de acceso de emergencia (*break-glass*). |
| **HIPAA-02** | `§164.312(a)(2)(iii)` *Automatic Logoff* | Terminación automática de sesiones electrónicas tras un período de inactividad. | **Parcial** | Expiración absoluta de `8` horas (`config.py:129`) y revocación en servidor al cerrar sesión (`sesiones_revocadas`, `auth.py:201-210`). | No implementa cierre automático por inactividad (*idle timeout*), exponiendo sesiones en equipos compartidos. |
| **HIPAA-03** | `§164.312(a)(2)(iv)` *Encryption and Decryption (At Rest)* | Cifrado de información clínica (*ePHI*) almacenada en BD y sistema de archivos. | **No cumple** | Tablas `consultas` (`diagnostico_resumido`, `notas_clinicas`), `metricas_wearable` (`02-healthsync.sql:55-89`) y tarjetas en `/var/lib/healthsync/uploads/tarjetas/` (`archivos.py:27-41`). | Datos clínicos, métricas fisiológicas y archivos adjuntos se almacenan en texto claro en MySQL y disco sin cifrado a nivel de aplicación ni volumen cifrado declarado. |
| **HIPAA-04** | `§164.312(b)` *Audit Controls* | Mecanismos de registro y examen de actividad sobre sistemas con información clínica. | **No cumple** | Solo logs técnicos de acceso HTTP (`gunicorn.conf.py`), excepciones (`__init__.py:64`) y `robot.cpp:35`. | No registra quién consultó, creó o modificó diagnósticos, notas clínicas, métricas wearable o tarjetas; sin protección anti-alteración ni rotación en logs de workers. |
| **HIPAA-05** | `§164.312(c)(1)` *Integrity* | Protección de *ePHI* frente a alteración o destrucción indebida y trazabilidad de cambios. | **Parcial** | Claves foráneas y `CHECK` en MySQL (`02-healthsync.sql`), transacciones atómicas `FOR UPDATE` (`consultas.py`, `creditos.py`), CSRF (`proteger_csrf`) y SQL parametrizado. | `consultas.py:318-326` sobrescribe `diagnostico_resumido` y `notas_clinicas` sin historial de versiones, firmas ni *checksums* de integridad clínica; `admin.py:60` omite `FOR UPDATE`. |
| **HIPAA-06** | `§164.312(d)` *Person or Entity Authentication* | Verificación robusta de identidad de usuarios y servicios que acceden a *ePHI*. | **Parcial** | `scrypt` (`seguridad.py:20`), rate-limit en MySQL (`rate_limit_intentos`), revocación de `sid`, `hmac.compare_digest` en `internas.py:23` y `mock-api/app.py:45`. | Sin **MFA** para profesionales/admin, contraseñas mínimas de `8` caracteres sin lista de brechas (`seguridad.py:30`) y sin cambio/recuperación segura de contraseña. |
| **HIPAA-07** | `§164.312(e)(1)` *Transmission Security* | Protección contra acceso no autorizado a *ePHI* transmitida por redes electrónicas. | **No cumple** | `SESSION_COOKIE_SECURE=True` en producción (`config.py:128`), plantilla `frontend/nginx.tls.conf` y HSTS condicional (`__init__.py:43-44`). | Nginx sirve por HTTP en la configuración activa (`H05`); **`correo.py:22` envía correos sin `STARTTLS`/auth exponiendo diagnósticos clínicos en el cuerpo (`consultas.py:335`)**; `db.py:8` y `api_externa.py:27` no obligan TLS. |
| **HIPAA-08** | `§164.308(a)(7)` *Contingency Plan — Data Backup* | Copias de seguridad recuperables y verificadas de la información clínica. | **No cumple** | Volúmenes Docker locales `db-datos` y `uploads-datos` (`docker-compose.yml:129-131`). | Ausencia total de estrategia automatizada, cifrada y probada de respaldo y restauración ante desastres. |

---

## Fase 9 — Determinación del nivel de cumplimiento normativo

Evaluación cuantitativa correspondiente al punto **9** de [roadmap.md](./roadmap.md), derivada directamente de la lista de chequeo estricta de la **Fase 8** (`30` controles evaluados en total entre los tres marcos seleccionados).

### 9.1 Metodología de cálculo y porcentajes de cumplimiento

Para ofrecer una lectura transparente y no inflar la madurez del sistema, el cumplimiento se reporta bajo tres métricas complementarias:
- **Cumplimiento estricto (%):** $\frac{\text{Cumple}}{\text{Total}} \times 100$ (solo cuentan los controles satisfechos al 100 % sin brechas).
- **Cumplimiento ponderado (%):** $\frac{(\text{Cumple} \times 1.0) + (\text{Parcial} \times 0.5)}{\text{Total}} \times 100$ (métrica estándar de madurez en *gap assessments*).
- **Cobertura base (%):** $\frac{\text{Cumple} + \text{Parcial}}{\text{Total}} \times 100$ (porcentaje de requisitos que ya cuentan con implementación técnica total o parcial).

| Marco de referencia | Evaluados | Cumple (`1.0`) | Parcial (`0.5`) | No cumple (`0.0`) | Cumplimiento estricto | Cumplimiento ponderado | Cobertura base (total + parcial) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISO/IEC 27001:2022 (Anexo A)** | `10` | `0` (`0.0 %`) | `7` (`70.0 %`) | `3` (`30.0 %`) | **0.0 %** | **35.0 %** | **70.0 %** |
| **OWASP ASVS v4.0 (Nivel 2)** | `12` | `2` (`16.7 %`) | `8` (`66.7 %`) | `2` (`16.7 %`) | **16.7 %** | **50.0 %** | **83.3 %** |
| **HIPAA Security Rule (`45 CFR §164.312` / `§164.308`)** | `8` | `0` (`0.0 %`) | `4` (`50.0 %`) | `4` (`50.0 %`) | **0.0 %** | **25.0 %** | **50.0 %** |
| **Consolidado global** | **`30`** | **`2` (`6.7 %`)** | **`19` (`63.3 %`)** | **`9` (`30.0 %`)** | **6.7 %** | **38.3 %** | **70.0 %** |

### 9.2 Clasificación de controles y brechas priorizadas

#### A. Controles implementados íntegramente (`2 / 30` — `6.7 %`)
- **`ASVS-06` (`V4.2` Protección CSRF):** Validado por `@app.before_request proteger_csrf` (`backend/app/__init__.py:34-36`), `hmac.compare_digest` en `seguridad.py:47-60`, `SameSite=Lax`, pruebas en vivo (`HTTP 403` sin/con token inválido), `test_remediaciones.py` y `PASS [10202]` en OWASP ZAP.
- **`ASVS-07` (`V5.3 / V12.6` Prevención de SQLi y SSRF):** Validado por consultas 100 % parametrizadas en `models/db.py`, `api_externa.py:url_segura()` con `allow_redirects=False` y lista blanca de esquemas (`test_api_externa.py`, Bandit `0` SQLi).

#### B. Controles implementados parcialmente que requieren mejoras (`19 / 30` — `63.3 %`)
1. **Autenticación y ciclo de sesiones (`ISO-03`, `ASVS-01`, `ASVS-02`, `ASVS-03`, `ASVS-04`, `HIPAA-02`, `HIPAA-06`):** Aunque cuentan con `scrypt`, rate-limit en MySQL y revocación de `sid` en logout, requieren incorporar **MFA** (especialmente para `admin`/profesionales), subir longitud mínima a `12+` caracteres con bloqueo de contraseñas filtradas (`seguridad.py:30`), agregar flujos de cambio/recuperación de contraseña, *idle timeout* (`config.py:129`), revocación masiva de sesiones, prefijo `__Host-` en cookie y control anti-enumeración/rate-limit en `/api/creditos/transferir` (`creditos.py:72-78`).
2. **Control de acceso, integridad clínica, archivos y cabeceras (`ISO-01`, `ISO-10`, `ASVS-05`, `ASVS-08`, `ASVS-12`, `HIPAA-01`, `HIPAA-05`):** Requieren revocar o acotar el acceso a métricas wearable tras finalizar la consulta (`consultas.py:235`), versionar/auditar modificaciones de notas clínicas (`consultas.py:318-326`), bloquear `aprobar_solicitud` con `FOR UPDATE` (`admin.py:60`), re-codificar imágenes subidas eliminando metadatos EXIF (`archivos.py:14-48`), ocultar la cabecera `Content-Security-Policy` duplicada en `/api/archivos/tarjeta/<id>` (`generales.py:189` vs. `nginx.conf:15`), añadir cabeceras `COOP`/`CORP` y acotar `except Exception: continue` (`wearables.py:173`).
3. **Contenedores, red, secretos y CI/CD (`ISO-02`, `ISO-04`, `ISO-05`, `ISO-08`, `ASVS-09`):** Requieren extender `cap_drop: [ALL]`, `read_only` y límites de CPU/memoria/PIDs al resto de servicios, segmentar redes Docker (`frontend_net` vs. `internal_net`), separar el Compose de producción de `seed`/`mock-api`/`mailpit`, hacer que `SECRET_KEY` débil aborte el arranque en producción (`config.py:114-115`), integrar gestor de secretos y automatizar SAST/SCA/DAST autenticado en CI/CD.

#### C. Controles no implementados — brechas críticas previas a producción (`9 / 30` — `30.0 %`)
1. **Cifrado en tránsito y en reposo (`ISO-09`, `ASVS-11`, `HIPAA-03`, `HIPAA-07`):** Activar TLS 1.2/1.3 en Nginx con certificados válidos (`frontend/nginx.tls.conf`, `H05`), habilitar `STARTTLS` + autenticación en `services/correo.py:22` **y retirar el diagnóstico clínico del cuerpo del correo** (`consultas.py:335`), exigir TLS en MySQL (`models/db.py:8`) y `https://` en `api_externa.py:27`, e implementar cifrado en reposo para notas clínicas, métricas wearable y tarjetas profesionales.
2. **Registro y auditoría clínica/seguridad (`ISO-07`, `ASVS-10`, `HIPAA-04`):** Crear bitácora estructurada e inmutable de eventos de seguridad y accesos a *ePHI* (intentos fallidos de login, bloqueos `429`, aprobaciones/rechazos, transferencias, lectura/edición de notas clínicas y tarjetas) y configurar rotación de logs en `worker/src/robot.cpp:35`.
3. **Respaldo y recuperación (`ISO-06`, `HIPAA-08`):** Definir y automatizar copias de seguridad cifradas de `db-datos` y `uploads-datos` con pruebas periódicas de restauración ante contingencias.

### 9.3 Síntesis de evidencia que sustenta la evaluación

- **Evidencia de implementación (Fase 4):** Commits `d94cd10`, `1d5f15f`, `414571c` (comparación verificable mediante `git diff e6eed20..414571c`) y `247` pruebas automatizadas pasando (`pytest`).
- **Evidencia de escaneos (Fases 5 y 6):** Trivy `0.74.0` (`0` vulnerabilidades/secretos/misconfigs `MEDIUM+`), Bandit `1.9.4` (`0` High/Medium, `2` Low), OWASP ZAP (`65 PASS`, `0 FAIL`, `3 WARN` bajas/informativas) y verificación dinámica en vivo sobre `H01`, `H03`, `H04`, `H06`, `H07`, `H08` y `H09`.
- **Evidencia de brechas (Fase 8):** Inspección directa de `consultas.py`, `correo.py`, `archivos.py`, `generales.py`, `creditos.py`, `admin.py`, `auth.py`, `seguridad.py`, `config.py`, `db.py`, `api_externa.py`, `wearables.py`, `robot.cpp`, `02-healthsync.sql` y `docker-compose.yml`.

### 9.4 Conclusión del nivel de madurez

Con un **cumplimiento ponderado global del `38.3 %`** (`35.0 %` en `ISO/IEC 27001:2022`, `50.0 %` en `OWASP ASVS v4.0 Nivel 2` y `25.0 %` en `HIPAA Security Rule`) y una **cobertura técnica base del `70.0 %`**, HealthSync muestra una **mejora sustancial tras remediar los hallazgos de auditoría (`H01`–`H09`)**, alcanzando un estado sólido para entorno de laboratorio/académico, pero **no apto todavía para producción con datos clínicos reales** mientras no se cierren las tres brechas críticas (`Cifrado en tránsito/reposo y privacidad de correos`, `Auditoría de eventos de seguridad/ePHI` y `Respaldos`, junto con `MFA`, *idle timeout* y segmentación de red Docker).
