# Informe Final de Remediación de Seguridad y Cumplimiento Normativo — HealthSync

**Fecha:** 13 de diciembre de 2026  
**Rama de trabajo:** `jorge/remediaciones` (base `e6eed20`, commits de remediación `d94cd10`, `1d5f15f`, `414571c`)  
**Documentos fuente:** [matriz riesgos.md](./matriz%20riesgos.md) · [roadmap.md](./roadmap.md) · [workspace.md](./workspace.md)

---

## 1. Resumen ejecutivo

El presente informe consolida las actividades de verificación, planificación, remediación técnica, re-escaneo automatizado y evaluación de cumplimiento normativo ejecutadas sobre la plataforma de salud digital **HealthSync** a partir de los 9 hallazgos y observaciones reportados en la auditoría inicial (`H01`–`H09`).

### Resultados principales
- **Remediación de hallazgos de auditoría (`8/9` cerrados en código y ejecución viva; `1/9` mitigado a nivel de configuración):**
  - Se corrigieron y verificaron en entorno vivo los hallazgos **Altos** confirmados o potenciales en código (`H02` credenciales por defecto y `H06` revocación de sesión en servidor), los hallazgos **Medios** (`H03` Nginx no privilegiado, `H04` CSP estricta sin `'unsafe-inline'` ni cabeceras duplicadas, `H07` rate-limit persistente en BD compartido entre workers), el hallazgo **Bajo** (`H08` validación en tiempo constante del simulador) y la incidencia operativa `H09` (autenticación de workers C++).
  - Se verificó dinámicamente `H01` (control CSRF operativo con rechazo HTTP `403`), descartándolo como brecha activa.
  - `H05` (transporte HTTPS y cookie `Secure`) quedó configurado de forma segura por defecto para producción y respaldado con plantilla TLS dedicada, permaneciendo abierto únicamente el despliegue operativo de certificados válidos en el entorno productivo destino.
- **Verificación por escaneos automatizados (`0` fallos críticos/altos/medios):**
  - **SAST (`Bandit 1.9.4`):** `0` hallazgos Críticos/Altos/Medios (`2` Bajas sin impacto explotable).
  - **SCA / Secretos / Contenedores (`Trivy 0.74.0`):** `0` vulnerabilidades en dependencias `pip`/`npm`, `0` secretos expuestos y `0` misconfiguraciones `MEDIUM+` en los 4 Dockerfiles.
  - **DAST (`OWASP ZAP stable`):** `65 PASS`, `0 FAIL` y `3 WARN` bajas/informativas, con aprobación explícita de `CSP [10055]` y `Anti-CSRF [10202]`.
  - **Pruebas unitarias y de seguridad (`pytest`):** `247 passed` (`230` pruebas base + `17` pruebas nuevas específicas de remediación).
- **Evaluación estricta de cumplimiento normativo (`30` controles en `3` marcos):**
  - Se evaluó la aplicación con criterio estricto frente a **ISO/IEC 27001:2022**, **OWASP ASVS v4.0 (Nivel 2)** y **HIPAA Security Rule** (`PCI DSS v4.0` no aplica al alcance actual por no procesar tarjetas de pago).
  - Se obtuvo un **cumplimiento ponderado global del `38.3 %`** (`6.7 %` estricto y `70.0 %` de cobertura técnica base), evidenciando una postura sólida para laboratorio/entorno controlado, pero con **brechas críticas estructurales** previas a producción real con datos clínicos (cifrado en tránsito SMTP/BD y en reposo, bitácora de auditoría clínica, respaldos automatizados, MFA y segmentación de red Docker).

---

## 2. Alcance, verificación inicial y priorización de hallazgos

### 2.1 Verificación técnica previa contra el código fuente

Al contrastar [matriz riesgos.md](./matriz%20riesgos.md) con el código fuente real (estado base `e6eed20`), se confirmaron los 9 ítems reportados y se registraron precisiones y hallazgos adicionales relevantes:

1. **Credenciales adicionales en `H02`:** Además del fallback `SEED_PASSWORD` en `backend/app/seed.py:180`, se detectó una segunda contraseña fija en `backend/app/seed.py:195` (`ADMIN_PASSWORD`) y un valor por defecto para `MYSQL_PASSWORD` en `docker-compose.yml:10,47,66`.
2. **Aclaraciones de `H04`:** `frontend/nginx.conf:4` ya incluía `server_tokens off;` (no exponía versión de Nginx), pero `backend/app/__init__.py:40-42` y Nginx duplicaban cabeceras en `/api/*`, y existían `7` atributos `style="..."` en vistas Vue que obligaban a mantener `'unsafe-inline'`.
3. **Corrección de rutas del informe auditor:** El cierre de sesión de `H06` reside en `backend/app/controllers/auth.py:201-204` (no `routes/auth.py`), la definición Compose de `H08` en `docker-compose.yml` (no `dockercompose.yml`) y la cabecera de `H04` es `X-Frame-Options`.
4. **Cobertura `H01` y causa de `H09`:** Se confirmó que `@app.before_request proteger_csrf` (`backend/app/__init__.py:34-36` y `backend/app/services/seguridad.py:47-60`) cubre todas las rutas mutantes autenticadas, y que `H09` obedecía al rechazo HTTP `401` en `backend/app/controllers/internas.py:19-24` ante `WORKER_TOKEN` vacío o no propagado hacia `worker-validador` y `worker-monitor` (carentes de `env_file: .env` en `docker-compose.yml`).

### 2.2 Evaluación CVSS v3.1 y orden de atención

Para la clasificación de criticidad se aplicó **CVSS v3.1 (FIRST)** cruzado con el impacto de negocio sobre HealthSync (datos clínicos, roles administrativos y saldos de créditos):

| Orden | ID | Hallazgo / Observación | Vector CVSS v3.1 Base | Score | Severidad | Impacto en negocio y prioridad |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- |
| **1** | **H02** | Credenciales semilla predeterminadas | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` *(9.1 si AC:L)* | **7.4** | **Alta** *(Crítica por defecto)* | Acceso administrativo/profesional directo sobre datos clínicos y créditos (**P1 — Etapa 1**). |
| **2** | **H05** | Transporte HTTP en claro y cookie sin `Secure` | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** *(condicional)* | Interceptación MitM de credenciales y `hs_sesion` fuera de `127.0.0.1` (**P1 producción — Etapa 1**). |
| **3** | **H06** | Ausencia de revocación de sesión en servidor | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** *(potencial)* | Reutilización de cookie válida hasta `8 h` tras logout (**P1 — Etapa 1**). |
| **4** | **H09** | Workers internos con HTTP `401` recurrentes | N/A *(incidencia operativa)* | **0.0** | **Informativa** | Bloquea evaluación de alertas clínicas y validación automática (**P1 diagnóstico — Etapa 1**). |
| **5** | **H01** | Protección CSRF personalizada (`S4502`) | `AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:H/A:N` *(hipotético)* | **5.3** | **Media** *(probable FP)* | Control presente en código; requiere prueba dinámica de cierre (**P1 verificar — Etapa 1**). |
| **6** | **H07** | Rate-limit en memoria por proceso | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N` | **5.9** | **Media** | Umbral duplicado entre 2 workers y pérdida en reinicios (**P2 — Etapa 2**). |
| **7** | **H03** | Contenedor Nginx sin usuario no privilegiado | `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` | **4.8** | **Media** | Aumenta impacto post-compromiso en proxy frontend (**P2 — Etapa 2**). |
| **8** | **H04** | CSP con `'unsafe-inline'` y cabeceras duplicadas | `AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.2** | **Media** | Debilita defensa en profundidad frente a inyección CSS (**P2 — Etapa 2**). |
| **9** | **H08** | Validación débil de Bearer en simulador | `AV:A/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N` | **3.1** | **Baja** | Red interna Docker y datos exclusivamente sintéticos (**P3 — Etapa 3**). |

---

## 3. Plan de remediación ejecutado

El plan de trabajo se estructuró en tres etapas secuenciales con responsables por rol técnico, cronograma estimado (`2026-12-13` al `2026-12-17`) y criterios verificables de cierre:

| Etapa | ID | Acciones correctivas planificadas | Prioridad | Responsable | Fecha estimada | Justificación y criterio de cierre |
| :---: | :---: | :--- | :---: | :--- | :---: | :--- |
| **Etapa 1** | **H09** | Sincronizar carga de entorno y exigir token interno no vacío entre backend y workers en orquestación. | `P1 diagnóstico` | DevOps / Backend | `2026-12-13` | Restablece alertas clínicas y validación automática. Cierre: HTTP `200` continuo en logs de ambos workers. |
| **Etapa 1** | **H01** | Ejecutar pruebas dinámicas sobre rutas mutantes con token ausente, inválido y válido para descartar falso positivo `S4502`. | `P1 verificar` | Seguridad / QA + Backend | `2026-12-13` | Evita refactorización innecesaria validando control existente. Cierre: rechazo HTTP `403` consistente. |
| **Etapa 1** | **H02** | Eliminar contraseñas por defecto en script semilla y Compose; exigir secretos externos y desactivar semilla automática en producción. | `P1` | Backend + DevOps | `2026-12-14` | Previene acceso directo sin fuerza bruta. Cierre: fallo controlado al arranque sin secreto o en producción. |
| **Etapa 1** | **H05** | Activar bandera `Secure` por defecto fuera de desarrollo, emitir HSTS solo sobre HTTPS y proveer configuración TLS para Nginx. | `P1 producción` | DevOps + Backend | `2026-12-14` | Protege credenciales y cookies en tránsito. Cierre: `Secure` activo en producción y plantilla TLS validada. |
| **Etapa 1** | **H06** | Incorporar identificador de sesión (`sid`) validado y revocable en base de datos al cerrar sesión. | `P1` | Backend + Seguridad / QA | `2026-12-14` | Impide reutilizar cookies tras logout voluntario. Cierre: HTTP `401` ante reenvío de cookie posterior a `/salir`. |
| **Etapa 2** | **H07** | Migrar contadores de intentos fallidos a almacén compartido en base de datos y añadir límite global por IP. | `P2` | Backend | `2026-12-15` | Evita evasión por distribución entre workers o reinicios. Cierre: HTTP `429` consistente entre workers. |
| **Etapa 2** | **H03** | Ejecutar contenedor Nginx con usuario no privilegiado, puerto alto (`>1024`) y capacidades mínimas. | `P2` | DevOps | `2026-12-16` | Aplica mínimo privilegio en frontend. Cierre: `UID != 0` en ejecución y proxy operativo. |
| **Etapa 2** | **H04** | Migrar estilos en línea de vistas Vue a CSS externo, retirar `'unsafe-inline'` de CSP y centralizar cabeceras en Nginx. | `P2` | Frontend + DevOps / Backend | `2026-12-16` | Refuerza mitigación en navegador y elimina duplicidad. Cierre: CSP sin `'unsafe-inline'` y `0` cabeceras repetidas. |
| **Etapa 3** | **H08** | Validar secreto real en tiempo constante en el simulador externo y bloquear su ejecución en producción. | `P3` | Backend + DevOps | `2026-12-17` | Reduce riesgo de pivote interno en datos sintéticos. Cierre: HTTP `401` con token arbitrario y `403` en producción. |

---

## 4. Modificaciones realizadas y evidencias verificables

Las correcciones se implementaron mediante tres commits atómicos verificables en el historial Git (`git log --stat e6eed20..414571c` y `git diff e6eed20..414571c`):

### 4.1 Detalle de commits y cambios por archivo

| Commit | Alcance | Hallazgos | Archivos modificados / creados | Cambios implementados |
| :--- | :--- | :---: | :--- | :--- |
| **`d94cd10`** | Backend, BD y pruebas | `H02`, `H05`, `H06`, `H07`, `H01` | `database/init/02-healthsync.sql`, `backend/app/seed.py`, `backend/app/config.py`, `backend/app/__init__.py`, `backend/app/services/seguridad.py`, `backend/app/controllers/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_remediaciones.py` | • Tablas `sesiones_revocadas` y `rate_limit_intentos` en MySQL.<br>• Eliminación de contraseñas fallback en `seed.py` (`_obtener_secreto_obligatorio`) y bloqueo en `APP_ENV=production` sin `ALLOW_SEED=true`.<br>• `_session_cookie_secure()` activo por defecto en producción y `Strict-Transport-Security` condicional a HTTPS.<br>• Emisión obligatoria de `sid` en `/ingresar`, verificación y revocación en servidor en `/salir`.<br>• `_verificar_rate_limit_db()` con `autocommit=True` compartido entre workers + límite por IP `login-ip:{ip}` (`30/300s`).<br>• Creación de `17` pruebas dedicadas en `backend/tests/test_remediaciones.py`. |
| **`1d5f15f`** | Frontend y Nginx | `H03`, `H04`, `H05` | `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/nginx.tls.conf`, `frontend/src/styles.css`, `frontend/src/main.js`, `frontend/src/views/AdminView.vue`, `frontend/src/views/ConsultasView.vue`, `frontend/src/views/PanelView.vue`, `frontend/src/views/WearablesView.vue` | • Nginx no privilegiado con `USER nginx` (`uid=101`), `pid /tmp/nginx.pid` y puerto `8080`.<br>• Extracción de los `7` `style="..."` en vistas Vue a clases en `frontend/src/styles.css`.<br>• Retiro de `'unsafe-inline'` en `style-src` (`style-src 'self'`) y `proxy_hide_header` en `/api/` para `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`.<br>• Plantilla `frontend/nginx.tls.conf` (TLS 1.2/1.3, redirección 301 a HTTPS y HSTS). |
| **`414571c`** | Simulador e infraestructura | `H08`, `H09`, `H02`, `H03` | `mock-api/app.py`, `docker-compose.yml`, `.env.example` | • Validación `hmac.compare_digest` contra `EXTERNAL_API_KEY` y bloqueo `403` / `RuntimeError` en `APP_ENV=production` en `mock-api/app.py`.<br>• `env_file: .env` y `${WORKER_TOKEN:?...}` en `worker-validador` y `worker-monitor`.<br>• Eliminación de contraseñas por defecto en `docker-compose.yml` y `.env.example`.<br>• `cap_drop: [ALL]` y mapeo `8080` para el servicio `web`. |

### 4.2 Evidencia de pruebas automatizadas post-remediación
- **Suite `pytest` completa:** **`247 passed`** (`0` fallos), incluyendo las `17` pruebas de verificación de `H01`, `H02`, `H05`, `H06`, `H07` y `H08`.
- **Verificación de estáticos y contenedor frontend:** `0` atributos `style=`/`:style` restantes en `frontend/`, build de Vite/Docker limpio y ejecución de `healthsync-web-1` con `uid=101(nginx)` y `nginx -t` exitoso.

---

## 5. Escaneos automatizados y análisis comparativo

### 5.1 Resultados de herramientas automatizadas (post-remediación)

| Herramienta | Tipo | Alcance | Resultado observado |
| :--- | :--- | :--- | :--- |
| **Bandit `1.9.4`** | Estático (SAST) | `backend/app/` y `mock-api/app.py` (`2,667` LOC) | **0 Críticas/Altas/Medias**, `2` Bajas (`B311` PRNG determinista no criptográfico en `mock-api/app.py:71`; `B112` `except Exception: continue` en `wearables.py:173`). |
| **Trivy `0.74.0`** | Estático (SCA / Secretos / IaC) | Dependencias `pip`/`npm`, secretos y 4 Dockerfiles | **0 vulnerabilidades** (`MEDIUM+`), **0 secretos**, **0 misconfiguraciones** (`MEDIUM+`). |
| **OWASP ZAP `stable`** | Dinámico (DAST) | Stack vivo en `http://host.docker.internal:8081` | **`65 PASS`**, **`0 FAIL`**, **`3 WARN`** bajas/informativas (`[90004]` cabeceras COEP, `[10049]` caché estáticos, `[10109]` detección SPA); **`PASS: CSP [10055]`** y **`PASS [10202]`**. |
| **Pruebas HTTP / Docker en vivo** | Verificación funcional dirigida | Stack Docker Compose levantado con todos los servicios | `H01`: `403` sin/con CSRF inválido; `H03`: `uid=101(nginx)`; `H04`: `0` duplicados y `style-src 'self'`; `H06`: `401` en *replay* tras `/salir`; `H07`: `12`×`401` + `429` en intento 13 entre 2 workers; `H08`: `401` inválido / `200` válido; `H09`: logs de `worker-monitor` y `worker-validador` sin errores `401`. |

### 5.2 Comparativa antes vs. después e interpretación

| Estado post-intervención | Hallazgos | Interpretación |
| :--- | :---: | :--- |
| **Cerrados y verificados (`8/9`)** | `H01`, `H02`, `H03`, `H04`, `H06`, `H07`, `H08`, `H09` | Se eliminaron todas las vulnerabilidades **Altas** en código (`H02`, `H06`), todas las **Medias** (`H01`, `H03`, `H04`, `H07`), la **Baja** (`H08`) y el fallo operativo de los workers (`H09`). |
| **Mitigado en código; pendiente de despliegue (`1/9`)** | `H05` | `SESSION_COOKIE_SECURE=True` en producción y `frontend/nginx.tls.conf` quedan listos; su cierre definitivo depende de montar certificados TLS válidos en producción. |
| **Hallazgos menores nuevos** | `Bandit B311`, `Bandit B112`, `ZAP [90004]` | `B311` es falso positivo funcional; `B112` y `[90004]` representan mejoras menores de mantenibilidad/endurecimiento sin riesgo explotable directo. |

---

## 6. Evaluación de cumplimiento normativo

### 6.1 Marcos seleccionados y justificación
Considerando el negocio de **HealthSync** (telemedicina con datos clínicos, métricas biométricas de wearables, validación profesional y créditos virtuales internos sin tarjetas bancarias), se seleccionaron tres marcos de referencia:
1. **`ISO/IEC 27001:2022` (Anexo A):** Gobernanza de seguridad de la información y controles tecnológicos (`A.5`, `A.8`).
2. **`OWASP ASVS v4.0` (Nivel 2):** Verificación técnica profunda de aplicaciones web/API con datos sensibles (`V2`–`V7`, `V9`, `V12`, `V14`).
3. **`HIPAA Security Rule` (`45 CFR §164.312` y `§164.308(a)(7)`):** Salvaguardas técnicas y de contingencia para información clínica electrónica (*ePHI*).
4. **Descarte de `PCI DSS v4.0`:** No aplicable al alcance actual, ya que el sistema opera únicamente con créditos internos virtuales sin almacenar, procesar ni transmitir datos de tarjetas de pago.

### 6.2 Lista de chequeo consolidada (`30` controles evaluados bajo auditoría estricta)

#### A. `ISO/IEC 27001:2022` — Anexo A (`10` controles)

| ID | Control | Estado | Evidencia principal en código | Brecha detectada (auditoría estricta) |
| :---: | :--- | :---: | :--- | :--- |
| **ISO-01** | `A.5.15` Control de acceso | **Parcial** | Roles (`config.py:11-15`), `@rol_requerido`, validación por ID. | Acceso wearable sigue abierto tras consulta `completada` (`consultas.py:235`); enumeración en `creditos.py:72-78`; falta `FOR UPDATE` en `admin.py:60`. |
| **ISO-02** | `A.8.2` Acceso privilegiado | **Parcial** | 4 contenedores propios no-root (`appuser`, `nginx`, `mock`, `workeruser`), `cap_drop: ALL` en `web`. | Falta `cap_drop: ALL`, `read_only` y límites de recursos (CPU/RAM/PIDs) en el resto de servicios. |
| **ISO-03** | `A.8.5` Autenticación segura | **Parcial** | `scrypt`, `rate_limit_intentos`, revocación de `sid`. | Sin MFA; mínimo de `8` chars sin lista anti-brechas (`seguridad.py:30`); sin cambio/recuperación de clave; sin *idle timeout*. |
| **ISO-04** | `A.8.8` Vulnerabilidades técnicas | **Parcial** | `247` pruebas `pytest`; Trivy, Bandit y ZAP sin `MEDIUM+`. | Sin pipeline CI/CD automático; DAST pasivo no autenticado; imágenes sin pineo `@sha256`. |
| **ISO-05** | `A.8.9` Gestión de configuración | **Parcial** | Guardias `APP_ENV=production` en `seed.py` y `mock-api`, `${VAR:?...}`. | Compose mezcla dev/prod; `config.py:114-115` autogenera `SECRET_KEY` en silencio en vez de fallar; doble CSP en `/api/archivos/tarjeta/<id>` (`generales.py:189`). |
| **ISO-06** | `A.8.13` Respaldo de información | **No cumple** | Volúmenes `db-datos` y `uploads-datos`. | Sin scripts, cifrado ni pruebas de respaldo/restauración en el repositorio. |
| **ISO-07** | `A.8.15` Registro de eventos | **No cumple** | Logs HTTP Gunicorn y excepciones en `__init__.py:64`. | Sin bitácora de auditoría de seguridad/clínica; `robot.cpp:35` escribe logs sin rotación. |
| **ISO-08** | `A.8.20` Seguridad de redes | **Parcial** | Servicios internos sin puertos al host; Nginx bloquea `/api/internal/*` (`403`). | Red Docker plana única (`healthsync_default`) sin segmentación entre capa web y capa de BD/interna. |
| **ISO-09** | `A.8.24` Criptografía | **No cumple** | `scrypt`, `hmac.compare_digest`, plantilla `nginx.tls.conf`. | Nginx HTTP activo; `correo.py:22` sin `STARTTLS` enviando diagnósticos (`consultas.py:335`); `db.py:8` y `api_externa.py:27` sin TLS forzado; sin cifrado en reposo. |
| **ISO-10** | `A.8.25 / A.8.28` Codificación segura | **Parcial** | SQL parametrizado, CSRF, SSRF, `247` pruebas. | Falta limpieza EXIF/re-codificación en `archivos.py:14-48`; `B112` en `wearables.py:173`; sin escape de `%`/`_` en `LIKE` (`generales.py:43`). |

#### B. `OWASP ASVS v4.0` — Nivel 2 (`12` controles)

| ID | Capítulo ASVS | Estado | Evidencia principal en código | Brecha detectada (auditoría estricta) |
| :---: | :--- | :---: | :--- | :--- |
| **ASVS-01** | `V2.1 / V2.4 / V2.8` Autenticación y MFA | **Parcial** | `scrypt` (`seguridad.py:20`), `seed.py` sin fallbacks. | Mínimo `8` chars sin lista de contraseñas filtradas, sin MFA y sin recuperación de contraseña. |
| **ASVS-02** | `V2.2` Anti-automatización | **Parcial** | `rate_limit_intentos` persistente en `/ingresar` y `/registro`. | Enumeración de correos en `/registro` (`409`) y `/creditos/transferir` (`404`); `ip_cliente()` confía en `X-Real-IP`. |
| **ASVS-03** | `V3.2 / V3.3` Ciclo de sesión | **Parcial** | `sid` de 32 bytes y revocación en `sesiones_revocadas`. | Sin *idle timeout* (`V3.3.2`) ni revocación masiva de sesiones de un usuario (`V3.3.3`). |
| **ASVS-04** | `V3.4` Cookies seguras | **Parcial** | `HttpOnly`, `SameSite=Lax`, `Secure=True` en producción. | `Secure=False` en desarrollo HTTP; sin prefijo `__Host-` en `hs_sesion`. |
| **ASVS-05** | `V4.1` Control de acceso | **Parcial** | Decoradores RBAC y validación de propiedad en controladores. | Acceso wearable persistente tras consulta `completada`; sin re-autenticación en transferencias; sin `FOR UPDATE` en `admin.py:60`. |
| **ASVS-06** | `V4.2` Protección CSRF | **Cumple** | `proteger_csrf` (`__init__.py:34-36`), `hmac.compare_digest`, `403` en vivo, `PASS [10202]` en ZAP. | — |
| **ASVS-07** | `V5.3 / V12.6` SQLi y SSRF | **Cumple** | Consultas parametrizadas (`db.py`), `url_segura()` (`allow_redirects=False`) y pruebas unitarias. | — |
| **ASVS-08** | `V12.1 / V12.5` Archivos | **Parcial** | Magic bytes (`PNG/JPG/WEBP`), `5 MB`, UUID, `ruta_tarjeta_segura()`. | Sin re-codificación de imagen ni limpieza de metadatos EXIF. |
| **ASVS-09** | `V6.4 / V14.1` Secretos y entorno | **Parcial** | `0` secretos en Trivy; `seed.py` y Compose con variables obligatorias. | `config.py:114-115` no aborta en producción ante `SECRET_KEY` débil; secretos en `.env` sin bóveda. |
| **ASVS-10** | `V7.1 / V7.2` Registro de seguridad | **No cumple** | Logging de excepciones Flask y accesos Gunicorn. | Sin bitácora de eventos de seguridad ni rotación en logs de `robot.cpp:35`. |
| **ASVS-11** | `V9.1 / V9.2` Cifrado en tránsito | **No cumple** | Plantilla `nginx.tls.conf` y HSTS condicional. | Nginx HTTP activo; SMTP sin `STARTTLS` enviando diagnósticos; MySQL y API externa sin TLS forzado. |
| **ASVS-12** | `V14.4` Cabeceras HTTP y CSP | **Parcial** | `style-src 'self'`, `script-src 'self'`, `PASS [10055]` en ZAP, `0` duplicados en `/` y `/api/config`. | Doble CSP residual en `/api/archivos/tarjeta/<id>` (`generales.py:189` vs. `nginx.conf:15`); sin `COOP`/`COEP`/`CORP`. |

#### C. `HIPAA Security Rule` (`45 CFR §164.312` y `§164.308(a)(7)` — `8` controles)

| ID | Salvaguarda HIPAA | Estado | Evidencia principal en código | Brecha detectada (auditoría estricta) |
| :---: | :--- | :---: | :--- | :--- |
| **HIPAA-01** | `§164.312(a)(1)` *Access Control* | **Parcial** | Identificación única, RBAC y `consentimiento_wearable` (`consultas.py:237`). | Acceso wearable no expira al completar consulta (`consultas.py:235`); sin acceso de emergencia (*break-glass*). |
| **HIPAA-02** | `§164.312(a)(2)(iii)` *Automatic Logoff* | **Parcial** | Expiración absoluta `8 h` (`config.py:129`) y revocación en `/salir`. | Sin cierre de sesión automático por inactividad (*idle timeout*). |
| **HIPAA-03** | `§164.312(a)(2)(iv)` *Encryption at Rest* | **No cumple** | Tablas clínicas (`02-healthsync.sql`) y tarjetas (`archivos.py`). | Notas clínicas, diagnósticos, métricas y tarjetas en claro en MySQL y disco. |
| **HIPAA-04** | `§164.312(b)` *Audit Controls* | **No cumple** | Logs HTTP Gunicorn y `robot.cpp:35`. | Sin trazabilidad de quién consulta o modifica registros clínicos (*ePHI*). |
| **HIPAA-05** | `§164.312(c)(1)` *Integrity* | **Parcial** | Transacciones `FOR UPDATE`, `CHECK` en BD, SQL parametrizado, CSRF. | `consultas.py:318-326` sobrescribe notas/diagnósticos sin historial ni firma de integridad. |
| **HIPAA-06** | `§164.312(d)` *Authentication* | **Parcial** | `scrypt`, rate-limit en MySQL, revocación de `sid`, `hmac.compare_digest`. | Sin MFA para profesionales/admin, contraseñas mínimas de `8` chars y sin recuperación de clave. |
| **HIPAA-07** | `§164.312(e)(1)` *Transmission Security* | **No cumple** | `SESSION_COOKIE_SECURE=True` en prod, `nginx.tls.conf`. | SMTP en claro con diagnósticos clínicos (`correo.py:22`, `consultas.py:335`), Nginx HTTP activo, MySQL/API sin TLS. |
| **HIPAA-08** | `§164.308(a)(7)` *Data Backup* | **No cumple** | Volúmenes Docker `db-datos` y `uploads-datos`. | Sin respaldos automatizados, cifrados ni pruebas de recuperación. |

### 6.3 Porcentajes de cumplimiento normativo

| Marco de referencia | Evaluados | Cumple (`1.0`) | Parcial (`0.5`) | No cumple (`0.0`) | Cumplimiento estricto | Cumplimiento ponderado | Cobertura base (total + parcial) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISO/IEC 27001:2022 (Anexo A)** | `10` | `0` (`0.0 %`) | `7` (`70.0 %`) | `3` (`30.0 %`) | **0.0 %** | **35.0 %** | **70.0 %** |
| **OWASP ASVS v4.0 (Nivel 2)** | `12` | `2` (`16.7 %`) | `8` (`66.7 %`) | `2` (`16.7 %`) | **16.7 %** | **50.0 %** | **83.3 %** |
| **HIPAA Security Rule** | `8` | `0` (`0.0 %`) | `4` (`50.0 %`) | `4` (`50.0 %`) | **0.0 %** | **25.0 %** | **50.0 %** |
| **Consolidado global** | **`30`** | **`2` (`6.7 %`)** | **`19` (`63.3 %`)** | **`9` (`30.0 %`)** | **6.7 %** | **38.3 %** | **70.0 %** |

---

## 7. Conclusiones y hoja de ruta recomendada

### 7.1 Valoración final del estado de seguridad
1. **Mejora verificable frente al estado inicial:** Las intervenciones eliminaron todos los riesgos técnicos **Altos**, **Medios** y **Bajos** identificados en la auditoría inicial (`8/9` ítems cerrados y `H05` mitigado por configuración), dejando `0` hallazgos `MEDIUM+` en Trivy, Bandit y OWASP ZAP y `247` pruebas automatizadas aprobadas.
2. **Adecuación por entorno:** La aplicación alcanza un nivel **sólido y seguro para entornos de laboratorio/desarrollo controlado**, con defensa robusta frente a inyección SQL, CSRF, SSRF, contraseñas débiles en semilla, secuestro de sesión post-logout y fuerza bruta entre procesos.
3. **Condición para paso a producción real en salud:** Bajo un criterio normativo estricto (`ISO 27001`, `ASVS Nivel 2`, `HIPAA`), un **cumplimiento ponderado del `38.3 %`** indica que **no debe desplegarse en producción con información clínica real** hasta resolver las brechas estructurales que no formaban parte del alcance de la auditoría inicial.

### 7.2 Prioridades recomendadas para el paso a producción
1. **Bloqueadores críticos (`P0` antes de producción):**
   - Activar `frontend/nginx.tls.conf` con certificados TLS válidos (`H05`), exigir TLS en MySQL y API externa, habilitar `STARTTLS` + autenticación SMTP y **retirar diagnósticos clínicos del cuerpo de los correos**.
   - Implementar cifrado en reposo para notas clínicas y archivos adjuntos, bitácora de auditoría de eventos de seguridad/accesos *ePHI* (con rotación de logs en workers) y respaldos automatizados cifrados con pruebas de restauración.
2. **Endurecimiento de identidad y acceso (`P1`):**
   - Incorporar MFA (obligatorio para `admin` y profesionales), elevar política de contraseñas a `12+` caracteres con filtro anti-brechas, añadir *idle timeout*, revocación masiva de sesiones, expiración del acceso wearable tras consulta `completada` y mitigación de enumeración de correos en registro y transferencias.
3. **Aislamiento e ingeniería DevSecOps (`P2`):**
   - Segmentar redes Docker (`frontend_net` / `internal_net`), extender `cap_drop: [ALL]` y límites de recursos a todos los contenedores, eliminar el doble `Content-Security-Policy` en descarga de tarjetas, limpiar metadatos EXIF en cargas de imagen y automatizar SAST/SCA/DAST autenticado en CI/CD.
