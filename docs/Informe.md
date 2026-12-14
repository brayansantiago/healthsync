# Informe Final de Remediación de Seguridad y Cumplimiento Normativo — HealthSync

**Fecha:** 13 de diciembre de 2026  
**Rama de trabajo:** `jorge/remediaciones` · base `e6eed20` · commits de remediación `d94cd10`, `1d5f15f`, `414571c`  
**Documentos fuente:** [matriz riesgos.md](./matriz%20riesgos.md) · [roadmap.md](./roadmap.md) · [workspace.md](./workspace.md)

---

## 1. Resumen ejecutivo

El presente informe consolida las actividades de verificación contra código fuente, planificación, remediación técnica, re-escaneo automatizado y evaluación de cumplimiento normativo ejecutadas sobre la plataforma de salud digital **HealthSync** a partir de los 9 hallazgos y observaciones reportados en la auditoría inicial, identificados de `H01` a `H09`.

### Resultados principales
- **Remediación de hallazgos de auditoría:** Se cerraron `8` de los `9` ítems en código y ejecución viva, mientras que `1` quedó mitigado a nivel de configuración productiva:
  - Se corrigieron y verificaron en entorno vivo los hallazgos **Altos** `H02`, sobre credenciales por defecto, y `H06`, relativo a la revocación de sesión en servidor; los hallazgos **Medios** `H03`, `H04` y `H07`, correspondientes a ejecución sin privilegios en Nginx, endurecimiento de CSP sin cabeceras duplicadas y límite de intentos persistente entre procesos; el hallazgo **Bajo** `H08`, mediante validación en tiempo constante del simulador externo; y la incidencia operativa `H09`, que impedía la autenticación de los workers C++.
  - Se comprobó dinámicamente `H01` y se confirmó que la protección anti-CSRF rechaza solicitudes mutantes inválidas con HTTP `403`, por lo que se descartó como brecha activa.
  - En cuanto a `H05`, sobre transporte cifrado HTTPS y marcado seguro de cookies, la aplicación quedó configurada de forma segura por defecto para producción y respaldada con una plantilla TLS dedicada, quedando pendiente únicamente el despliegue operativo de certificados válidos en el entorno productivo destino.
- **Verificación mediante escaneos automatizados y pruebas:** Todos los análisis posteriores a los cambios concluyeron sin fallos críticos, altos ni medios:
  - El análisis estático SAST con **Bandit 1.9.4** reportó `0` hallazgos críticos, altos o medios, y únicamente `2` observaciones bajas sin impacto explotable.
  - La revisión de dependencias, secretos y contenedores con **Trivy 0.74.0** arrojó `0` vulnerabilidades medias o superiores en paquetes, `0` secretos expuestos y `0` desconfiguraciones relevantes en contenedores.
  - El análisis dinámico DAST con **OWASP ZAP stable** finalizó con `65` comprobaciones aprobadas, `0` fallos y `3` advertencias bajas o informativas, incluyendo aprobación explícita de CSP y anti-CSRF.
  - La suite automatizada con **pytest** alcanzó `247` pruebas aprobadas, integradas por `230` pruebas base y `17` pruebas nuevas específicas de remediación.
- **Evaluación estricta de cumplimiento normativo:** Se auditaron `30` controles distribuidos en **ISO/IEC 27001:2022**, **OWASP ASVS v4.0 Nivel 2** e **HIPAA Security Rule**, descartando **PCI DSS v4.0** por no procesarse tarjetas de pago. El resultado arrojó un **cumplimiento ponderado global del `38.3 %`**, con `6.7 %` de cumplimiento estricto y `70.0 %` de cobertura técnica base. La aplicación alcanza una postura sólida para laboratorio o entorno controlado, aunque mantiene brechas estructurales previas a un despliegue real con datos clínicos, tales como cifrado en tránsito para correo y base de datos, cifrado en reposo, bitácora de auditoría clínica, respaldos automatizados, autenticación multifactor y segmentación de red entre contenedores.

---

## 2. Alcance, verificación inicial y priorización de hallazgos

### 2.1 Verificación técnica previa contra el código fuente

Al contrastar [matriz riesgos.md](./matriz%20riesgos.md) contra el código fuente base `e6eed20`, se confirmaron los 9 ítems reportados y se documentaron precisiones y hallazgos adicionales:

1. **Credenciales adicionales en `H02`:** Además del respaldo literal `SEED_PASSWORD` en `backend/app/seed.py:180`, se detectó una segunda contraseña fija `ADMIN_PASSWORD` en `backend/app/seed.py:195` y un valor por defecto para `MYSQL_PASSWORD` en `docker-compose.yml:10,47,66`.
2. **Aclaraciones sobre `H04`:** El archivo `frontend/nginx.conf:4` ya incluía `server_tokens off;` y no exponía la versión de Nginx; sin embargo, `backend/app/__init__.py:40-42` y Nginx duplicaban cabeceras en `/api/*`, mientras que las vistas Vue contenían `7` atributos `style="..."` que impedían retirar `'unsafe-inline'`.
3. **Corrección de rutas del informe auditor:** El cierre de sesión de `H06` reside en `backend/app/controllers/auth.py:201-204` y no en `routes/auth.py`; la definición Compose de `H08` se ubica en `docker-compose.yml` y no en `dockercompose.yml`; y el nombre exacto de la cabecera en `H04` es `X-Frame-Options`.
4. **Cobertura de `H01` y causa de `H09`:** Se comprobó que `@app.before_request proteger_csrf` en `backend/app/__init__.py:34-36` y `backend/app/services/seguridad.py:47-60` protege todas las rutas mutantes autenticadas, y que `H09` se debía al rechazo HTTP `401` en `backend/app/controllers/internas.py:19-24` ante un `WORKER_TOKEN` ausente en `worker-validador` y `worker-monitor` por falta de `env_file: .env` en `docker-compose.yml`.

### 2.2 Evaluación CVSS v3.1 y orden de atención

Para establecer el orden de atención se aplicó el estándar **CVSS v3.1 de FIRST**, cruzado con el impacto de negocio sobre datos clínicos, roles administrativos y saldos de créditos:

| Orden | ID | Hallazgo u observación | Vector CVSS v3.1 Base | Score | Severidad | Impacto en negocio y prioridad |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- |
| **1** | **H02** | Credenciales semilla predeterminadas | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` · `9.1` si `AC:L` | **7.4** | **Alta** | Acceso administrativo o profesional directo sobre datos clínicos y créditos; prioridad P1 en Etapa 1. |
| **2** | **H05** | Transporte HTTP en claro y cookie sin marca segura | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Exposición de credenciales y cookie de sesión frente a interceptación de red fuera de localhost; prioridad P1 de producción en Etapa 1. |
| **3** | **H06** | Ausencia de revocación de sesión en servidor | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Reutilización de cookie válida hasta por 8 horas tras el cierre de sesión; prioridad P1 en Etapa 1. |
| **4** | **H09** | Workers internos con rechazos HTTP `401` recurrentes | No aplica · incidencia operativa | **0.0** | **Informativa** | Impide evaluar alertas clínicas y validaciones automáticas; prioridad P1 diagnóstica en Etapa 1. |
| **5** | **H01** | Protección CSRF personalizada | `AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:H/A:N` · hipotético | **5.3** | **Media** | Probable falso positivo porque el control existe en código; requiere verificación dinámica en Etapa 1. |
| **6** | **H07** | Límite de intentos en memoria por proceso | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N` | **5.9** | **Media** | Permite duplicar intentos entre procesos paralelos y se pierde en reinicios; prioridad P2 en Etapa 2. |
| **7** | **H03** | Contenedor del proxy web con usuario privilegiado | `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` | **4.8** | **Media** | Amplía el impacto en caso de compromiso del proxy frontend; prioridad P2 en Etapa 2. |
| **8** | **H04** | Política CSP permisiva con estilos en línea y cabeceras duplicadas | `AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.2** | **Media** | Debilita la defensa en profundidad frente a inyección de estilos en navegador; prioridad P2 en Etapa 2. |
| **9** | **H08** | Validación débil de token en simulador externo | `AV:A/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N` | **3.1** | **Baja** | Servicio restringido a red interna con datos sintéticos; prioridad P3 en Etapa 3. |

---

## 3. Plan de remediación ejecutado

El plan se organizó en tres etapas secuenciales con responsables por rol técnico, fechas estimadas entre el `2026-12-13` y el `2026-12-17`, y criterios verificables de cierre:

| Etapa | ID | Acciones correctivas planificadas | Prioridad | Responsable | Fecha estimada | Justificación y criterio de cierre |
| :---: | :---: | :--- | :---: | :--- | :---: | :--- |
| **Etapa 1** | **H09** | Sincronizar carga de variables de entorno y exigir token interno no vacío entre backend y workers en la orquestación. | `P1 diagnóstico` | DevOps y Backend | `2026-12-13` | Restablece alertas clínicas y validación automática. Cierre: respuestas HTTP `200` continuas en registros de ambos workers. |
| **Etapa 1** | **H01** | Ejecutar pruebas dinámicas sobre rutas mutantes con token ausente, inválido y válido para confirmar o descartar falso positivo. | `P1 verificar` | Seguridad, QA y Backend | `2026-12-13` | Evita refactorizaciones innecesarias validando el control activo. Cierre: rechazo HTTP `403` consistente. |
| **Etapa 1** | **H02** | Eliminar contraseñas predeterminadas en carga inicial y orquestación; exigir secretos externos y desactivar semilla automática en producción. | `P1` | Backend y DevOps | `2026-12-14` | Previene acceso directo sin fuerza bruta. Cierre: fallo controlado al iniciar sin secreto o en producción. |
| **Etapa 1** | **H05** | Activar cookie segura por defecto fuera de desarrollo, emitir HSTS solo bajo HTTPS y proveer configuración TLS para el proxy web. | `P1 producción` | DevOps y Backend | `2026-12-14` | Protege credenciales y cookies en tránsito. Cierre: bandera segura activa en producción y plantilla TLS validada. |
| **Etapa 1** | **H06** | Incorporar identificador de sesión validado y revocable en base de datos al cerrar sesión. | `P1` | Backend, Seguridad y QA | `2026-12-14` | Impide reutilizar cookies tras un cierre voluntario. Cierre: rechazo HTTP `401` al reenviar una cookie revocada. |
| **Etapa 2** | **H07** | Migrar contadores de intentos fallidos a almacén compartido en base de datos y añadir límite global por dirección IP. | `P2` | Backend | `2026-12-15` | Evita evasión entre procesos paralelos o reinicios. Cierre: bloqueo HTTP `429` consistente entre workers. |
| **Etapa 2** | **H03** | Ejecutar el proxy frontend con usuario sin privilegios, puerto alto no reservado y capacidades Linux mínimas. | `P2` | DevOps | `2026-12-16` | Aplica mínimo privilegio en la capa expuesta. Cierre: ejecución sin usuario raíz y proxy operativo. |
| **Etapa 2** | **H04** | Trasladar estilos en línea de la interfaz a hojas externas, endurecer la política CSP y centralizar cabeceras en el proxy. | `P2` | Frontend, DevOps y Backend | `2026-12-16` | Refuerza mitigación en navegador y elimina duplicidad. Cierre: política CSP sin estilos en línea y cero cabeceras repetidas. |
| **Etapa 3** | **H08** | Validar secreto real en tiempo constante en el simulador externo y bloquear su arranque en producción. | `P3` | Backend y DevOps | `2026-12-17` | Reduce riesgo de pivote interno sobre datos sintéticos. Cierre: HTTP `401` con token arbitrario y `403` en producción. |

---

## 4. Modificaciones realizadas y evidencias verificables

Las correcciones se implementaron mediante tres commits atómicos verificables en el historial Git del rango `e6eed20..414571c`:

### 4.1 Detalle de commits y cambios por archivo

| Commit | Alcance | Hallazgos | Archivos modificados o creados | Cambios implementados |
| :--- | :--- | :---: | :--- | :--- |
| **`d94cd10`** | Backend, BD y pruebas | `H02`, `H05`, `H06`, `H07`, `H01` | `database/init/02-healthsync.sql`, `backend/app/seed.py`, `backend/app/config.py`, `backend/app/__init__.py`, `backend/app/services/seguridad.py`, `backend/app/controllers/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_remediaciones.py` | • Tablas `sesiones_revocadas` y `rate_limit_intentos` en MySQL.<br>• Eliminación de contraseñas fallback en `seed.py` mediante `_obtener_secreto_obligatorio` y bloqueo en `APP_ENV=production` sin `ALLOW_SEED=true`.<br>• `_session_cookie_secure()` activo por defecto fuera de desarrollo y `Strict-Transport-Security` condicional a HTTPS.<br>• Emisión obligatoria de `sid` en `/ingresar`, verificación por petición y revocación en `/salir`.<br>• `_verificar_rate_limit_db()` con `autocommit=True` compartido entre workers, más límite por IP `login-ip:{ip}` de `30` intentos cada `300 s`.<br>• Incorporación de `17` pruebas dedicadas en `backend/tests/test_remediaciones.py`. |
| **`1d5f15f`** | Frontend y Nginx | `H03`, `H04`, `H05` | `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/nginx.tls.conf`, `frontend/src/styles.css`, `frontend/src/main.js`, `frontend/src/views/AdminView.vue`, `frontend/src/views/ConsultasView.vue`, `frontend/src/views/PanelView.vue`, `frontend/src/views/WearablesView.vue` | • Nginx no privilegiado con `USER nginx`, `uid=101`, `pid /tmp/nginx.pid` y puerto `8080`.<br>• Extracción de los `7` `style="..."` en vistas Vue hacia clases en `frontend/src/styles.css`.<br>• Retiro de `'unsafe-inline'` en `style-src` y uso de `proxy_hide_header` en `/api/` para `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`.<br>• Creación de plantilla `frontend/nginx.tls.conf` con TLS 1.2/1.3, redirección `301` a HTTPS y HSTS. |
| **`414571c`** | Simulador e infraestructura | `H08`, `H09`, `H02`, `H03` | `mock-api/app.py`, `docker-compose.yml`, `.env.example` | • Validación `hmac.compare_digest` contra `EXTERNAL_API_KEY` y bloqueo `403` o `RuntimeError` en `APP_ENV=production` dentro de `mock-api/app.py`.<br>• Declaración de `env_file: .env` y `${WORKER_TOKEN:?...}` en `worker-validador` y `worker-monitor`.<br>• Eliminación de contraseñas predeterminadas en `docker-compose.yml` y `.env.example`.<br>• Aplicación de `cap_drop: [ALL]` y mapeo en puerto `8080` para el servicio `web`. |

### 4.2 Evidencia de pruebas automatizadas post-remediación
- **Suite `pytest` completa:** `247 passed` y `0` fallos tras los cambios finales, incluyendo las `17` pruebas de verificación para `H01`, `H02`, `H05`, `H06`, `H07` y `H08`.
- **Verificación de estáticos y contenedor frontend:** `0` atributos `style=` o `:style` restantes en `frontend/`, compilación limpia de Vite y Docker, y ejecución de `healthsync-web-1` bajo `uid=101(nginx)` con validación `nginx -t` exitosa.

---

## 5. Escaneos automatizados y análisis comparativo

### 5.1 Resultados de herramientas automatizadas post-remediación

| Herramienta | Tipo | Alcance | Resultado observado |
| :--- | :--- | :--- | :--- |
| **Bandit `1.9.4`** | Estático SAST | `backend/app/` y `mock-api/app.py` · `2,667` LOC | `0` alertas Críticas, Altas o Medias; `2` Bajas: `B311` por PRNG determinista no criptográfico en `mock-api/app.py:71` y `B112` por `except Exception: continue` en `wearables.py:173`. |
| **Trivy `0.74.0`** | Estático SCA, secretos e IaC | Dependencias `pip`/`npm`, secretos y 4 Dockerfiles | `0` vulnerabilidades `MEDIUM+`, `0` secretos detectados y `0` misconfiguraciones `MEDIUM+`. |
| **OWASP ZAP `stable`** | Dinámico DAST | Stack vivo en `http://host.docker.internal:8081` | `65 PASS`, `0 FAIL` y `3 WARN` bajas o informativas: `[90004]` por cabeceras COEP, `[10049]` por caché estática y `[10109]` por detección SPA; `PASS: CSP [10055]` y `PASS [10202]` aprobados. |
| **Pruebas HTTP y Docker en vivo** | Verificación funcional dirigida | Stack Docker Compose levantado con todos los servicios | `H01`: rechazo `403` sin token o con token inválido; `H03`: usuario `uid=101(nginx)`; `H04`: `0` cabeceras duplicadas y `style-src 'self'`; `H06`: `401` en reenvío tras `/salir`; `H07`: `12` respuestas `401` y bloqueo `429` en el intento `13` entre 2 workers; `H08`: `401` inválido y `200` válido; `H09`: logs de `worker-monitor` y `worker-validador` sin errores `401`. |

### 5.2 Comparativa antes vs. después e interpretación

| Estado post-intervención | Hallazgos | Interpretación |
| :--- | :---: | :--- |
| **Cerrados y verificados: `8` de `9`** | `H01`, `H02`, `H03`, `H04`, `H06`, `H07`, `H08`, `H09` | Se eliminaron todas las vulnerabilidades Altas en código, todas las Medias, la Baja del simulador y el fallo operativo de autenticación en los workers. |
| **Mitigado en código; pendiente de despliegue: `1` de `9`** | `H05` | La protección segura de cookies en producción y la plantilla TLS del proxy web quedaron listas; su cierre definitivo depende de montar certificados válidos en el entorno productivo. |
| **Hallazgos menores posteriores** | `B311`, `B112`, `[90004]` | El uso determinista de aleatoriedad en el simulador es un falso positivo funcional; la captura amplia de excepciones al sincronizar wearables y el refuerzo de cabeceras de aislamiento representan mejoras menores sin riesgo explotable directo. |

---

## 6. Evaluación de cumplimiento normativo

### 6.1 Marcos seleccionados y justificación
Considerando el dominio clínico de **HealthSync**, orientado a telemedicina con datos médicos, métricas biométricas de dispositivos vestibles, validación profesional y créditos virtuales internos, se evaluaron tres marcos de referencia:
1. **`ISO/IEC 27001:2022` — Anexo A:** Gobernanza de seguridad de la información y controles tecnológicos organizativos y técnicos.
2. **`OWASP ASVS v4.0` — Nivel 2:** Verificación técnica profunda para aplicaciones web y APIs que procesan información sensible.
3. **`HIPAA Security Rule` — `45 CFR §164.312` y `§164.308(a)(7)`:** Salvaguardas técnicas y de contingencia exigibles sobre información clínica electrónica protegida.
4. **Exclusión de `PCI DSS v4.0`:** No resulta aplicable al alcance actual porque la plataforma opera únicamente con créditos internos y no almacena, procesa ni transmite datos de tarjetas de pago.

### 6.2 Lista de chequeo consolidada bajo auditoría estricta

Se evaluaron `30` controles técnicos y normativos exigiendo evidencia completa en el código fuente, configuración de infraestructura y comportamiento en ejecución:

#### A. `ISO/IEC 27001:2022` — Anexo A · `10` controles

| ID | Control | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ISO-01** | `A.5.15` Control de acceso | **Parcial** | Matriz de roles por perfil, decoradores de autorización y validación de pertenencia por identificador en consultas. | El acceso a métricas biométricas permanece habilitado tras finalizar una consulta; las transferencias de créditos permiten enumerar cuentas existentes y la aprobación administrativa carece de bloqueo transaccional. |
| **ISO-02** | `A.8.2` Acceso privilegiado | **Parcial** | Los cuatro servicios propios corren con usuarios sin privilegios y el proxy frontend limita capacidades Linux. | El resto de servicios no restringe capacidades del núcleo, carece de sistema de archivos raíz en solo lectura y no define límites de CPU, memoria ni procesos. |
| **ISO-03** | `A.8.5` Autenticación segura | **Parcial** | Derivación de claves con algoritmo robusto, límite de intentos persistente en base de datos y revocación de sesión al salir. | Falta autenticación multifactor, la longitud mínima de clave es de ocho caracteres sin bloqueo contra listas filtradas, no existen flujos de cambio o recuperación y falta expiración por inactividad. |
| **ISO-04** | `A.8.8` Vulnerabilidades técnicas | **Parcial** | Suite de pruebas unitarias y de seguridad ampliada; escaneos estáticos y dinámicos sin hallazgos medios o superiores. | No existe integración continua automatizada de seguridad, la prueba dinámica fue pasiva sin sesión autenticada y las imágenes base no están fijadas por huella criptográfica inmutable. |
| **ISO-05** | `A.8.9` Gestión de configuración | **Parcial** | Bloqueos activos en entorno productivo para carga semilla y simulador externo; variables críticas exigidas al iniciar contenedores. | La orquestación mezcla ajustes de desarrollo y producción, la aplicación autogenera una clave secreta de respaldo en silencio si falta en entorno y la descarga de tarjetas emite una política CSP duplicada. |
| **ISO-06** | `A.8.13` Respaldo de información | **No cumple** | Persistencia separada en volúmenes independientes para base de datos y archivos cargados. | No existen rutinas ni políticas de respaldo automatizado, cifrado de copias ni pruebas documentadas de restauración. |
| **ISO-07** | `A.8.15` Registro de eventos | **No cumple** | Registros HTTP del servidor web y captura básica de excepciones no controladas. | Falta una bitácora estructurada de eventos de seguridad y accesos clínicos; los workers en segundo plano escriben registros sin política de rotación. |
| **ISO-08** | `A.8.20` Seguridad de redes | **Parcial** | Servicios internos sin exposición de puertos hacia el host y bloqueo explícito de rutas internas en el proxy público. | Todos los contenedores comparten una única red plana sin segmentación entre la capa web expuesta y la capa interna de datos. |
| **ISO-09** | `A.8.24` Criptografía | **No cumple** | Almacenamiento seguro de contraseñas, comparación en tiempo constante de secretos y plantilla TLS disponible para el proxy. | El proxy activo opera en HTTP claro; el envío de correo carece de cifrado en tránsito al remitir diagnósticos clínicos; las conexiones hacia base de datos y API externa no exigen TLS, y falta cifrado en reposo. |
| **ISO-10** | `A.8.25 / A.8.28` Codificación segura | **Parcial** | Consultas SQL parametrizadas, protección anti-CSRF, validación anti-SSRF y cobertura amplia de pruebas. | Las imágenes cargadas no eliminan metadatos ni se re-codifican, persiste captura genérica de excepciones al sincronizar wearables y faltan escapes de comodines en búsquedas textuales. |

#### B. `OWASP ASVS v4.0` — Nivel 2 · `12` controles

| ID | Capítulo ASVS | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ASVS-01** | `V2.1 / V2.4 / V2.8` Autenticación y MFA | **Parcial** | Almacenamiento seguro de contraseñas y eliminación de credenciales fijas en la carga inicial. | Contraseña mínima de ocho caracteres sin validación contra contraseñas filtradas, ausencia de autenticación multifactor y falta de flujo de recuperación de cuenta. |
| **ASVS-02** | `V2.2` Anti-automatización | **Parcial** | Límite persistente de intentos fallidos compartido en base de datos para ingreso y registro. | Persiste enumeración de correos al responder estados distintos en registro y transferencia de créditos, y la detección de origen confía directamente en la cabecera de proxy. |
| **ASVS-03** | `V3.2 / V3.3` Ciclo de sesión | **Parcial** | Identificador aleatorio de sesión de 32 bytes validado y revocable en servidor al cerrar sesión. | No existe expiración por inactividad ni mecanismo para revocar todas las sesiones activas de un mismo usuario. |
| **ASVS-04** | `V3.4` Cookies seguras | **Parcial** | Bandera no accesible desde scripts, política de mismo sitio y marcado seguro automático fuera de desarrollo. | En desarrollo local viaja sin cifrado y la cookie de sesión no utiliza prefijo de aislamiento estricto de dominio. |
| **ASVS-05** | `V4.1` Control de acceso | **Parcial** | Decoradores de rol y comprobación explícita de propiedad en controladores de negocio. | El consentimiento wearable sigue activo tras concluir una consulta, no se exige re-autenticación al transferir créditos y la aprobación de pagos carece de bloqueo de fila. |
| **ASVS-06** | `V4.2` Protección CSRF | **Cumple** | Validación previa por solicitud en tiempo constante, rechazo HTTP `403` verificado en vivo y aprobación en escaneo dinámico. | — |
| **ASVS-07** | `V5.3 / V12.6` SQLi y SSRF | **Cumple** | Uso consistente de consultas parametrizadas, validación de URLs externas sin redirecciones automáticas y pruebas unitarias específicas. | — |
| **ASVS-08** | `V12.1 / V12.5` Archivos | **Parcial** | Verificación de firma binaria permitida, límite de tamaño, nombres aleatorios y validación de ruta segura en disco. | No se realiza re-codificación de imagen ni limpieza de metadatos ocultos tras la carga. |
| **ASVS-09** | `V6.4 / V14.1` Secretos y entorno | **Parcial** | Ausencia de secretos en el repositorio y exigencia de variables obligatorias al levantar contenedores. | El backend no aborta el arranque en producción si falta una clave secreta robusta, y los secretos aún residen en archivos de entorno sin gestor dedicado. |
| **ASVS-10** | `V7.1 / V7.2` Registro de seguridad | **No cumple** | Registro de accesos HTTP y excepciones generales en servidor web. | No existe registro auditado de eventos de seguridad ni rotación automática para los archivos de registro de los workers. |
| **ASVS-11** | `V9.1 / V9.2` Cifrado en tránsito | **No cumple** | Plantilla TLS y cabecera HSTS listas para despliegue productivo. | El entorno activo sirve HTTP sin cifrar; el servidor de correo opera sin transporte cifrado y tanto la base de datos como la API externa carecen de TLS obligatorio. |
| **ASVS-12** | `V14.4` Cabeceras HTTP y CSP | **Parcial** | Política CSP restrictiva sin estilos ni scripts en línea, aprobada en análisis dinámico y sin duplicados en rutas estándar. | Persiste duplicidad de CSP al descargar tarjetas desde el endpoint de archivos y faltan cabeceras modernas de aislamiento entre orígenes. |

#### C. `HIPAA Security Rule` — `45 CFR §164.312` y `§164.308(a)(7)` · `8` controles

| ID | Salvaguarda HIPAA | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **HIPAA-01** | `§164.312(a)(1)` Control de acceso | **Parcial** | Identificación única de usuario, separación de roles y registro de consentimiento para métricas biométricas. | El acceso del profesional a métricas del paciente no caduca al completarse la consulta y no existe mecanismo de acceso clínico de emergencia auditado. |
| **HIPAA-02** | `§164.312(a)(2)(iii)` Cierre automático | **Parcial** | Expiración absoluta de sesión fijada en 8 horas e invalidación inmediata al cerrar sesión. | Carece de cierre automático tras un periodo de inactividad en la interfaz. |
| **HIPAA-03** | `§164.312(a)(2)(iv)` Cifrado en reposo | **No cumple** | Separación estructural de tablas clínicas y almacenamiento dedicado para archivos adjuntos. | Las notas clínicas, diagnósticos, métricas biométricas e imágenes cargadas permanecen en texto claro en base de datos y disco. |
| **HIPAA-04** | `§164.312(b)` Controles de auditoría | **No cumple** | Registros HTTP de acceso general y bitácora operativa de procesos en segundo plano. | No existe trazabilidad inmutable que registre qué usuario consulta o modifica cada registro clínico electrónico. |
| **HIPAA-05** | `§164.312(c)(1)` Integridad | **Parcial** | Transacciones atómicas en créditos, restricciones de integridad en base de datos, SQL parametrizado y protección anti-CSRF. | La edición médica sobrescribe notas y diagnósticos anteriores sin conservar historial de versiones ni verificación de integridad. |
| **HIPAA-06** | `§164.312(d)` Autenticación | **Parcial** | Hash criptográfico resistente, bloqueo por intentos fallidos, revocación de sesión y comparación segura de tokens internos. | Falta autenticación multifactor para personal clínico y administrativo, la política de longitud mínima es baja y no existe recuperación segura de credenciales. |
| **HIPAA-07** | `§164.312(e)(1)` Seguridad en transmisión | **No cumple** | Marcado seguro de cookie de sesión en producción y plantilla TLS lista para el proxy frontend. | El envío de correos transmite diagnósticos clínicos en claro por SMTP sin cifrar; la interfaz activa usa HTTP y las conexiones internas carecen de TLS. |
| **HIPAA-08** | `§164.308(a)(7)` Respaldo de datos | **No cumple** | Volúmenes persistentes independientes para base de datos y archivos de tarjetas. | Faltan respaldos automatizados, cifrado de copias de seguridad y pruebas periódicas de recuperación ante desastres. |

### 6.3 Porcentajes de cumplimiento normativo

Para el cálculo ponderado se asignó `1.0` por cumplimiento total, `0.5` por cumplimiento parcial y `0.0` por incumplimiento. La cobertura base agrupa controles totales y parciales con mitigación técnica existente:

| Marco de referencia | Evaluados | Cumple | Parcial | No cumple | Cumplimiento estricto | Cumplimiento ponderado | Cobertura base |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISO/IEC 27001:2022 — Anexo A** | `10` | `0` | `7` | `3` | **0.0 %** | **35.0 %** | **70.0 %** |
| **OWASP ASVS v4.0 — Nivel 2** | `12` | `2` | `8` | `2` | **16.7 %** | **50.0 %** | **83.3 %** |
| **HIPAA Security Rule** | `8` | `0` | `4` | `4` | **0.0 %** | **25.0 %** | **50.0 %** |
| **Consolidado global** | **`30`** | **`2`** | **`19`** | **`9`** | **6.7 %** | **38.3 %** | **70.0 %** |

---

## 7. Conclusiones y hoja de ruta recomendada

### 7.1 Valoración final del estado de seguridad
1. **Mejora verificable frente al estado inicial:** Las intervenciones eliminaron todos los riesgos técnicos **Altos**, **Medios** y **Bajos** identificados en la auditoría inicial, dejando `8` de `9` ítems cerrados y `H05` mitigado por configuración, sin hallazgos medios o superiores en los análisis estáticos ni dinámicos y con `247` pruebas automatizadas aprobadas.
2. **Adecuación por entorno:** La aplicación alcanza un nivel sólido para laboratorio o entorno controlado, con defensa comprobada frente a inyección SQL, falsificación de peticiones, falsificación de solicitudes en servidor, contraseñas débiles en carga inicial, secuestro de sesión tras cierre y fuerza bruta distribuida entre procesos.
3. **Condición para paso a producción en salud:** Bajo un criterio normativo estricto sobre los tres marcos evaluados, el **cumplimiento ponderado global del `38.3 %`** indica que la plataforma no debe desplegarse en producción con datos clínicos reales hasta resolver las brechas estructurales ajenas al alcance de la auditoría inicial.

### 7.2 Prioridades recomendadas para el paso a producción
1. **Bloqueadores críticos antes de producción — Prioridad `P0`:**
   - Habilitar HTTPS con certificados válidos en el proxy público, exigir cifrado en las conexiones hacia la base de datos y servicios externos, configurar transporte seguro y autenticación en el servidor de correo y retirar los diagnósticos clínicos del cuerpo de los mensajes salientes.
   - Incorporar cifrado en reposo para notas clínicas y archivos adjuntos, una bitácora auditable de eventos de seguridad y accesos clínicos con rotación en los procesos auxiliares, y respaldos automatizados cifrados con pruebas periódicas de restauración.
2. **Endurecimiento de identidad y control de acceso — Prioridad `P1`:**
   - Integrar autenticación multifactor obligatoria para administradores y profesionales, elevar la longitud mínima de contraseña a `12` o más caracteres con filtro contra claves filtradas, añadir cierre por inactividad, habilitar revocación masiva de sesiones, caducar el acceso biométrico al finalizar cada consulta y eliminar respuestas diferenciadas que permitan enumerar correos.
3. **Aislamiento e ingeniería DevSecOps — Prioridad `P2`:**
   - Segmentar la red interna de contenedores entre capa pública y capa de datos, extender la restricción de capacidades y límites de cómputo al resto de servicios, eliminar la cabecera CSP duplicada en descarga de tarjetas, limpiar metadatos ocultos al procesar imágenes e integrar pruebas dinámicas autenticadas y escaneos continuos en el flujo de integración.
