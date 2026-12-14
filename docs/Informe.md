# Informe Final de Remediación de Seguridad y Cumplimiento Normativo — HealthSync

**Fecha:** 14 de diciembre de 2026  
**Rama de trabajo:** `jorge/remediaciones` · base `e6eed20` · commits de remediación `d94cd10`, `1d5f15f`, `414571c`, `2a3a76c`  
**Documentos fuente:** [roadmap.md](./roadmap.md) · [workspace.md](./workspace.md)

---

## 1. Resumen ejecutivo

Este informe consolida las actividades de verificación contra el código fuente, planificación, remediación técnica, re-escaneo automatizado y evaluación del cumplimiento normativo ejecutadas sobre la plataforma de salud digital **HealthSync** a partir de los 9 hallazgos y observaciones reportados en la auditoría inicial, identificados de `H01` a `H09`.

### Resultados principales
- **Remediación de hallazgos de auditoría:** Se cerraron los `9` ítems de la auditoría inicial tanto en el código como con la aplicación desplegada, quedando únicamente la provisión de certificados firmados por una autoridad certificadora en el entorno productivo final:
  - Se corrigieron y verificaron con los servicios desplegados los hallazgos **Altos** `H02`, sobre las credenciales predeterminadas, `H05`, mediante terminación TLS 1.3 activa en el proxy web con redirección HTTP `301`, cabecera HSTS y cookie de sesión segura, y `H06`, relativo a la revocación de la sesión en el servidor; los hallazgos **Medios** `H03`, `H04` y `H07`, correspondientes a la ejecución sin privilegios en Nginx, el endurecimiento de la política CSP sin cabeceras duplicadas y el límite de intentos persistente entre procesos; el hallazgo **Bajo** `H08`, mediante la validación en tiempo constante del simulador externo; y la incidencia operativa `H09`, que impedía la autenticación de los workers C++.
  - Se comprobó dinámicamente `H01` y se confirmó que la protección anti-CSRF rechaza las solicitudes mutantes inválidas con el código HTTP `403`, por lo que se descartó como brecha activa.
  - En relación con `H05`, el despliegue local ya opera íntegramente sobre HTTPS con un certificado autofirmado temporal, mientras que en producción el contenedor del proxy bloquea el arranque si no se montan certificados válidos emitidos por una autoridad certificadora.
- **Verificación mediante escaneos automatizados y pruebas:** Todos los análisis posteriores a los cambios concluyeron sin fallos críticos, altos ni medios:
  - El análisis estático SAST ejecutado con **Bandit 1.9.4** reportó `0` hallazgos críticos, altos o medios, y únicamente `2` observaciones bajas sin impacto explotable.
  - La revisión de dependencias, secretos y contenedores con **Trivy 0.74.0** arrojó `0` vulnerabilidades medias o superiores en paquetes, `0` secretos expuestos y `0` errores de configuración relevantes en los cuatro contenedores.
  - El análisis dinámico DAST con **OWASP ZAP stable** se ejecutó en dos modalidades: una pasada pasiva base con `65` comprobaciones aprobadas, `0` fallos y `3` advertencias menores, y un escaneo activo autenticado sobre HTTPS para los roles `paciente` y `admin` con `1,426` peticiones procesadas, `0` errores `5xx` y `0` alertas altas, medias o bajas.
  - La suite de pruebas automatizadas con **pytest** alcanzó `247` pruebas aprobadas, integradas por `230` pruebas base y `17` pruebas nuevas específicas de la remediación.
- **Evaluación estricta de cumplimiento normativo:** Se auditaron `30` controles distribuidos en **ISO/IEC 27001:2022**, **OWASP ASVS v4.0 Nivel 2** e **HIPAA Security Rule**, y se descartó **PCI DSS v4.0** porque el sistema no procesa tarjetas de pago. El resultado arrojó un **cumplimiento ponderado global del `38.3 %`**, con `6.7 %` de cumplimiento estricto y `70.0 %` de cobertura técnica base. Aunque se cerraron los hallazgos puntuales de la auditoría inicial, la aplicación sigue sin ser apta para producción con datos clínicos reales debido a brechas estructurales pendientes, tales como el cifrado en tránsito para el correo y la base de datos, el cifrado en reposo, una bitácora de auditoría clínica, los respaldos automatizados, la autenticación multifactor y la segmentación de red entre contenedores.

---

## 2. Alcance, verificación inicial y priorización de hallazgos

### 2.1 Resumen de vulnerabilidades reportadas en la auditoría inicial

La auditoría de seguridad inicial reportó nueve hallazgos y observaciones técnicas, consolidados en la siguiente tabla como contexto previo a su verificación contra el código fuente:

| ID | Hallazgo reportado | Clasificación | Severidad inicial | Estado inicial | Síntesis del hallazgo |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **H01** | Protección CSRF personalizada y alerta `S4502` | `A01:2021 · CWE-352` | Media potencial | Potencial en código | Alerta estática sobre presunta ausencia de defensa CSRF, aunque existe validación en código y requiere prueba dinámica. |
| **H02** | Credencial inicial predeterminada | `A07:2021 · CWE-798` | Alta | Confirmado en código | Contraseña fija de respaldo en la carga inicial que permitiría acceso directo como administrador o usuario si no se sobrescribe. |
| **H03** | Contenedor Nginx sin usuario no privilegiado | `A05:2021 · CWE-250` | Media | Confirmado en configuración | La imagen del proxy web omite un usuario sin privilegios y ejecuta el servicio con permisos administrativos dentro del contenedor. |
| **H04** | Política CSP permisiva y cabeceras duplicadas | `A05:2021 · CWE-693` | Media | Confirmado en código, ZAP y Burp | La política CSP autoriza estilos en línea inseguros, existen cabeceras de seguridad repetidas entre proxy y backend, y se expone el servidor Nginx. |
| **H05** | Transporte HTTP sin cifrar y cookie sin `Secure` | `A02:2021 · CWE-319, CWE-614` | Alta condicional | Observado dinámicamente | El entorno atiende sobre HTTP sin cifrar y emite la cookie de sesión sin el atributo `Secure`, exponiendo credenciales en red. |
| **H06** | Ausencia de revocación de sesión en el servidor | `A07:2021 · CWE-613` | Alta potencial | Potencial en código | El cierre de sesión limpia la cookie en el navegador sin invalidar el identificador en el servidor antes de su expiración. |
| **H07** | Límite de intentos en memoria por proceso | `A07:2021 · CWE-307` | Media | Confirmado por diseño | Los contadores de intentos fallidos se almacenan en la memoria local de cada proceso, multiplicando intentos entre workers y perdiéndose al reiniciar. |
| **H08** | Validación débil de token en el simulador externo | `A07:2021 · CWE-287` | Baja | Confirmado en código interno | El servicio interno simulador acepta cualquier token `Bearer` no vacío sin compararlo contra un secreto real configurado. |
| **H09** | Workers internos con rechazos HTTP `401` | Incidencia operativa · sin CWE | Informativa | Observado en registros | Los contenedores auxiliares registran fallos `401` continuos frente al backend, deteniendo alertas clínicas y validaciones automáticas. |

### 2.2 Verificación técnica previa contra el código fuente

Al contrastar los nueve hallazgos de la auditoría inicial contra el código fuente base `e6eed20`, se confirmaron los ítems reportados y se documentaron precisiones y hallazgos adicionales:

1. **Credenciales adicionales en `H02`:** Además de la contraseña fija de respaldo en la variable `SEED_PASSWORD` en la línea `180` del archivo `backend/app/seed.py`, se detectaron una segunda contraseña fija en la variable `ADMIN_PASSWORD` en la línea `195` del mismo archivo y un valor predeterminado para la variable `MYSQL_PASSWORD` en las líneas `10`, `47` y `66` del archivo `docker-compose.yml`.
2. **Aclaraciones sobre `H04`:** La línea `4` del archivo `frontend/nginx.conf` ya incluía la directiva `server_tokens off;` y no exponía la versión de Nginx; sin embargo, las líneas `40-42` del archivo `backend/app/__init__.py` y Nginx duplicaban cabeceras en la ruta `/api/*`, mientras que las vistas Vue contenían `7` atributos `style="..."` que impedían retirar la directiva `'unsafe-inline'`.
3. **Corrección de rutas del informe de auditoría:** El cierre de sesión de `H06` se encuentra en las líneas `201-204` del archivo `backend/app/controllers/auth.py` y no en `routes/auth.py`; la definición Compose de `H08` se ubica en el archivo `docker-compose.yml` y no en `dockercompose.yml`; y el nombre exacto de la cabecera en `H04` es `X-Frame-Options`.
4. **Cobertura de `H01` y causa de `H09`:** Se comprobó que el decorador `@app.before_request proteger_csrf` en las líneas `34-36` de `backend/app/__init__.py` y las líneas `47-60` de `backend/app/services/seguridad.py` protege todas las rutas mutantes autenticadas. Asimismo, se determinó que `H09` se debía al rechazo HTTP `401` devuelto en las líneas `19-24` del controlador `backend/app/controllers/internas.py` cuando la variable `WORKER_TOKEN` faltaba en los servicios `worker-validador` y `worker-monitor` por la ausencia de la directiva `env_file: .env` en `docker-compose.yml`.

### 2.3 Evaluación CVSS v3.1 y orden de atención

Para establecer el orden de atención se aplicó el estándar **CVSS v3.1 de FIRST**, cruzado con el impacto de negocio sobre los datos clínicos, los roles administrativos y los saldos de créditos:

| Orden | ID | Hallazgo u observación | Vector CVSS v3.1 Base | Score | Severidad | Impacto en negocio y prioridad |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- |
| **1** | **H02** | Credenciales iniciales predeterminadas | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` · `9.1` si `AC:L` | **7.4** | **Alta** | Un atacante externo podría ingresar como administrador o médico sin fuerza bruta para consultar o alterar diagnósticos, aprobar pagos falsos y desviar créditos internos, provocando fraude financiero, pérdida de confianza y responsabilidad legal por filtración clínica; prioridad P1 en la Etapa 1. |
| **2** | **H05** | Transporte HTTP sin cifrar y cookie de sesión sin atributo seguro | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Cualquier tercero en redes compartidas o públicas podría interceptar contraseñas, sesiones y datos médicos en tránsito, facilitando la suplantación de usuarios, la exposición de historiales clínicos y el incumplimiento directo de normas de privacidad sanitaria; prioridad P1 antes de pasar a producción en la Etapa 1. |
| **3** | **H06** | Ausencia de revocación de la sesión en el servidor | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Si un paciente o médico cierra su sesión en un equipo compartido y la cookie es recuperada, un tercero conservaría acceso hasta por 8 horas para leer información médica o transferir créditos sin permiso, lo que deja sin efecto real el cierre de sesión ante incidentes; prioridad P1 en la Etapa 1. |
| **4** | **H09** | Workers internos con rechazos HTTP `401` recurrentes | No aplica · incidencia operativa | **0.0** | **Informativa** | Aunque no permite una intrusión externa, deja inoperativos los procesos automáticos de validación profesional y monitoreo biométrico, impidiendo emitir alertas clínicas a tiempo y degradando la continuidad operativa del servicio; prioridad P1 diagnóstica en la Etapa 1. |
| **5** | **H01** | Protección CSRF personalizada | `AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:H/A:N` · hipotético | **5.3** | **Media** | De fallar el control, un sitio malicioso podría inducir a usuarios autenticados a transferir créditos o alterar consultas sin su consentimiento, generando fraude y modificaciones clínicas no autorizadas; dado que la defensa existe en el código, se priorizó verificarla de inmediato en la Etapa 1. |
| **6** | **H07** | Límite de intentos en memoria por proceso | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N` | **5.9** | **Media** | Al dividirse entre procesos paralelos y reiniciarse en cada caída, facilita ataques automatizados de contraseñas sobre cuentas de pacientes y médicos, elevando el riesgo de secuestro de cuentas, acceso indebido a expedientes y uso fraudulento de saldos; prioridad P2 en la Etapa 2. |
| **7** | **H03** | Contenedor del proxy web con usuario privilegiado | `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` | **4.8** | **Media** | Ante una vulnerabilidad en el servidor web expuesto al público, el atacante heredaría permisos elevados dentro del contenedor para alterar la interfaz presentada a los pacientes, interceptar tráfico de entrada o preparar saltos hacia servicios internos; prioridad P2 en la Etapa 2. |
| **8** | **H04** | Política CSP permisiva con estilos en línea y cabeceras duplicadas | `AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.2** | **Media** | Reduce las barreras del navegador frente a la manipulación visual de páginas del portal clínico, lo que podría engañar a los usuarios mediante interfaces alteradas o reflejar configuraciones inconsistentes ante auditorías externas; prioridad P2 en la Etapa 2. |
| **9** | **H08** | Validación débil del token en el simulador externo | `AV:A/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N` | **3.1** | **Baja** | Su daño directo al negocio es reducido porque el servicio está aislado en la red interna y solo utiliza datos sintéticos de prueba; sin embargo, si quedara expuesto por error en producción o tras una intrusión interna, permitiría simular sincronizaciones falsas y distorsionar métricas operativas; prioridad P3 en la Etapa 3. |

---

## 3. Plan de remediación ejecutado

Con base en la severidad CVSS v3.1 y el impacto de negocio evaluado, el plan se dividió en tres etapas secuenciales con responsables por rol técnico, fechas estimadas entre el `2026-12-12` y el `2026-12-14`, y criterios verificables de cierre. La **Etapa 1** priorizó los riesgos **Altos** sobre el acceso clínico, el fraude financiero y la privacidad en tránsito, junto con la incidencia operativa que detenía las alertas médicas y la comprobación rápida de un probable falso positivo; la **Etapa 2** abordó las brechas **Medias** de protección de cuentas, privilegios del proxy público y endurecimiento en navegador; y la **Etapa 3** cerró el riesgo **Bajo** en el simulador de pruebas:

| Etapa | ID | Acciones correctivas planificadas | Prioridad | Responsable | Fecha estimada | Justificación de riesgo y criterio de cierre |
| :---: | :---: | :--- | :---: | :--- | :---: | :--- |
| **Etapa 1** | **H09** | Sincronizar la carga de variables de entorno en la orquestación y exigir un token interno no vacío entre el backend y los workers de validación y monitoreo. | `P1 diagnóstico` | DevOps y Backend | `2026-12-12` | Aunque no implica una intrusión externa, su prioridad es inmediata porque deja inoperativos el monitoreo biométrico y la validación profesional automática que sustentan las alertas clínicas oportunas. Cierre: el arranque de los servicios exige el token interno obligatorio, desaparecen los rechazos HTTP `401` en ambos workers y se registran ciclos continuos con respuesta HTTP `200` procesando alertas clínicas y validaciones. |
| **Etapa 1** | **H01** | Ejecutar pruebas funcionales dinámicas sobre las rutas que modifican saldos o consultas con token ausente, inválido y válido para confirmar o descartar un falso positivo. | `P1 verificar` | Seguridad, QA y Backend | `2026-12-12` | Permite descartar de forma temprana un riesgo potencial de transferencias de créditos o cambios clínicos no consentidos sin invertir esfuerzo en reescribir una defensa ya existente. Cierre: se comprueba el rechazo HTTP `403` ante solicitudes mutantes sin token o con token inválido, la ejecución normal con un token válido y la aprobación del control anti-CSRF en el análisis dinámico. |
| **Etapa 1** | **H02** | Eliminar las contraseñas predeterminadas en la carga inicial de usuarios y en la orquestación de la base de datos; exigir secretos externos obligatorios y bloquear la carga inicial automática en producción. | `P1` | Backend y DevOps | `2026-12-13` | Responde al riesgo Alto de acceso directo como administrador o profesional sin fuerza bruta, que expondría historiales médicos, aprobaciones de pago y saldos a fraude inmediato. Cierre: se confirma que la carga inicial de usuarios y la orquestación de base de datos fallan de forma controlada si falta el secreto obligatorio, se bloquea el poblado automático en producción y el escaneo de secretos resulta limpio. |
| **Etapa 1** | **H05** | Activar el atributo seguro de la cookie de sesión por defecto fuera de desarrollo, emitir la cabecera HSTS únicamente bajo HTTPS y preparar la plantilla TLS del proxy web. | `P1 producción` | DevOps y Backend | `2026-12-13` | Atiende el riesgo Alto de interceptación de credenciales, sesiones e información clínica en redes compartidas, requisito indispensable antes de operar en producción bajo normativas sanitarias. Cierre: la cookie incluye el atributo seguro por defecto en producción, la cabecera HSTS se emite solo bajo HTTPS, la plantilla TLS supera la validación sintáctica y queda documentada la instalación pendiente de certificados válidos para su despliegue final. |
| **Etapa 1** | **H06** | Incorporar un identificador único por sesión en el servidor, validarlo en cada petición autenticada e invalidarlo en la base de datos al cerrar la sesión. | `P1` | Backend, Seguridad y QA | `2026-12-13` | Mitiga el riesgo Alto de reutilización de sesiones recuperadas en equipos compartidos tras cerrar la cuenta, evitando consultas clínicas o transferencias de créditos no autorizadas durante horas. Cierre: la sesión exige un identificador válido en el servidor durante la navegación normal, rechaza identificadores ausentes o alterados y responde HTTP `401` al intentar reutilizar cualquier cookie después de cerrar la sesión. |
| **Etapa 2** | **H07** | Migrar los contadores de intentos fallidos desde la memoria local hacia un almacén compartido en la base de datos y añadir un umbral global por dirección IP. | `P2` | Backend | `2026-12-13` | Corrige la vulnerabilidad Media que permite multiplicar intentos entre procesos paralelos o tras reinicios, reduciendo el riesgo de robo de cuentas de pacientes y médicos mediante ataques automatizados. Cierre: los contadores de intentos persisten en la base de datos tras reinicios, y tanto el límite por cuenta como el umbral global por dirección IP aplican un bloqueo HTTP `429` consistente al repartir peticiones entre varios workers. |
| **Etapa 2** | **H03** | Reconfigurar el contenedor del proxy web para ejecutarse con un usuario sin privilegios, usar un puerto no privilegiado y operar con capacidades Linux mínimas. | `P2` | DevOps | `2026-12-14` | Reduce el impacto del riesgo Medio sobre la capa web expuesta al público, impidiendo que un eventual compromiso del proxy otorgue permisos elevados para alterar la interfaz o explorar la red interna. Cierre: el contenedor web se ejecuta con usuario sin privilegios, capacidades Linux mínimas y puerto no privilegiado, superando la validación de configuración del proxy y atendiendo normalmente la interfaz y la API. |
| **Etapa 2** | **H04** | Trasladar los estilos en línea de la interfaz hacia hojas externas, retirar la autorización de estilos en línea en la política CSP y centralizar las cabeceras de seguridad en el proxy. | `P2` | Frontend, DevOps y Backend | `2026-12-14` | Refuerza la defensa en profundidad frente al riesgo Medio de manipulación visual en el navegador que podría engañar a los usuarios y elimina inconsistencias ante auditorías. Cierre: se eliminan todos los estilos en línea en la interfaz compilada sin afectar su presentación, la política CSP restrictiva aprueba el análisis dinámico y las respuestas principales emiten una sola instancia de cada cabecera de seguridad. |
| **Etapa 3** | **H08** | Validar en tiempo constante el secreto real configurado en el entorno dentro del simulador externo y bloquear su ejecución en producción. | `P3` | Backend y DevOps | `2026-12-14` | Ocupa la última etapa por su severidad Baja y su impacto reducido al manejar solo datos sintéticos en la red interna, aunque evita simulaciones falsas si quedara activo fuera de pruebas. Cierre: el simulador rechaza con HTTP `401` cualquier token distinto al secreto real en tiempo constante, responde HTTP `200` únicamente con la clave configurada y bloquea tanto el arranque como las peticiones con HTTP `403` en producción. |

---

## 4. Modificaciones realizadas y evidencias verificables

Las correcciones se implementaron mediante cuatro commits atómicos verificables en el historial Git del rango `e6eed20..2a3a76c`:

### 4.1 Detalle de commits y cambios por archivo

#### Commit `d94cd10` — Backend, base de datos y pruebas
- **Hallazgos atendidos:** `H01`, `H02`, `H05`, `H06`, `H07`
- **Archivos modificados o creados:** `database/init/02-healthsync.sql`, `backend/app/seed.py`, `backend/app/config.py`, `backend/app/__init__.py`, `backend/app/services/seguridad.py`, `backend/app/controllers/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_remediaciones.py`
- **Cambios implementados, motivo y propósito:**
  - Se crearon las tablas `sesiones_revocadas` y `rate_limit_intentos` en MySQL para persistir el estado de revocación y los bloqueos ante reinicios, compartiéndolos entre todos los procesos del servidor.
  - Se eliminaron las contraseñas de respaldo en el archivo `seed.py` mediante la función `_obtener_secreto_obligatorio` y se bloqueó la carga automática cuando la variable `APP_ENV=production` está activa sin `ALLOW_SEED=true`, debido a que los valores fijos en el código permitían un acceso predecible y podrían ejecutarse por descuido en producción.
  - Se activó por defecto el método `_session_cookie_secure()` fuera de desarrollo y se condicionó la cabecera `Strict-Transport-Security` al tráfico HTTPS, con el fin de proteger la cookie en producción sin romper las pruebas locales en HTTP ni forzar HSTS donde aún no hay TLS.
  - Se implementó la emisión obligatoria del identificador `sid` en la ruta `/ingresar`, su validación en cada petición y su revocación en la ruta `/salir`, ya que antes los tokens seguían siendo válidos hasta por 8 horas tras cerrar sesión; esto garantiza la invalidación inmediata en el servidor.
  - Se incorporó el método `_verificar_rate_limit_db()` con el parámetro `autocommit=True` y un límite global por dirección IP bajo la clave `login-ip:{ip}` de `30` intentos cada `300 s`; el parámetro asegura que los fallos queden grabados aunque la petición se aborte, evitando la evasión entre workers y frenando ataques distribuidos contra múltiples cuentas.
  - Se añadieron `17` pruebas en el archivo `backend/tests/test_remediaciones.py` para dejar cubiertas todas estas defensas en regresión automática.

#### Commit `1d5f15f` — Frontend y proxy Nginx
- **Hallazgos atendidos:** `H03`, `H04`, `H05`
- **Archivos modificados o creados:** `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/nginx.tls.conf`, `frontend/src/styles.css`, `frontend/src/main.js`, `frontend/src/views/AdminView.vue`, `frontend/src/views/ConsultasView.vue`, `frontend/src/views/PanelView.vue`, `frontend/src/views/WearablesView.vue`
- **Cambios implementados, motivo y propósito:**
  - Se configuró el servidor Nginx con la instrucción `USER nginx` usando el usuario `uid=101`, el archivo `pid /tmp/nginx.pid` y el puerto `8080`, porque los puertos menores a `1024` y la ruta estándar del proceso exigen permisos de administrador; así el proxy público opera sin privilegios elevados.
  - Se extrajeron los `7` atributos `style="..."` de las vistas Vue a clases dedicadas en la hoja `frontend/src/styles.css`, debido a que la presencia de estilos en línea impedía retirar `'unsafe-inline'` de la política CSP sin afectar la presentación.
  - Se retiró la directiva `'unsafe-inline'` de la regla `style-src` para bloquear la inyección de estilos en el navegador, y se aplicó la instrucción `proxy_hide_header` en la ruta `/api/` sobre las cabeceras `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy` con el objetivo de centralizarlas en Nginx y evitar que Flask y el proxy emitan respuestas duplicadas.
  - Se creó la plantilla `frontend/nginx.tls.conf` con TLS 1.2 y 1.3, redirección HTTP `301` hacia HTTPS y la cabecera HSTS, para dejar listo el cifrado en tránsito de cara a producción sin depender de certificados válidos en desarrollo local.

#### Commit `414571c` — Simulador externo e infraestructura
- **Hallazgos atendidos:** `H02`, `H03`, `H08`, `H09`
- **Archivos modificados o creados:** `mock-api/app.py`, `docker-compose.yml`, `.env.example`
- **Cambios implementados, motivo y propósito:**
  - Se incorporó la comparación en tiempo constante mediante la función `hmac.compare_digest` contra la variable `EXTERNAL_API_KEY` y se añadió el bloqueo con código `403` o la excepción `RuntimeError` bajo `APP_ENV=production` en el archivo `mock-api/app.py`, ya que antes se aceptaba cualquier token no vacío; esto evita ataques de temporización sobre la clave y previene activar datos sintéticos por error en producción.
  - Se declararon las directivas `env_file: .env` y `${WORKER_TOKEN:?...}` en los servicios `worker-validador` y `worker-monitor`, porque ambos contenedores en C++ arrancaban sin leer las variables de entorno y enviaban un token vacío causante de los errores `401`; exigir la variable detiene despliegues mal configurados antes de dejar inoperativos los procesos.
  - Se eliminaron las contraseñas predeterminadas en los archivos `docker-compose.yml` y `.env.example` para forzar la definición de credenciales propias en cada entorno y evitar valores predecibles en las plantillas.
  - Se aplicó la restricción `cap_drop: [ALL]` y se actualizó el mapeo hacia el puerto `8080` en el servicio `web` para retirar capacidades innecesarias del núcleo Linux en el contenedor público y conectarlo al puerto no privilegiado de Nginx.

#### Commit `2a3a76c` — Terminación TLS activa en el proxy y el despliegue
- **Hallazgo atendido:** `H05`
- **Archivos modificados o creados:** `frontend/entrypoint.sh`, `frontend/Dockerfile`, `docker-compose.yml`, `.env.example`
- **Cambios implementados, motivo y propósito:**
  - Se activó la configuración `frontend/nginx.tls.conf` por defecto en el contenedor `web`, exponiendo el puerto `8080` únicamente para la redirección HTTP `301` hacia HTTPS y el puerto `8443` para tráfico TLS 1.2 y 1.3.
  - Se creó el script `frontend/entrypoint.sh` ejecutado bajo el usuario `nginx`, que genera un certificado autofirmado temporal en entornos no productivos cuando no existen certificados montados, pero aborta el arranque con código de error `1` cuando `APP_ENV=production` carece de certificados válidos.
  - Se habilitó la variable `SESSION_COOKIE_SECURE=true` y el puerto `WEB_HTTPS_PORT=8443` en `docker-compose.yml` y `.env.example`, junto con el volumen `tls-certs` montado en `/etc/nginx/certs`, para garantizar cookies seguras y transporte cifrado en todo el despliegue.

### 4.2 Evidencia de pruebas automatizadas post-remediación
- **Suite `pytest` completa:** La suite registró el resultado `247 passed` y `0` fallos tras los cambios finales, incluyendo las `17` pruebas dedicadas a verificar los hallazgos `H01`, `H02`, `H05`, `H06`, `H07` y `H08`.
- **Verificación de estáticos, TLS y contenedor frontend:** Se comprobó la ausencia de atributos `style=` o `:style` restantes en el directorio `frontend/`, se ejecutó sin errores la compilación de Vite y Docker, y se verificó que el contenedor `healthsync-web-1` se ejecuta con el usuario `uid=101(nginx)`, supera la validación `nginx -t`, negocia `TLSv1.3` sobre el puerto `8443`, redirige `http://127.0.0.1:8081` con código `301` hacia HTTPS y aborta el arranque en `APP_ENV=production` sin certificados montados.

---

## 5. Escaneos automatizados y análisis comparativo

### 5.1 Resultados de herramientas automatizadas post-remediación

#### 1. Bandit `1.9.4` — Análisis estático SAST
- **Alcance:** Archivos `backend/app/` y `mock-api/app.py`, equivalentes a `2,667` líneas de código Python.
- **Resultado observado:** Se obtuvieron `0` alertas Críticas, Altas o Medias, y `2` observaciones Bajas: la regla `B311` por el uso de un generador pseudoaleatorio determinista no criptográfico en la línea `71` del archivo `mock-api/app.py`, y la regla `B112` por la cláusula `except Exception: continue` en la línea `173` del archivo `backend/app/controllers/wearables.py`.
- **Significado del resultado:** Confirma que el código Python carece de fallos estáticos graves, llamadas inseguras o inyecciones evidentes. La regla `B311` es un falso positivo esperado porque el simulador genera solo datos sintéticos reproducibles de prueba y no secretos; la regla `B112` advierte únicamente que al sincronizar wearables se ignoran errores puntuales sin registrarlos, lo cual requiere mejor bitácora pero no abre una brecha explotable.

#### 2. Trivy `0.74.0` — Análisis de dependencias, secretos y contenedores
- **Alcance:** Dependencias declaradas `pip` y `npm`, búsqueda de secretos en código y definición de los `4` archivos Dockerfile.
- **Resultado observado:** Se detectaron `0` vulnerabilidades con severidad `MEDIUM+`, `0` secretos expuestos y `0` errores de configuración `MEDIUM+`.
- **Significado del resultado:** Demuestra que las dependencias de backend y frontend no arrastran vulnerabilidades públicas conocidas de severidad media o superior, que no permanecen credenciales expuestas en el código ni en plantillas tras corregir `H02` y `H08`, y que los cuatro contenedores cumplen las reglas base contra configuraciones inseguras.

#### 3. OWASP ZAP `stable` — Análisis dinámico pasivo base
- **Alcance:** Aplicación desplegada sobre el proxy web mediante exploración pasiva sin sesión autenticada.
- **Resultado observado:** El escaneo concluyó con `65 PASS`, `0 FAIL` y `3 WARN` bajas o informativas: la alerta `[90004]` por ausencia de cabeceras de aislamiento entre orígenes, la alerta `[10049]` sobre caché en contenido estático y la alerta `[10109]` por detección como SPA; asimismo, se aprobaron las reglas `PASS: CSP [10055]` y `PASS [10202]`.
- **Significado del resultado:** Indica que las respuestas HTTP expuestas superaron todas las comprobaciones pasivas básicas, validando expresamente la política CSP restrictiva y la protección anti-CSRF en ejecución. Las tres advertencias corresponden a mejoras menores o informativas sobre aislamiento de navegador y caché.

#### 4. OWASP ZAP `stable` — Análisis dinámico activo autenticado sobre HTTPS
- **Alcance:** API y portal web sobre `https://host.docker.internal:8443` usando sesiones activas de `paciente` y `admin` con inyección de la cookie `hs_sesion` y la cabecera `X-CSRF-Token`.
- **Resultado observado:** Se importaron `17` rutas OpenAPI, se descubrieron `34` URLs como `paciente` y `33` como `admin`, y se ejecutó el escaneo activo con intensidad `MEDIUM` durante `4 min 05 s` por rol. El servidor procesó `1,426` peticiones, de las cuales `435` devolvieron estado `200`, `364` respondieron `403`, `312` devolvieron `400` y hubo `0` errores `5xx`. El reporte final registró `0` alertas Altas, `0` Medias, `0` Bajas y solo `3` avisos informativos: `[10109]`, `[10015]` y `[10112]`.
- **Significado del resultado:** Confirma mediante sondas activas con sesiones válidas que las rutas autenticadas de consultas, créditos, alertas, wearables, directorio, administración y descarga de tarjetas resistieron pruebas automatizadas de inyección y manipulación sin generar errores internos `5xx` ni vulnerabilidades explotables detectables por ZAP, manteniendo además las respuestas `403` esperadas ante cruces de rol.

#### 5. Pruebas HTTPS y verificación funcional sobre contenedores en ejecución
- **Alcance:** Entorno Docker Compose levantado de extremo a extremo con todos sus servicios activos bajo terminación TLS.
- **Resultados observados por hallazgo:**
  - `H01`: Se confirmó el rechazo HTTP `403` ante solicitudes mutantes sin token o con token inválido.
  - `H03`: Se comprobó la ejecución del contenedor frontend bajo el usuario `uid=101(nginx)`.
  - `H04`: Se verificaron `0` cabeceras de seguridad duplicadas y la aplicación efectiva de la directiva `style-src 'self'`.
  - `H05`: Se verificaron la redirección HTTP `301` hacia `https://127.0.0.1:8443`, la negociación `TLSv1.3`, la cabecera `Strict-Transport-Security`, la cookie `hs_sesion` con `Secure`, `HttpOnly` y `SameSite=Lax`, y el bloqueo de arranque en producción sin certificados.
  - `H06`: Se obtuvo respuesta HTTP `401` al reenviar la cookie después de cerrar sesión en la ruta `/api/auth/salir`.
  - `H07`: Se registraron `12` respuestas `401` seguidas del bloqueo HTTP `429` en el intento `13` repartido entre `2` workers.
  - `H08`: Se recibió rechazo HTTP `401` con un token inválido y respuesta `200` únicamente con la clave configurada.
  - `H09`: Se observaron registros continuos de `worker-monitor` y `worker-validador` sin errores `401`.
- **Significado del resultado:** Comprueba de extremo a extremo que las `9` remediaciones operan coordinadas entre el proxy TLS, el backend, la base de datos y los workers: el tráfico se cifra desde el ingreso con cookies seguras, las sesiones cerradas pierden acceso inmediato, el bloqueo por fuerza bruta se comparte entre procesos, el proxy trabaja sin usuario raíz ni cabeceras duplicadas, el simulador valida la clave real y los procesos internos vuelven a autenticarse sin fallos.

### 5.2 Comparativa antes vs. después e interpretación

| Estado post-intervención | Hallazgos | Interpretación |
| :--- | :---: | :--- |
| **Cerrados y verificados en ejecución: `9` de `9`** | `H01`, `H02`, `H03`, `H04`, `H05`, `H06`, `H07`, `H08`, `H09` | Se cerraron todas las vulnerabilidades Altas, Medias y Bajas y el fallo operativo de los workers. En `H05`, el despliegue activo ya exige HTTPS con `TLSv1.3`, redirección `301`, HSTS y cookie segura, exigiendo únicamente montar certificados firmados por una autoridad certificadora al pasar a producción. |
| **Hallazgos menores posteriores** | `B311`, `B112`, `[90004]`, `[10015]` | El uso determinista de aleatoriedad en el simulador constituye un falso positivo propio de su función de prueba; la captura amplia de excepciones al sincronizar wearables, la revisión de directivas de caché y el refuerzo de cabeceras de aislamiento representan mejoras menores sin riesgo explotable directo. |

---

## 6. Evaluación de cumplimiento normativo

### 6.1 Marcos seleccionados y justificación
Considerando el dominio clínico y técnico de **HealthSync**, orientado a la telemedicina con historiales médicos, métricas biométricas de dispositivos wearables, validación profesional y saldos de créditos virtuales internos, se seleccionaron tres marcos complementarios que cubren gobernanza operativa, seguridad de aplicación y regulación sanitaria, descartando un cuarto por alcance funcional:

1. **`ISO/IEC 27001:2022` — Anexo A:** Se eligió como marco de referencia para los controles organizativos y tecnológicos de plataforma porque **HealthSync** depende de contenedores, comunicaciones entre servicios internos, persistencia en disco y administración de privilegios; sus dominios permiten auditar aspectos externos al código de negocio, como el endurecimiento de configuraciones, la segmentación de red, el cifrado, la bitácora de eventos y los respaldos.
2. **`OWASP ASVS v4.0` — Nivel 2:** Se seleccionó específicamente el Nivel 2 por encima del Nivel 1 básico debido a que la aplicación web y la API procesan datos médicos confidenciales, archivos adjuntos y saldos virtuales susceptibles de fraude; este nivel exige controles profundos de autenticación, manejo de sesión, defensa anti-automatización, autorización y cabeceras HTTP sin requerir los controles de sistemas de infraestructura crítica o defensa propios del Nivel 3.
3. **`HIPAA Security Rule` — `45 CFR §164.312` y `§164.308(a)(7)`:** Se incorporó como estándar sectorial de salud digital porque la plataforma captura, almacena y envía diagnósticos clínicos, notas médicas y lecturas biométricas de pacientes; sus salvaguardas permiten verificar exigencias específicas del ámbito sanitario que no cubren por sí solos los marcos genéricos, como el registro de auditoría sobre historiales clínicos, el cifrado en reposo y transmisión, la integridad de registros y la recuperación ante contingencias.
4. **Exclusión de `PCI DSS v4.0`:** Se dejó fuera del alcance actual porque los créditos del sistema funcionan únicamente como saldos virtuales internos y recargas aprobadas por administración, sin capturar, almacenar, procesar ni transmitir datos de tarjetas bancarias; su evaluación solo sería exigible si en una etapa posterior se integrara una pasarela de pagos con tarjeta.

### 6.2 Lista de chequeo consolidada bajo auditoría estricta

Se evaluaron `30` controles técnicos y normativos exigiendo evidencia completa en el código fuente, la configuración de infraestructura y el comportamiento en ejecución:

#### A. `ISO/IEC 27001:2022` — Anexo A · `10` controles

| ID | Control | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ISO-01** | `A.5.15` Control de acceso | **Parcial** | Se aplicaron una matriz de roles por perfil, decoradores de autorización y la validación de propiedad por identificador en las consultas. | El acceso a las métricas biométricas permanece habilitado tras finalizar una consulta; las transferencias de créditos permiten enumerar cuentas existentes y la aprobación administrativa no bloquea el registro durante la transacción. |
| **ISO-02** | `A.8.2` Acceso privilegiado | **Parcial** | Los cuatro servicios propios se ejecutan con usuarios sin privilegios y el proxy frontend limita las capacidades Linux. | El resto de los servicios no restringe las capacidades del núcleo, carece de un sistema de archivos raíz en solo lectura y no define límites de CPU, memoria ni procesos. |
| **ISO-03** | `A.8.5` Autenticación segura | **Parcial** | Se utilizan la derivación de claves con algoritmo robusto, el límite de intentos persistente en la base de datos y la revocación de la sesión al salir. | Falta la autenticación multifactor, la longitud mínima de clave es de ocho caracteres sin bloqueo contra listas filtradas, no existen flujos de cambio o recuperación y falta la expiración por inactividad. |
| **ISO-04** | `A.8.8` Vulnerabilidades técnicas | **Parcial** | Se dispone de una suite ampliada de pruebas unitarias y de seguridad, mientras que los escaneos estáticos y el análisis dinámico activo autenticado concluyeron sin hallazgos medios o superiores. | No existe integración continua automatizada de seguridad y las imágenes base no están fijadas por su hash criptográfico inmutable. |
| **ISO-05** | `A.8.9` Gestión de configuración | **Parcial** | Se incorporaron bloqueos activos en entorno productivo para la carga inicial de datos y el simulador externo, además de exigirse variables críticas al iniciar los contenedores. | La orquestación mezcla ajustes de desarrollo y producción, la aplicación autogenera automáticamente una clave secreta de respaldo sin detener el arranque cuando falta en el entorno y la descarga de tarjetas emite una política CSP duplicada. |
| **ISO-06** | `A.8.13` Respaldo de información | **No cumple** | La persistencia se mantuvo separada en volúmenes independientes para la base de datos y los archivos cargados. | No existen rutinas ni políticas de respaldo automatizado, cifrado de copias ni pruebas documentadas de restauración. |
| **ISO-07** | `A.8.15` Registro de eventos | **No cumple** | Se conservan los registros HTTP del servidor web y la captura básica de excepciones no controladas. | Falta una bitácora estructurada de eventos de seguridad y accesos clínicos; además, los workers en segundo plano escriben registros sin política de rotación. |
| **ISO-08** | `A.8.20` Seguridad de redes | **Parcial** | Los servicios internos no exponen puertos hacia el host y el proxy público bloquea explícitamente el acceso externo a las rutas internas. | Todos los contenedores comparten una única red plana sin segmentación entre la capa web expuesta y la capa interna de datos. |
| **ISO-09** | `A.8.24` Criptografía | **No cumple** | Se implementaron el almacenamiento seguro de contraseñas, la comparación en tiempo constante de secretos y la terminación TLS activa con redirección HTTPS y HSTS en el proxy público. | El envío de correo carece de cifrado en tránsito al remitir diagnósticos clínicos, las conexiones internas hacia la base de datos y la API externa no exigen TLS, faltan certificados de autoridad certificadora para producción y no existe cifrado en reposo. |
| **ISO-10** | `A.8.25 / A.8.28` Codificación segura | **Parcial** | Se emplean consultas SQL parametrizadas, protección anti-CSRF, validación anti-SSRF y una cobertura amplia de pruebas. | Las imágenes cargadas no eliminan metadatos ni se reconvierten para sanitizarlas, persiste una captura genérica de excepciones al sincronizar wearables y faltan escapes de comodines en las búsquedas de texto. |

#### B. `OWASP ASVS v4.0` — Nivel 2 · `12` controles

| ID | Capítulo ASVS | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ASVS-01** | `V2.1 / V2.4 / V2.8` Autenticación y MFA | **Parcial** | Se aplican el almacenamiento seguro de contraseñas y la eliminación de las credenciales fijas en la carga inicial. | La contraseña mínima es de ocho caracteres sin validación contra claves filtradas, falta la autenticación multifactor y no existe flujo de recuperación de cuenta. |
| **ASVS-02** | `V2.2` Anti-automatización | **Parcial** | Se implementó un límite persistente de intentos fallidos compartido en la base de datos para el ingreso y el registro. | Persiste la enumeración de correos al responder estados distintos en el registro y la transferencia de créditos, y la detección del origen confía directamente en la cabecera del proxy. |
| **ASVS-03** | `V3.2 / V3.3` Ciclo de sesión | **Parcial** | Se generó un identificador aleatorio de sesión de 32 bytes validado y revocable en el servidor al cerrar la sesión. | No existe expiración por inactividad ni un mecanismo para revocar todas las sesiones activas de un mismo usuario. |
| **ASVS-04** | `V3.4` Cookies seguras | **Parcial** | Se configuraron el atributo que impide el acceso desde scripts, la restricción entre sitios y el atributo seguro activo sobre HTTPS en el despliegue. | La cookie de sesión aún no utiliza el prefijo de seguridad estricto para cookies y en pruebas unitarias locales sigue operando sin cifrado. |
| **ASVS-05** | `V4.1` Control de acceso | **Parcial** | Se implementaron decoradores de rol y la comprobación explícita de propiedad en los controladores de negocio. | El consentimiento wearable sigue activo tras concluir una consulta, no se exige re-autenticación al transferir créditos y la aprobación de pagos no bloquea el registro durante la transacción. |
| **ASVS-06** | `V4.2` Protección CSRF | **Cumple** | Se comprobó la validación previa por solicitud en tiempo constante, el rechazo HTTP `403` verificado en ejecución y la aprobación en el escaneo dinámico. | — |
| **ASVS-07** | `V5.3 / V12.6` SQLi y SSRF | **Cumple** | Se corroboró el uso consistente de consultas parametrizadas, la validación de URLs externas sin redirecciones automáticas y la cobertura con pruebas unitarias específicas. | — |
| **ASVS-08** | `V12.1 / V12.5` Archivos | **Parcial** | Se realizan la verificación del formato real del archivo, el control del límite de tamaño, la asignación de nombres aleatorios y la validación de ruta segura en disco. | No se ejecuta un reprocesamiento de imagen ni la limpieza de metadatos ocultos tras la carga. |
| **ASVS-09** | `V6.4 / V14.1` Secretos y entorno | **Parcial** | Se comprobó la ausencia de secretos en el repositorio y se exigieron las variables obligatorias al levantar los contenedores. | El backend no aborta el arranque en producción si falta una clave secreta robusta, y los secretos aún residen en archivos de entorno sin un gestor dedicado. |
| **ASVS-10** | `V7.1 / V7.2` Registro de seguridad | **No cumple** | Se mantiene el registro de accesos HTTP y excepciones generales en el servidor web. | No existe un registro auditado de eventos de seguridad ni la rotación automática para los archivos de registro de los workers. |
| **ASVS-11** | `V9.1 / V9.2` Cifrado en tránsito | **No cumple** | El proxy público opera activamente con TLS 1.2 y 1.3, redirección HTTP hacia HTTPS, cabecera HSTS y bloqueo de arranque sin certificados en producción. | El servidor de correo opera sin transporte cifrado y tanto las conexiones a la base de datos como las dirigidas a la API externa carecen de TLS obligatorio. |
| **ASVS-12** | `V14.4` Cabeceras HTTP y CSP | **Parcial** | Se configuró una política CSP restrictiva sin estilos ni scripts en línea, aprobada en el análisis dinámico y sin duplicados en las rutas estándar. | Persiste la duplicidad de CSP al descargar tarjetas desde el endpoint de archivos y faltan cabeceras modernas de aislamiento entre orígenes. |

#### C. `HIPAA Security Rule` — `45 CFR §164.312` y `§164.308(a)(7)` · `8` controles

| ID | Salvaguarda HIPAA | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **HIPAA-01** | `§164.312(a)(1)` Control de acceso | **Parcial** | Se aplicaron la identificación única de usuario, la separación de roles y el registro de consentimiento para métricas biométricas. | El acceso del profesional a las métricas del paciente no expira al terminar la consulta y no existe un mecanismo de acceso clínico de emergencia auditado. |
| **HIPAA-02** | `§164.312(a)(2)(iii)` Cierre automático | **Parcial** | Se fijó una expiración absoluta de sesión de 8 horas y su invalidación inmediata al cerrar la sesión. | Carece de un cierre automático tras un periodo de inactividad en la interfaz. |
| **HIPAA-03** | `§164.312(a)(2)(iv)` Cifrado en reposo | **No cumple** | Se definió la separación estructural de las tablas clínicas y el almacenamiento dedicado para los archivos adjuntos. | Las notas clínicas, los diagnósticos, las métricas biométricas y las imágenes cargadas se almacenan sin cifrar en la base de datos y en el disco. |
| **HIPAA-04** | `§164.312(b)` Controles de auditoría | **No cumple** | Se cuenta únicamente con los registros HTTP de acceso general y la bitácora operativa de los procesos en segundo plano. | No existe un registro histórico inmutable que permita rastrear qué usuario consulta o modifica cada registro clínico electrónico. |
| **HIPAA-05** | `§164.312(c)(1)` Integridad | **Parcial** | Se utilizan transacciones atómicas en créditos, restricciones de integridad en la base de datos, consultas SQL parametrizadas y protección anti-CSRF. | La edición médica sobrescribe las notas y diagnósticos anteriores sin conservar historial de versiones ni verificación de integridad. |
| **HIPAA-06** | `§164.312(d)` Autenticación | **Parcial** | Se implementaron el hash criptográfico resistente, el bloqueo por intentos fallidos, la revocación de sesión y la comparación segura de tokens internos. | Falta la autenticación multifactor para el personal clínico y administrativo, la política de longitud mínima es baja y no existe recuperación segura de credenciales. |
| **HIPAA-07** | `§164.312(e)(1)` Seguridad en transmisión | **No cumple** | Se activaron la terminación TLS en el proxy frontend, la redirección obligatoria a HTTPS, HSTS y la cookie de sesión segura en el despliegue. | El envío de correos transmite diagnósticos clínicos sin cifrar por SMTP, las conexiones internas hacia la base de datos y servicios externos carecen de TLS y falta aprovisionar certificados emitidos por una autoridad certificadora en producción. |
| **HIPAA-08** | `§164.308(a)(7)` Respaldo de datos | **No cumple** | Se configuraron volúmenes persistentes independientes para la base de datos y los archivos de tarjetas. | Faltan los respaldos automatizados, el cifrado de las copias de seguridad y las pruebas periódicas de recuperación ante desastres. |

### 6.3 Porcentajes de cumplimiento normativo

Para el cálculo ponderado se asignó `1.0` por cumplimiento total, `0.5` por cumplimiento parcial y `0.0` por incumplimiento. La cobertura base agrupa los controles totales y parciales que ya cuentan con alguna mitigación técnica:

| Marco de referencia | Evaluados | Cumple | Parcial | No cumple | Cumplimiento estricto | Cumplimiento ponderado | Cobertura base |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISO/IEC 27001:2022 — Anexo A** | `10` | `0` | `7` | `3` | **0.0 %** | **35.0 %** | **70.0 %** |
| **OWASP ASVS v4.0 — Nivel 2** | `12` | `2` | `8` | `2` | **16.7 %** | **50.0 %** | **83.3 %** |
| **HIPAA Security Rule** | `8` | `0` | `4` | `4` | **0.0 %** | **25.0 %** | **50.0 %** |
| **Consolidado global** | **`30`** | **`2`** | **`19`** | **`9`** | **6.7 %** | **38.3 %** | **70.0 %** |

---

## 7. Conclusiones y hoja de ruta recomendada

### 7.1 Valoración final del estado de seguridad
1. **Alcance real de la mejora lograda:** Las intervenciones cerraron los `9` hallazgos puntuales de la auditoría inicial en el código y en el despliegue local, incluida la activación de HTTPS en `H05` con `TLSv1.3`, redirección `301`, HSTS, cookie segura y validación estricta que impide arrancar en producción sin certificados válidos. Además, se superaron `247` pruebas automatizadas, `0` hallazgos medios o superiores en Bandit y Trivy, y un escaneo dinámico activo autenticado con OWASP ZAP sobre los roles `paciente` y `admin` con `1,426` peticiones procesadas, `0` errores `5xx` y `0` alertas altas, medias o bajas. No obstante, superar pruebas funcionales y escaneos automatizados sobre los hallazgos iniciales no equivale a una certificación integral de seguridad, ya que dichos escaneos no suplen controles estructurales ausentes de arquitectura, criptografía interna y operación.
2. **Estado estricto frente a los marcos normativos:** La postura actual continúa siendo insuficiente para cualquier escenario con información clínica real. Con apenas **`2` de `30` controles cumplidos totalmente**, el cumplimiento estricto global se mantiene en el **`6.7 %`** y el ponderado en el **`38.3 %`**: tanto **ISO/IEC 27001:2022** como **HIPAA Security Rule** conservan un **`0.0 %` de cumplimiento estricto**, y **OWASP ASVS v4.0 Nivel 2** permanece en **`16.7 %`**. Persisten **`9` incumplimientos totales** críticos —entre ellos la ausencia total de cifrado en reposo, el envío de diagnósticos clínicos por SMTP sin cifrar, la falta de TLS en base de datos y API externa, la ausencia de una bitácora de auditoría clínica y la inexistencia de respaldos— junto con **`19` controles parciales** que mantienen debilidades activas como el acceso wearable abierto tras concluir consultas, la falta de bloqueo de registro en aprobaciones administrativas, la ausencia de autenticación multifactor y la red plana única entre contenedores.
3. **Dictamen de aptitud y condición de bloqueo:** Bajo un criterio estricto de auditoría, **HealthSync queda dictaminada como no apta para producción, exposición pública ni pruebas piloto con pacientes o datos reales**. Su operación actual debe restringirse estrictamente a un laboratorio aislado o demostración controlada con datos exclusivamente sintéticos. Ningún paso a producción debe autorizarse hasta montar certificados TLS emitidos por una autoridad certificadora, cerrar todos los bloqueadores críticos `P0` y resolver las brechas de control de acceso e identidad `P1`.

### 7.2 Prioridades recomendadas para el paso a producción
1. **Bloqueadores críticos antes de producción — Prioridad `P0`:**
   - Montar certificados TLS emitidos por una autoridad certificadora en el proxy público, exigir el cifrado en las conexiones hacia la base de datos y los servicios externos, configurar transporte seguro y autenticación en el servidor de correo y retirar los diagnósticos clínicos del cuerpo de los mensajes salientes.
   - Incorporar el cifrado en reposo para las notas clínicas y los archivos adjuntos, implementar una bitácora auditable de eventos de seguridad y accesos clínicos con rotación en los procesos auxiliares, y automatizar los respaldos cifrados con pruebas periódicas de restauración.
2. **Endurecimiento de identidad y control de acceso — Prioridad `P1`:**
   - Integrar la autenticación multifactor obligatoria para administradores y profesionales, elevar la longitud mínima de las contraseñas a `12` o más caracteres con un filtro contra claves filtradas, añadir el cierre por inactividad, habilitar la revocación masiva de sesiones, expirar el acceso biométrico al finalizar cada consulta y eliminar las respuestas diferenciadas que permiten enumerar correos.
3. **Aislamiento e ingeniería DevSecOps — Prioridad `P2`:**
   - Segmentar la red interna de contenedores entre la capa pública y la capa de datos, aplicar límites de recursos y restringir los permisos de ejecución en el resto de los servicios, eliminar la cabecera CSP duplicada en la descarga de tarjetas, limpiar los metadatos ocultos al procesar imágenes e integrar los escaneos estáticos y dinámicos autenticados de forma continua en un flujo CI/CD.
