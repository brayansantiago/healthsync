# Informe Final de Remediación de Seguridad y Cumplimiento Normativo — HealthSync

**Fecha:** 13 de diciembre de 2026  
**Rama de trabajo:** `jorge/remediaciones` · base `e6eed20` · commits de remediación `d94cd10`, `1d5f15f`, `414571c`  
**Documentos fuente:** [matriz riesgos.md](./matriz%20riesgos.md) · [roadmap.md](./roadmap.md) · [workspace.md](./workspace.md)

---

## 1. Resumen ejecutivo

Este informe consolida las actividades de verificación contra el código fuente, planificación, remediación técnica, re-escaneo automatizado y evaluación del cumplimiento normativo ejecutadas sobre la plataforma de salud digital **HealthSync** a partir de los 9 hallazgos y observaciones reportados en la auditoría inicial, identificados de `H01` a `H09`.

### Resultados principales
- **Remediación de hallazgos de auditoría:** Se cerraron `8` de los `9` ítems tanto en el código como con la aplicación en ejecución, mientras que `1` quedó mitigado a nivel de configuración productiva:
  - Se corrigieron y verificaron con los servicios desplegados los hallazgos **Altos** `H02`, sobre las credenciales predeterminadas, y `H06`, relativo a la revocación de la sesión en el servidor; los hallazgos **Medios** `H03`, `H04` y `H07`, correspondientes a la ejecución sin privilegios en Nginx, el endurecimiento de la política CSP sin cabeceras duplicadas y el límite de intentos persistente entre procesos; el hallazgo **Bajo** `H08`, mediante la validación en tiempo constante del simulador externo; y la incidencia operativa `H09`, que impedía la autenticación de los workers C++.
  - Se comprobó dinámicamente `H01` y se confirmó que la protección anti-CSRF rechaza las solicitudes mutantes inválidas con el código HTTP `403`, por lo que se descartó como brecha activa.
  - En cuanto a `H05`, sobre el transporte cifrado HTTPS y el marcado seguro de las cookies, la aplicación quedó configurada de forma segura por defecto para producción y acompañada de una plantilla TLS lista para su uso, por lo que quedó pendiente únicamente la instalación operativa de certificados válidos en el entorno de producción definitivo.
- **Verificación mediante escaneos automatizados y pruebas:** Todos los análisis posteriores a los cambios concluyeron sin fallos críticos, altos ni medios:
  - El análisis estático SAST ejecutado con **Bandit 1.9.4** reportó `0` hallazgos críticos, altos o medios, y únicamente `2` observaciones bajas sin impacto explotable.
  - La revisión de dependencias, secretos y contenedores con **Trivy 0.74.0** arrojó `0` vulnerabilidades medias o superiores en paquetes, `0` secretos expuestos y `0` errores de configuración relevantes en contenedores.
  - El análisis dinámico DAST con **OWASP ZAP stable** finalizó con `65` comprobaciones aprobadas, `0` fallos y `3` advertencias bajas o informativas, donde se aprobaron expresamente la política CSP y el control anti-CSRF.
  - La suite de pruebas automatizadas con **pytest** alcanzó `247` pruebas aprobadas, integradas por `230` pruebas base y `17` pruebas nuevas específicas de la remediación.
- **Evaluación estricta de cumplimiento normativo:** Se auditaron `30` controles distribuidos en **ISO/IEC 27001:2022**, **OWASP ASVS v4.0 Nivel 2** e **HIPAA Security Rule**, y se descartó **PCI DSS v4.0** porque el sistema no procesa tarjetas de pago. El resultado arrojó un **cumplimiento ponderado global del `38.3 %`**, con `6.7 %` de cumplimiento estricto y `70.0 %` de cobertura técnica base. La aplicación alcanzó una postura sólida para un laboratorio o entorno controlado, aunque mantiene brechas estructurales previas a un despliegue real con datos clínicos, tales como el cifrado en tránsito para el correo y la base de datos, el cifrado en reposo, una bitácora de auditoría clínica, los respaldos automatizados, la autenticación multifactor y la segmentación de red entre contenedores.

---

## 2. Alcance, verificación inicial y priorización de hallazgos

### 2.1 Verificación técnica previa contra el código fuente

Al contrastar [matriz riesgos.md](./matriz%20riesgos.md) contra el código fuente base `e6eed20`, se confirmaron los 9 ítems reportados y se documentaron precisiones y hallazgos adicionales:

1. **Credenciales adicionales en `H02`:** Además de la contraseña fija de respaldo en la variable `SEED_PASSWORD` en la línea `180` del archivo `backend/app/seed.py`, se detectaron una segunda contraseña fija en la variable `ADMIN_PASSWORD` en la línea `195` del mismo archivo y un valor predeterminado para la variable `MYSQL_PASSWORD` en las líneas `10`, `47` y `66` del archivo `docker-compose.yml`.
2. **Aclaraciones sobre `H04`:** La línea `4` del archivo `frontend/nginx.conf` ya incluía la directiva `server_tokens off;` y no exponía la versión de Nginx; sin embargo, las líneas `40-42` del archivo `backend/app/__init__.py` y Nginx duplicaban cabeceras en la ruta `/api/*`, mientras que las vistas Vue contenían `7` atributos `style="..."` que impedían retirar la directiva `'unsafe-inline'`.
3. **Corrección de rutas del informe de auditoría:** El cierre de sesión de `H06` se encuentra en las líneas `201-204` del archivo `backend/app/controllers/auth.py` y no en `routes/auth.py`; la definición Compose de `H08` se ubica en el archivo `docker-compose.yml` y no en `dockercompose.yml`; y el nombre exacto de la cabecera en `H04` es `X-Frame-Options`.
4. **Cobertura de `H01` y causa de `H09`:** Se comprobó que el decorador `@app.before_request proteger_csrf` en las líneas `34-36` de `backend/app/__init__.py` y las líneas `47-60` de `backend/app/services/seguridad.py` protege todas las rutas mutantes autenticadas. Asimismo, se determinó que `H09` se debía al rechazo HTTP `401` devuelto en las líneas `19-24` del controlador `backend/app/controllers/internas.py` cuando la variable `WORKER_TOKEN` faltaba en los servicios `worker-validador` y `worker-monitor` por la ausencia de la directiva `env_file: .env` en `docker-compose.yml`.

### 2.2 Evaluación CVSS v3.1 y orden de atención

Para establecer el orden de atención se aplicó el estándar **CVSS v3.1 de FIRST**, cruzado con el impacto de negocio sobre los datos clínicos, los roles administrativos y los saldos de créditos:

| Orden | ID | Hallazgo u observación | Vector CVSS v3.1 Base | Score | Severidad | Impacto en negocio y prioridad |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- |
| **1** | **H02** | Credenciales iniciales predeterminadas | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` · `9.1` si `AC:L` | **7.4** | **Alta** | Permite el acceso administrativo o profesional directo sobre los datos clínicos y los créditos; prioridad P1 en la Etapa 1. |
| **2** | **H05** | Transporte HTTP sin cifrar y cookie de sesión sin atributo seguro | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Expone las credenciales y la cookie de sesión frente a la interceptación de red fuera de localhost; prioridad P1 antes de pasar a producción en la Etapa 1. |
| **3** | **H06** | Ausencia de revocación de la sesión en el servidor | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4** | **Alta** | Permite reutilizar una cookie válida hasta por 8 horas tras el cierre de la sesión; prioridad P1 en la Etapa 1. |
| **4** | **H09** | Workers internos con rechazos HTTP `401` recurrentes | No aplica · incidencia operativa | **0.0** | **Informativa** | Impide evaluar las alertas clínicas y las validaciones automáticas; prioridad P1 diagnóstica en la Etapa 1. |
| **5** | **H01** | Protección CSRF personalizada | `AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:H/A:N` · hipotético | **5.3** | **Media** | Constituye un probable falso positivo porque el control existe en el código; requiere verificación dinámica en la Etapa 1. |
| **6** | **H07** | Límite de intentos en memoria por proceso | `AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N` | **5.9** | **Media** | Permite duplicar los intentos entre procesos paralelos y se pierde en los reinicios; prioridad P2 en la Etapa 2. |
| **7** | **H03** | Contenedor del proxy web con usuario privilegiado | `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` | **4.8** | **Media** | Amplía el impacto en caso de que el proxy frontend resulte comprometido; prioridad P2 en la Etapa 2. |
| **8** | **H04** | Política CSP permisiva con estilos en línea y cabeceras duplicadas | `AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.2** | **Media** | Debilita la defensa en profundidad frente a la inyección de estilos en el navegador; prioridad P2 en la Etapa 2. |
| **9** | **H08** | Validación débil del token en el simulador externo | `AV:A/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N` | **3.1** | **Baja** | El servicio opera restringido a la red interna con datos sintéticos; prioridad P3 en la Etapa 3. |

---

## 3. Plan de remediación ejecutado

El plan se organizó en tres etapas secuenciales con responsables por rol técnico, fechas estimadas entre el `2026-12-13` y el `2026-12-17`, y criterios verificables de cierre:

| Etapa | ID | Acciones correctivas planificadas | Prioridad | Responsable | Fecha estimada | Justificación y criterio de cierre |
| :---: | :---: | :--- | :---: | :--- | :---: | :--- |
| **Etapa 1** | **H09** | Sincronizar la carga de variables de entorno y exigir un token interno no vacío entre el backend y los workers en la orquestación. | `P1 diagnóstico` | DevOps y Backend | `2026-12-13` | Restablece las alertas clínicas y la validación automática. Cierre: se observan respuestas HTTP `200` continuas en los registros de ambos workers. |
| **Etapa 1** | **H01** | Ejecutar pruebas dinámicas sobre las rutas mutantes con token ausente, inválido y válido para confirmar o descartar un falso positivo. | `P1 verificar` | Seguridad, QA y Backend | `2026-12-13` | Evita refactorizaciones innecesarias al validar el control activo. Cierre: se obtiene un rechazo HTTP `403` consistente. |
| **Etapa 1** | **H02** | Eliminar las contraseñas predeterminadas en la carga inicial y en la orquestación; exigir secretos externos y desactivar la carga inicial automática en producción. | `P1` | Backend y DevOps | `2026-12-14` | Previene el acceso directo sin fuerza bruta. Cierre: se produce un fallo controlado al iniciar sin secreto o en producción. |
| **Etapa 1** | **H05** | Activar la cookie segura por defecto fuera de desarrollo, emitir HSTS solo bajo HTTPS y proveer una configuración TLS para el proxy web. | `P1 producción` | DevOps y Backend | `2026-12-14` | Protege las credenciales y las cookies en tránsito. Cierre: el atributo seguro queda activo en producción y la plantilla TLS resulta validada. |
| **Etapa 1** | **H06** | Incorporar un identificador de sesión validado y revocable en la base de datos al cerrar la sesión. | `P1` | Backend, Seguridad y QA | `2026-12-14` | Impide reutilizar cookies después de cerrar la sesión. Cierre: se devuelve HTTP `401` al reenviar una cookie revocada. |
| **Etapa 2** | **H07** | Migrar los contadores de intentos fallidos a un almacén compartido en la base de datos y añadir un límite global por dirección IP. | `P2` | Backend | `2026-12-15` | Evita la evasión entre procesos paralelos o reinicios. Cierre: se aplica un bloqueo HTTP `429` consistente entre workers. |
| **Etapa 2** | **H03** | Ejecutar el proxy frontend con un usuario sin privilegios, un puerto no privilegiado y capacidades Linux mínimas. | `P2` | DevOps | `2026-12-16` | Aplica el principio de mínimo privilegio en la capa expuesta. Cierre: el servicio se ejecuta sin usuario raíz y el proxy opera correctamente. |
| **Etapa 2** | **H04** | Trasladar los estilos en línea de la interfaz a hojas externas, endurecer la política CSP y centralizar las cabeceras en el proxy. | `P2` | Frontend, DevOps y Backend | `2026-12-16` | Refuerza la mitigación en el navegador y elimina la duplicidad. Cierre: la política CSP queda sin estilos en línea y con cero cabeceras repetidas. |
| **Etapa 3** | **H08** | Validar el secreto real en tiempo constante dentro del simulador externo y bloquear su arranque en producción. | `P3` | Backend y DevOps | `2026-12-17` | Reduce el riesgo de desplazamiento lateral dentro de la red interna sobre datos sintéticos. Cierre: se responde HTTP `401` con un token arbitrario y `403` en producción. |

---

## 4. Modificaciones realizadas y evidencias verificables

Las correcciones se implementaron mediante tres commits atómicos verificables en el historial Git del rango `e6eed20..414571c`:

### 4.1 Detalle de commits y cambios por archivo

| Commit | Alcance | Hallazgos | Archivos modificados o creados | Cambios implementados |
| :--- | :--- | :---: | :--- | :--- |
| **`d94cd10`** | Backend, BD y pruebas | `H02`, `H05`, `H06`, `H07`, `H01` | `database/init/02-healthsync.sql`, `backend/app/seed.py`, `backend/app/config.py`, `backend/app/__init__.py`, `backend/app/services/seguridad.py`, `backend/app/controllers/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_remediaciones.py` | • Se crearon las tablas `sesiones_revocadas` y `rate_limit_intentos` en la base de datos MySQL.<br>• Se eliminaron las contraseñas de respaldo en el archivo `seed.py` mediante la función `_obtener_secreto_obligatorio` y se bloqueó la ejecución automática cuando la variable `APP_ENV=production` está activa sin `ALLOW_SEED=true`.<br>• Se activó por defecto el método `_session_cookie_secure()` fuera de los entornos de desarrollo y se condicionó la cabecera `Strict-Transport-Security` al tráfico HTTPS.<br>• Se implementó la emisión obligatoria del identificador `sid` en la ruta `/ingresar`, su verificación en cada petición y su revocación al invocar la ruta `/salir`.<br>• Se incorporó el método `_verificar_rate_limit_db()` con el parámetro `autocommit=True` compartido entre los workers, además de un límite por dirección IP bajo la clave `login-ip:{ip}` de `30` intentos cada `300 s`.<br>• Se añadieron `17` pruebas de verificación en el archivo `backend/tests/test_remediaciones.py`. |
| **`1d5f15f`** | Frontend y Nginx | `H03`, `H04`, `H05` | `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/nginx.tls.conf`, `frontend/src/styles.css`, `frontend/src/main.js`, `frontend/src/views/AdminView.vue`, `frontend/src/views/ConsultasView.vue`, `frontend/src/views/PanelView.vue`, `frontend/src/views/WearablesView.vue` | • Se configuró el servidor Nginx sin privilegios mediante la instrucción `USER nginx` con `uid=101`, el archivo `pid /tmp/nginx.pid` y el puerto `8080`.<br>• Se extrajeron los `7` atributos `style="..."` de las vistas Vue a clases dedicadas en la hoja `frontend/src/styles.css`.<br>• Se retiró la directiva `'unsafe-inline'` de la regla `style-src` y se aplicó la instrucción `proxy_hide_header` en la ruta `/api/` para las cabeceras `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`.<br>• Se creó la plantilla `frontend/nginx.tls.conf` con soporte para TLS 1.2 y 1.3, redirección HTTP `301` hacia HTTPS y la cabecera HSTS. |
| **`414571c`** | Simulador e infraestructura | `H08`, `H09`, `H02`, `H03` | `mock-api/app.py`, `docker-compose.yml`, `.env.example` | • Se incorporó la comparación en tiempo constante mediante la función `hmac.compare_digest` contra la variable `EXTERNAL_API_KEY` y se añadió el bloqueo con código `403` o la excepción `RuntimeError` bajo `APP_ENV=production` en el archivo `mock-api/app.py`.<br>• Se declararon las directivas `env_file: .env` y `${WORKER_TOKEN:?...}` en los servicios `worker-validador` y `worker-monitor`.<br>• Se eliminaron las contraseñas predeterminadas en los archivos `docker-compose.yml` y `.env.example`.<br>• Se aplicó la restricción `cap_drop: [ALL]` y se actualizó el mapeo hacia el puerto `8080` para el servicio `web`. |

### 4.2 Evidencia de pruebas automatizadas post-remediación
- **Suite `pytest` completa:** La suite registró el resultado `247 passed` y `0` fallos tras los cambios finales, incluyendo las `17` pruebas dedicadas a verificar los hallazgos `H01`, `H02`, `H05`, `H06`, `H07` y `H08`.
- **Verificación de estáticos y contenedor frontend:** Se comprobó la ausencia de atributos `style=` o `:style` restantes en el directorio `frontend/`, se ejecutó sin errores la compilación de Vite y Docker, y se verificó que el contenedor `healthsync-web-1` se ejecuta con el usuario `uid=101(nginx)` y supera la validación `nginx -t`.

---

## 5. Escaneos automatizados y análisis comparativo

### 5.1 Resultados de herramientas automatizadas post-remediación

| Herramienta | Tipo | Alcance | Resultado observado |
| :--- | :--- | :--- | :--- |
| **Bandit `1.9.4`** | Estático SAST | `backend/app/` y `mock-api/app.py` · `2,667` LOC | Se obtuvieron `0` alertas Críticas, Altas o Medias, y `2` observaciones Bajas: la regla `B311` por el uso de un PRNG determinista no criptográfico en la línea `71` de `mock-api/app.py`, y la regla `B112` por la cláusula `except Exception: continue` en la línea `173` de `wearables.py`. |
| **Trivy `0.74.0`** | Estático SCA, secretos e IaC | Dependencias `pip`/`npm`, secretos y 4 Dockerfiles | Se detectaron `0` vulnerabilidades con severidad `MEDIUM+`, `0` secretos expuestos y `0` errores de configuración `MEDIUM+`. |
| **OWASP ZAP `stable`** | Dinámico DAST | Aplicación desplegada en `http://host.docker.internal:8081` | El escaneo concluyó con `65 PASS`, `0 FAIL` y `3 WARN` bajas o informativas: la alerta `[90004]` por cabeceras COEP, la alerta `[10049]` por caché estática y la alerta `[10109]` por detección como SPA; asimismo, se aprobaron las reglas `PASS: CSP [10055]` y `PASS [10202]`. |
| **Pruebas HTTP y sobre contenedores en ejecución** | Verificación funcional dirigida | Entorno Docker Compose iniciado con todos sus servicios | `H01`: se confirmó el rechazo `403` sin token o con token inválido; `H03`: se comprobó la ejecución bajo el usuario `uid=101(nginx)`; `H04`: se verificaron `0` cabeceras duplicadas y la regla `style-src 'self'`; `H06`: se obtuvo `401` al reenviar la cookie tras cerrar sesión en `/salir`; `H07`: se registraron `12` respuestas `401` y el bloqueo `429` en el intento `13` entre `2` workers; `H08`: se recibió `401` con token inválido y `200` con el válido; `H09`: se observaron registros de `worker-monitor` y `worker-validador` sin errores `401`. |

### 5.2 Comparativa antes vs. después e interpretación

| Estado post-intervención | Hallazgos | Interpretación |
| :--- | :---: | :--- |
| **Cerrados y verificados: `8` de `9`** | `H01`, `H02`, `H03`, `H04`, `H06`, `H07`, `H08`, `H09` | Se eliminaron todas las vulnerabilidades Altas en el código, todas las Medias, la Baja del simulador y el fallo operativo de autenticación en los workers. |
| **Mitigado en código; pendiente de despliegue: `1` de `9`** | `H05` | Quedaron listas la protección segura de las cookies en producción y la plantilla TLS del proxy web; su cierre definitivo depende de instalar certificados válidos en el entorno productivo. |
| **Hallazgos menores posteriores** | `B311`, `B112`, `[90004]` | El uso determinista de aleatoriedad en el simulador constituye un falso positivo propio de su función de prueba; la captura amplia de excepciones al sincronizar wearables y el refuerzo de cabeceras de aislamiento representan mejoras menores sin riesgo explotable directo. |

---

## 6. Evaluación de cumplimiento normativo

### 6.1 Marcos seleccionados y justificación
Considerando el dominio clínico de **HealthSync**, orientado a la telemedicina con datos médicos, métricas biométricas de dispositivos wearables, validación profesional y créditos virtuales internos, se evaluaron tres marcos de referencia:
1. **`ISO/IEC 27001:2022` — Anexo A:** Gobernanza de seguridad de la información y controles tecnológicos organizativos y técnicos.
2. **`OWASP ASVS v4.0` — Nivel 2:** Verificación técnica profunda para aplicaciones web y APIs que procesan información sensible.
3. **`HIPAA Security Rule` — `45 CFR §164.312` y `§164.308(a)(7)`:** Salvaguardas técnicas y de contingencia exigibles sobre información clínica electrónica protegida.
4. **Exclusión de `PCI DSS v4.0`:** No resulta aplicable al alcance actual porque la plataforma opera únicamente con créditos internos y no almacena, procesa ni transmite datos de tarjetas de pago.

### 6.2 Lista de chequeo consolidada bajo auditoría estricta

Se evaluaron `30` controles técnicos y normativos exigiendo evidencia completa en el código fuente, la configuración de infraestructura y el comportamiento en ejecución:

#### A. `ISO/IEC 27001:2022` — Anexo A · `10` controles

| ID | Control | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ISO-01** | `A.5.15` Control de acceso | **Parcial** | Se aplicaron una matriz de roles por perfil, decoradores de autorización y la validación de propiedad por identificador en las consultas. | El acceso a las métricas biométricas permanece habilitado tras finalizar una consulta; las transferencias de créditos permiten enumerar cuentas existentes y la aprobación administrativa no bloquea el registro durante la transacción. |
| **ISO-02** | `A.8.2` Acceso privilegiado | **Parcial** | Los cuatro servicios propios se ejecutan con usuarios sin privilegios y el proxy frontend limita las capacidades Linux. | El resto de los servicios no restringe las capacidades del núcleo, carece de un sistema de archivos raíz en solo lectura y no define límites de CPU, memoria ni procesos. |
| **ISO-03** | `A.8.5` Autenticación segura | **Parcial** | Se utilizan la derivación de claves con algoritmo robusto, el límite de intentos persistente en la base de datos y la revocación de la sesión al salir. | Falta la autenticación multifactor, la longitud mínima de clave es de ocho caracteres sin bloqueo contra listas filtradas, no existen flujos de cambio o recuperación y falta la expiración por inactividad. |
| **ISO-04** | `A.8.8` Vulnerabilidades técnicas | **Parcial** | Se dispone de una suite ampliada de pruebas unitarias y de seguridad, mientras que los escaneos estáticos y dinámicos concluyeron sin hallazgos medios o superiores. | No existe integración continua automatizada de seguridad, la prueba dinámica fue pasiva sin sesión autenticada y las imágenes base no están fijadas por su hash criptográfico inmutable. |
| **ISO-05** | `A.8.9` Gestión de configuración | **Parcial** | Se incorporaron bloqueos activos en entorno productivo para la carga inicial de datos y el simulador externo, además de exigirse variables críticas al iniciar los contenedores. | La orquestación mezcla ajustes de desarrollo y producción, la aplicación autogenera automáticamente una clave secreta de respaldo sin detener el arranque cuando falta en el entorno y la descarga de tarjetas emite una política CSP duplicada. |
| **ISO-06** | `A.8.13` Respaldo de información | **No cumple** | La persistencia se mantuvo separada en volúmenes independientes para la base de datos y los archivos cargados. | No existen rutinas ni políticas de respaldo automatizado, cifrado de copias ni pruebas documentadas de restauración. |
| **ISO-07** | `A.8.15` Registro de eventos | **No cumple** | Se conservan los registros HTTP del servidor web y la captura básica de excepciones no controladas. | Falta una bitácora estructurada de eventos de seguridad y accesos clínicos; además, los workers en segundo plano escriben registros sin política de rotación. |
| **ISO-08** | `A.8.20` Seguridad de redes | **Parcial** | Los servicios internos no exponen puertos hacia el host y el proxy público bloquea explícitamente el acceso externo a las rutas internas. | Todos los contenedores comparten una única red plana sin segmentación entre la capa web expuesta y la capa interna de datos. |
| **ISO-09** | `A.8.24` Criptografía | **No cumple** | Se implementaron el almacenamiento seguro de contraseñas, la comparación en tiempo constante de secretos y la plantilla TLS para el proxy. | El proxy activo opera sobre HTTP sin cifrar; el envío de correo carece de cifrado en tránsito al remitir diagnósticos clínicos; las conexiones hacia la base de datos y la API externa no exigen TLS, y falta cifrado en reposo. |
| **ISO-10** | `A.8.25 / A.8.28` Codificación segura | **Parcial** | Se emplean consultas SQL parametrizadas, protección anti-CSRF, validación anti-SSRF y una cobertura amplia de pruebas. | Las imágenes cargadas no eliminan metadatos ni se reconvierten para sanitizarlas, persiste una captura genérica de excepciones al sincronizar wearables y faltan escapes de comodines en las búsquedas de texto. |

#### B. `OWASP ASVS v4.0` — Nivel 2 · `12` controles

| ID | Capítulo ASVS | Estado | Evidencia verificada | Brecha detectada |
| :---: | :--- | :---: | :--- | :--- |
| **ASVS-01** | `V2.1 / V2.4 / V2.8` Autenticación y MFA | **Parcial** | Se aplican el almacenamiento seguro de contraseñas y la eliminación de las credenciales fijas en la carga inicial. | La contraseña mínima es de ocho caracteres sin validación contra claves filtradas, falta la autenticación multifactor y no existe flujo de recuperación de cuenta. |
| **ASVS-02** | `V2.2` Anti-automatización | **Parcial** | Se implementó un límite persistente de intentos fallidos compartido en la base de datos para el ingreso y el registro. | Persiste la enumeración de correos al responder estados distintos en el registro y la transferencia de créditos, y la detección del origen confía directamente en la cabecera del proxy. |
| **ASVS-03** | `V3.2 / V3.3` Ciclo de sesión | **Parcial** | Se generó un identificador aleatorio de sesión de 32 bytes validado y revocable en el servidor al cerrar la sesión. | No existe expiración por inactividad ni un mecanismo para revocar todas las sesiones activas de un mismo usuario. |
| **ASVS-04** | `V3.4` Cookies seguras | **Parcial** | Se configuraron el atributo que impide el acceso desde scripts, la restricción entre sitios y el marcado seguro automático fuera de desarrollo. | En desarrollo local la cookie viaja sin cifrado y la cookie de sesión no utiliza el prefijo de seguridad estricto para cookies. |
| **ASVS-05** | `V4.1` Control de acceso | **Parcial** | Se implementaron decoradores de rol y la comprobación explícita de propiedad en los controladores de negocio. | El consentimiento wearable sigue activo tras concluir una consulta, no se exige re-autenticación al transferir créditos y la aprobación de pagos no bloquea el registro durante la transacción. |
| **ASVS-06** | `V4.2` Protección CSRF | **Cumple** | Se comprobó la validación previa por solicitud en tiempo constante, el rechazo HTTP `403` verificado en ejecución y la aprobación en el escaneo dinámico. | — |
| **ASVS-07** | `V5.3 / V12.6` SQLi y SSRF | **Cumple** | Se corroboró el uso consistente de consultas parametrizadas, la validación de URLs externas sin redirecciones automáticas y la cobertura con pruebas unitarias específicas. | — |
| **ASVS-08** | `V12.1 / V12.5` Archivos | **Parcial** | Se realizan la verificación del formato real del archivo, el control del límite de tamaño, la asignación de nombres aleatorios y la validación de ruta segura en disco. | No se ejecuta un reprocesamiento de imagen ni la limpieza de metadatos ocultos tras la carga. |
| **ASVS-09** | `V6.4 / V14.1` Secretos y entorno | **Parcial** | Se comprobó la ausencia de secretos en el repositorio y se exigieron las variables obligatorias al levantar los contenedores. | El backend no aborta el arranque en producción si falta una clave secreta robusta, y los secretos aún residen en archivos de entorno sin un gestor dedicado. |
| **ASVS-10** | `V7.1 / V7.2` Registro de seguridad | **No cumple** | Se mantiene el registro de accesos HTTP y excepciones generales en el servidor web. | No existe un registro auditado de eventos de seguridad ni la rotación automática para los archivos de registro de los workers. |
| **ASVS-11** | `V9.1 / V9.2` Cifrado en tránsito | **No cumple** | Se prepararon la plantilla TLS y la cabecera HSTS para su despliegue productivo. | El entorno activo sirve HTTP sin cifrar; el servidor de correo opera sin transporte cifrado y tanto la base de datos como la API externa carecen de TLS obligatorio. |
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
| **HIPAA-07** | `§164.312(e)(1)` Seguridad en transmisión | **No cumple** | Se habilitaron el marcado seguro de la cookie de sesión en producción y la plantilla TLS lista para el proxy frontend. | El envío de correos transmite diagnósticos clínicos sin cifrar por SMTP; la interfaz activa usa HTTP y las conexiones internas carecen de TLS. |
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
1. **Mejora verificable frente al estado inicial:** Las intervenciones eliminaron todos los riesgos técnicos **Altos**, **Medios** y **Bajos** que se identificaron en la auditoría inicial, dejando `8` de `9` ítems cerrados y `H05` mitigado por configuración, sin hallazgos medios o superiores en los análisis estáticos ni dinámicos y con `247` pruebas automatizadas aprobadas.
2. **Adecuación por entorno:** La aplicación alcanzó un nivel sólido para un laboratorio o entorno controlado, con defensa comprobada frente a la inyección SQL, los ataques CSRF y SSRF, las contraseñas débiles en la carga inicial, el secuestro de sesión tras el cierre y la fuerza bruta distribuida entre procesos.
3. **Condición para el paso a producción en salud:** Bajo un criterio normativo estricto sobre los tres marcos evaluados, el **cumplimiento ponderado global del `38.3 %`** indica que la plataforma no debe desplegarse en producción con datos clínicos reales hasta resolver las brechas estructurales ajenas al alcance de la auditoría inicial.

### 7.2 Prioridades recomendadas para el paso a producción
1. **Bloqueadores críticos antes de producción — Prioridad `P0`:**
   - Habilitar HTTPS con certificados válidos en el proxy público, exigir el cifrado en las conexiones hacia la base de datos y los servicios externos, configurar transporte seguro y autenticación en el servidor de correo y retirar los diagnósticos clínicos del cuerpo de los mensajes salientes.
   - Incorporar el cifrado en reposo para las notas clínicas y los archivos adjuntos, implementar una bitácora auditable de eventos de seguridad y accesos clínicos con rotación en los procesos auxiliares, y automatizar los respaldos cifrados con pruebas periódicas de restauración.
2. **Endurecimiento de identidad y control de acceso — Prioridad `P1`:**
   - Integrar la autenticación multifactor obligatoria para administradores y profesionales, elevar la longitud mínima de las contraseñas a `12` o más caracteres con un filtro contra claves filtradas, añadir el cierre por inactividad, habilitar la revocación masiva de sesiones, expirar el acceso biométrico al finalizar cada consulta y eliminar las respuestas diferenciadas que permiten enumerar correos.
3. **Aislamiento e ingeniería DevSecOps — Prioridad `P2`:**
   - Segmentar la red interna de contenedores entre la capa pública y la capa de datos, aplicar límites de recursos y restringir los permisos de ejecución en el resto de los servicios, eliminar la cabecera CSP duplicada en la descarga de tarjetas, limpiar los metadatos ocultos al procesar imágenes e integrar pruebas dinámicas autenticadas y escaneos continuos en el flujo de integración.
