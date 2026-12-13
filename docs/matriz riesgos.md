# **Matriz consolidada de riesgos y análisis técnico de hallazgos**

La Tabla 7 consolida los nueve hallazgos y observaciones identificados mediante el análisis estático, dinámico y manual. Cada elemento incluye identificador único, clasificación OWASP/CWE, severidad cualitativa, estado de evidencia y prioridad de atención.

### **Tabla 7**

#### *Matriz consolidada de hallazgos y observaciones técnicas*

| ID | Debilidad | OWASP / CWE | Severidad | Estado | Prioridad |
| :---- | :---- | :---- | :---- | :---- | :---- |
| H01 | Protección CSRF personalizada / alerta S4502 | A01:2021 / CWE-352 | Media (potencial) | Potencial; control presente en código | P1 verificar |
| H02 | Credencial semilla predeterminada | A07:2021 / CWE-798 | Alta | Confirmado por código | P1 |
| H03 | Imagen Nginx sin directiva USER | A05:2021 / CWE-250 | Media | Confirmado por configuración | P2 |
| H04 | CSP permisiva para estilos (unsafe-inline) | A05:2021 / CWE-693 | Media | Confirmado en código, ZAP y Burp | P2 |
| H05 | Transporte HTTP y cookie sin Secure | A02:2021 / CWE- 319, CWE-614 | Alta (condicional) | Observado dinámicamente | P1 producción |
| H06 | Ausencia de revocación de sesión en servidor | A07:2021 / CWE-613 | Alta (potencial) | Potencial por código y cookie | P1 verificar |
| H07 | Limitación de intentos en memoria por proceso | A07:2021 / CWE-307 | Media | Confirmado por diseño | P2 |
| H08 | Validación débil de Bearer en simulador | A07:2021 / CWE-287 | Baja | Confirmado por código (interno) | P3 |
| H09 | Workers internos con respuestas HTTP 401 | Incidencia operativa | Informativa | Observada en logs | P1 diagnóstico |

Nota. Elaboración del equipo auditor. La severidad cualitativa considera exposición e impacto CID sin asignar CVSS numérico ante ausencia de explotación confirmada.

**H01 — Protección CSRF personalizada y alerta S4502**

### **Identificador: H01 \| Clasificación: CWE-352; OWASP A01:2021 \| Severidad: Media (potencial) \| Prioridad: P1 verificar**

SonarQube (regla python:S4502) marca backend/app/\_\_init\_\_.py:16 y mockapi/app.py:16 como incidencias críticas por presunta desactivación de CSRF. Sin embargo, la revisión de código confirma que el backend registra proteger\_csrf en before\_request y compara el encabezado X-CSRF-Token mediante hmac.compare\_digest en services/seguridad.py, excluyendo GET, HEAD, OPTIONS, login, registro y rutas internas. Por su parte, mock-api solo expone consultas GET y no utiliza cookies. No se confirma ausencia de protección CSRF; la alerta corresponde a un posible falso positivo de la regla automática que exige verificación dinámica.

**Evidencia:** SonarQube regla python:S4502 (Tabla 4, Tabla 10 y Figura 12); inspección de backend/app/\_\_init\_\_.py:16, mock-api/app.py:16 y backend/app/services/seguridad.py.

**Vector de ataque:** Si existiera una ruta mutante (POST, PUT, PATCH o DELETE) excluida indebidamente de proteger\_csrf o sin validación estricta de origen, un atacante podría inducir a un usuario autenticado a visitar un sitio malicioso que envíe automáticamente una solicitud forjada aprovechando la cookie de sesión hs\_sesion (en especial si se debilita

SameSite), ejecutando transferencias de créditos o cambios clínicos sin consentimiento.

**Impacto CID:** Integridad de operaciones clínicas, consentimientos y transferencias de créditos ante una omisión en la validación del token.

**Remediación y criterio de cierre:** Auditar el listado completo de rutas mutantes y ejecutar pruebas en Burp Repeater con token X-CSRF-Token válido, ausente e incorrecto usando una sesión autenticada. Cierre: rechazo HTTP 403 consistente sin token válido y operación exitosa con token legítimo.

**H02 — Credencial semilla predeterminada en código fuente**

### **Identificador: H02 \| Clasificación: CWE-798; OWASP A07:2021 \| Severidad: Alta \| Prioridad: P1**

El archivo backend/app/seed.py en la línea 180 define una contraseña fija como valor de respaldo (fallback) cuando no se suministra la variable de entorno SEED\_PASSWORD. La credencial literal se omite en este informe por buenas prácticas. El archivo ENTREGA.md confirma que el mecanismo inicializa cuentas sintéticas con privilegios administrativos y de usuarios.

**Evidencia:** SonarQube regla python:S2068 (Tabla 4, Tabla 10 y Figura 12); inspección directa de backend/app/seed.py:180 y ENTREGA.md.

**Vector de ataque:** Si la aplicación se despliega en un entorno compartido o de producción sin sobrescribir SEED\_PASSWORD o manteniendo activo el proceso de inicialización, un atacante con acceso al repositorio o conocimiento de la contraseña predeterminada puede autenticarse directamente en POST /api/auth/ingresar como administrador o profesional, comprometiendo cuentas y datos clínicos sin requerir fuerza bruta.

**Impacto CID:** Confidencialidad e integridad de cuentas administrativas, datos clínicos de pacientes y saldos de créditos.

**Remediación y criterio de cierre:** Eliminar la contraseña fija como fallback en despliegues no locales, exigir la inyección de secretos externos, deshabilitar la ejecución automática de seed en producción y rotar todas las credenciales. Cierre: arranque fallido si falta el secreto externo en entornos no locales y ausencia de credenciales conocidas.

**H03 — Contenedor Nginx sin usuario no privilegiado**

### **Identificador: H03 \| Clasificación: CWE-250; OWASP A05:2021 \| Severidad: Media \| Prioridad: P2**

El archivo frontend/Dockerfile en la línea 8 emplea la imagen base nginx:1.30-alpine sin declarar una directiva USER no privilegiada. Aunque no se comprobó el UID efectivo en tiempo de ejecución ni una técnica de escape de contenedor, el patrón incumple el principio de mínimo privilegio en contenedores.

**Evidencia:** SonarQube regla docker:S6471 (Tabla 4, Tabla 10 y Figura 12); inspección directa de frontend/Dockerfile:8.

**Vector de ataque:** Ante una vulnerabilidad futura en Nginx o en la configuración del proxy inverso que permita ejecución de comandos o escritura arbitraria de archivos dentro del contenedor, el atacante obtendría privilegios de root dentro del espacio de nombres del contenedor, facilitando la manipulación de la interfaz servida, el robo de tráfico en tránsito hacia el backend o el pivote hacia la red interna de Compose.

**Impacto CID:** Integridad de archivos estáticos y configuración del proxy, y confidencialidad del tráfico enrutado por Nginx.

**Remediación y criterio de cierre:** Migrar a una imagen Nginx no privilegiada (puerto alto superior a 1024), declarar USER explícito, eliminar capacidades innecesarias del kernel y mantener no-new-privileges. Cierre: verificación de UID distinto de 0 en ejecución y pruebas de regresión del proxy.

**H04 — Política CSP permisiva para estilos y cabeceras duplicadas**

### **Identificador: H04 \| Clasificación: CWE-693; OWASP A05:2021 \| Severidad: Media \| Prioridad: P2**

El archivo frontend/nginx.conf configura Content-Security-Policy con la directiva style-src 'self' 'unsafe-inline'. Aunque script-src permanece restringido a 'self', permitir estilos en línea debilita la defensa en profundidad. Adicionalmente, las respuestas de la API observadas en Burp Repeater muestran cabeceras de seguridad duplicadas (X-Content-Type-Options, XFrame-Options y Referrer-Policy) emitidas tanto por Flask como por Nginx, junto con la exposición de Server: nginx.

**Evidencia:** OWASP ZAP 2.17.1 (Tabla 5 y Figura 2, dos instancias de riesgo medio); Burp Proxy y Repeater en GET / y GET /api/creditos (Figuras 19, 20, 25, 26 y 31); inspección de frontend/nginx.conf.

**Vector de ataque:** Si un atacante logra inyectar contenido HTML o atributos de estilo controlados en alguna vista de Vue 3, la directiva style-src 'unsafe-inline' le permitiría ejecutar ataques de inyección CSS (UI redressing, ocultamiento de advertencias o exfiltración lateral de tokens/campos mediante selectores de atributos y peticiones externas), reduciendo la barrera de mitigación frente a XSS.

**Impacto CID:** Integridad de la interfaz de usuario y debilitamiento de la defensa en profundidad en el navegador; no confirma XSS explotable.

**Remediación y criterio de cierre:** Migrar estilos en línea a hojas locales o clases controladas, validar el cambio en modo Content-Security-Policy-Report-Only, retirar 'unsafeinline', ocultar la cabecera Server y centralizar las cabeceras de seguridad en una sola capa

(Nginx). Cierre: cabecera CSP endurecida sin alertas en ZAP y sin duplicación de encabezados.

**H05 — Transporte HTTP en claro y cookie de sesión sin atributo Secure**

### **Identificador: H05 \| Clasificación: CWE-319, CWE-614; OWASP A02:2021 \| Severidad: Alta (condicional a despliegue) \| Prioridad: P1 producción**

El archivo config.py define SESSION\_COOKIE\_SECURE mediante variable de entorno con valor predeterminado false, y Nginx atiende tráfico únicamente sobre HTTP en el laboratorio local. La inspección directa de la respuesta HTTP en Burp Repeater confirma la emisión de SetCookie: hs\_sesion=...; HttpOnly; Path=/; SameSite=Lax sin el atributo Secure.

**Evidencia:** Burp Repeater en GET /api/creditos mostrando Set-Cookie sin Secure sobre http\://127.0.0.1:8001 (Figura 25); OWASP ZAP 2.17.1 (Tabla 5); inspección de backend/app/config.py y frontend/nginx.conf.

**Vector de ataque:** Si la aplicación se expone fuera de loopback (127.0.0.1) sin terminación TLS obligatoria y con SESSION\_COOKIE\_SECURE en false, un atacante posicionado en la misma red o en un intermediario (Man-in-the-Middle) puede interceptar en texto claro tanto las credenciales enviadas a POST /api/auth/ingresar como la cookie hs\_sesion en cada solicitud, logrando secuestro completo de sesión.

**Impacto CID:** Confidencialidad e integridad de credenciales, sesiones activas, datos clínicos y operaciones de créditos.

**Remediación y criterio de cierre:** Habilitar TLS válido en el punto de ingreso, forzar redirección permanente a HTTPS, establecer SESSION\_COOKIE\_SECURE=true por defecto fuera de desarrollo y emitir Strict-Transport-Security únicamente sobre HTTPS propio. Cierre: verificación en Burp/ZAP de transporte cifrado y presencia de HttpOnly, SameSite=Lax y Secure en hs\_sesion.

**H06 — Ausencia de revocación de sesión en servidor tras cierre de sesión**

### **Identificador: H06 \| Clasificación: CWE-613; OWASP A07:2021 \| Severidad: Alta (potencial) \| Prioridad: P1 verificar**

El archivo backend/app/routes/auth.py en las líneas 201–204 ejecuta únicamente session.clear() al cerrar sesión. La captura de Burp Repeater confirma que hs\_sesion utiliza el formato estándar de cookie firmada en cliente de Flask (carga útil codificada en Base64 firmada con clave secreta) y no se observa en código un registro de revocación o identificador de sesión validado en servidor. No se ejecutó prueba de replay posterior al logout en esta fase.

**Evidencia:** Inspección de backend/app/routes/auth.py:201–204; formato de cookie firmada hs\_sesion observado en Burp Repeater (Figura 25).

**Vector de ataque:** Un atacante que obtenga una copia de la cookie hs\_sesion antes de que el usuario cierre sesión (por ejemplo, desde un equipo compartido o mediante intercepción en HTTP) podría reenviar dicha cookie en solicitudes posteriores a POST /api/auth/salir. Debido a que la firma criptográfica de la cookie sigue siendo válida hasta su fecha de expiración

(Expires), el servidor aceptaría la sesión como legítima.

**Impacto CID:** Confidencialidad e integridad por acceso no autorizado persistente tras el cierre de sesión voluntario del usuario.

**Remediación y criterio de cierre:** Almacenar sesiones en servidor o incorporar un identificador de sesión (jti/sid) verificable contra una lista de sesiones activas o revocadas en base de datos o caché, invalidándolo en /api/auth/salir. Cierre: prueba en Burp Repeater reutilizando una cookie previa tras logout con respuesta HTTP 401 o 403 sin retorno de datos.

**H07 — Limitación de intentos de autenticación en memoria por proceso**

### **Identificador: H07 \| Clasificación: CWE-307; OWASP A07:2021 \| Severidad: Media \| Prioridad: P2**

El módulo services/seguridad.py mantiene las ventanas de control de intentos fallidos en estructuras de memoria locales de cada proceso Python, mientras que gunicorn.conf.py configura dos workers independientes. El endpoint de autenticación en auth.py fija un límite de 12 intentos por IP y correo en una ventana de 300 segundos.

**Evidencia:** Inspección de backend/app/services/seguridad.py, backend/gunicorn.conf.py y backend/app/routes/auth.py; verificación de respuestas HTTP 401 en Burp Repeater (Figuras 29–31).

**Vector de ataque:** Un atacante que ejecute ataques de fuerza bruta o credential stuffing contra POST /api/auth/ingresar puede distribuir solicitudes concurrentes entre los distintos workers de Gunicorn —multiplicando en la práctica el umbral efectivo de intentos permitidos— o aprovechar reinicios del contenedor para restablecer a cero los contadores en memoria.

**Impacto CID:** Confidencialidad de cuentas de usuario frente a ataques automatizados de adivinación de contraseñas; no se acredita fuerza bruta exitosa en laboratorio.

**Remediación y criterio de cierre:** Centralizar los contadores de limitación de tasa en un almacén compartido con TTL (por ejemplo, Redis o tabla dedicada) aplicando controles combinados por cuenta e IP. Cierre: prueba controlada verificando respuesta HTTP 429 consistente entre workers y persistencia del bloqueo tras reinicio del servicio.

**H08 — Validación insuficiente de token Bearer en servicio simulador**

### **Identificador: H08 \| Clasificación: CWE-287; OWASP A07:2021 \| Severidad: Baja \| Prioridad: P3**

El servicio interno mock-api/app.py verifica únicamente que el encabezado Authorization comience con el prefijo Bearer y contenga una cadena no vacía, sin comparar el valor contra un secreto configurado. Se trata de un componente sintético de soporte para simulación de Open mHealth dentro de la red interna de Docker.

**Evidencia:** Inspección directa de mock-api/app.py y definición de red interna en dockercompose.yml.

**Vector de ataque:** Si el puerto o servicio mock-api llegara a exponerse fuera de la red privada de Compose o un atacante lograra pivotar desde otro contenedor comprometido, podría consultar datos simulados enviando cualquier cadena arbitraria en Authorization: Bearer , evadiendo el control de autenticación previsto.

**Impacto CID:** Confidencialidad de datos sintéticos en caso de exposición indebida; no acredita acceso a información clínica real.

**Remediación y criterio de cierre:** Mantener el aislamiento estricto del servicio sin publicación de puertos al host, validar un secreto compartido mediante comparación en tiempo constante si el simulador se utiliza en ambientes compartidos y prohibir su despliegue en producción. Cierre: rechazo HTTP 401 ante cualquier token distinto al secreto configurado.

**H09 — Respuestas HTTP 401 recurrentes en workers internos**

### **Identificador: H09 \| Clasificación: Incidencia operativa de disponibilidad (sin CWE de vulnerabilidad demostrada) \| Severidad: Informativa \| Prioridad: P1 diagnóstico**

Los registros de ejecución de los contenedores healthsync-worker-monitor y healthsyncworker-validador evidencian respuestas HTTP 401 recurrentes al consumir endpoints internos del backend. No se ha demostrado que el fenómeno derive en una vulnerabilidad explotable ni se ha confirmado su causa raíz exacta.

**Evidencia:** Logs de ejecución de los contenedores healthsync-worker-monitor y healthsync-worker-validador recopilados en el reconocimiento (Tabla 3).

**Vector de ataque:** No corresponde a un vector de explotación ofensivo demostrado; sin embargo, una desincronización de tokens internos o permisos impide que los workers ejecuten la evaluación automática de alertas clínicas y la validación programada de profesionales, degradando controles operativos y de disponibilidad.

**Impacto CID:** Disponibilidad de alertas automatizadas y flujo de validación de profesionales; impacto clínico únicamente hipotético en laboratorio.

**Remediación y criterio de cierre:** Correlacionar el secreto/token de autenticación interna configurado entre backend y workers, revisar los logs de Nginx/Flask y validar la ejecución de ambos workers con registros sintéticos. Cierre: respuestas HTTP 200 en los workers y evidencia verificable de alertas y aprobaciones generadas.