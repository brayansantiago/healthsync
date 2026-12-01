# HealthSync — Backend

API REST del backend de HealthSync, construida con **Flask 3** bajo el patrón
**MVC** (Modelo–Vista–Controlador), con MySQL 8.4, sesiones firmadas, CSRF,
rate limiting y pruebas unitarias con **pytest** (sin necesidad de Docker).

---

## Arquitectura

El backend sigue una arquitectura en capas con separación estricta de
responsabilidades:

```
┌─────────────────────────────────────────────────────────────┐
│                        Cliente (SPA Vue)                     │
│              fetch con cookies + X-CSRF-Token                │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP /api/*
┌──────────────────────────▼──────────────────────────────────┐
│                   CONTROLLERS (blueprints)                   │
│   Validan entrada, aplican roles y devuelven JSON            │
│   auth · admin · alertas · consultas · creditos ·            │
│   generales · internas · referidos · wearables               │
└──────────┬───────────────────────────────┬──────────────────┘
           │                               │
┌──────────▼──────────┐         ┌──────────▼──────────────────┐
│      SERVICES       │         │          MODELS             │
│ Lógica de negocio   │         │ Acceso a datos MySQL        │
│ e integraciones:    │         │ (consultar/ejecutar/        │
│ · seguridad (auth,  │         │  confirmar/revertir)        │
│   CSRF, rate limit) │         │ Conexión por request vía    │
│ · correo (SMTP)     │         │ Flask g + transacciones     │
│ · api_externa (SSRF)│         │ explícitas                  │
│ · archivos (magic   │         └──────────┬──────────────────┘
│   bytes, rutas)     │                    │
│ · referidos (puntos)│                    │
└─────────────────────┘         ┌──────────▼──────────────────┐
                                │        MySQL 8.4            │
┌─────────────────────┐         │  10 tablas (cuentas,        │
│        UTILS        │         │  consultas, alertas,        │
│ Helpers puros:      │         │  métricas wearable, etc.)   │
│ parseo, ISO,        │         └─────────────────────────────┘
│ serialización       │
└─────────────────────┘
```

### Flujo de una petición

1. **Nginx** (frontend) recibe la petición del navegador y la proxifica a
   Gunicorn (`/api/*`).
2. **Fábrica Flask** (`app/__init__.py`): valida CSRF en peticiones mutantes,
   aplica cabeceras de seguridad y CORS, y enruta al blueprint correspondiente.
3. **Controller**: valida la entrada (con helpers de `utils`), verifica sesión
   y rol (decoradores de `services.seguridad`), y orquesta la operación.
4. **Services**: ejecutan la lógica de negocio (correos, validación de
   archivos, cliente externo con prevención SSRF, acreditación de referidos).
5. **Models**: consultas SQL siempre parametrizadas; commit explícito
   (`confirmar()`) o rollback (`revertir()`) en bloque try/except.
6. **Respuesta**: JSON uniforme; los errores HTTP devuelven `{"error": "..."}`.

### Seguridad implementada

| Mecanismo | Dónde |
|---|---|
| Contraseñas con scrypt + política mínima | `services/seguridad.py` |
| Sesiones firmadas (cookie HttpOnly, SameSite=Lax) | `config.py`, `__init__.py` |
| CSRF double-submit (`X-CSRF-Token`) en mutaciones | `services/seguridad.py` + before_request |
| Rate limiting en memoria por IP | `services/seguridad.py` |
| SQL 100 % parametrizado (anti-inyección) | `models/db.py` + controllers |
| Prevención SSRF en la API externa (URL base fija) | `services/api_externa.py` |
| Validación de imágenes por magic bytes + UUID | `services/archivos.py` |
| Sanitización de cabeceras SMTP (anti-inyección) | `services/correo.py` |
| Token interno `X-Internal-Token` para workers C++ | `controllers/internas.py` |
| Cabeceras nosniff / DENY / no-store / CORS allow-list | `app/__init__.py` |

---

## Estructura de carpetas

```
backend/
├── app/
│   ├── __init__.py              # Fábrica create_app(): blueprints, CSRF,
│   │                            # cabeceras de seguridad, CORS, errores
│   ├── config.py                # Configuración desde variables de entorno
│   ├── seed.py                  # Poblado inicial de datos (docker: app.seed)
│   │
│   ├── controllers/             # CAPA DE PRESENTACIÓN (blueprints Flask)
│   │   ├── auth.py              #   /api/auth: registro, ingresar, salir, yo
│   │   ├── admin.py             #   /api/admin: aprobación de profesionales
│   │   ├── alertas.py           #   /api/alertas: alertas programadas CRUD
│   │   ├── consultas.py         #   /api/consultas: agenda y cobro de consultas
│   │   ├── creditos.py          #   /api/creditos: saldo y transferencias
│   │   ├── generales.py         #   /api: salud, config, directorio, perfil
│   │   ├── internas.py          #   /api/internal: API para workers C++
│   │   ├── referidos.py         #   /api/referidos: canje de puntos premium
│   │   └── wearables.py         #   /api/wearables: dispositivos y sincronización
│   │
│   ├── models/                  # CAPA DE DATOS
│   │   └── db.py                # Conexión MySQL por request, consultas
│   │                            # parametrizadas, transacciones explícitas
│   │
│   ├── services/                # CAPA DE NEGOCIO / INTEGRACIONES
│   │   ├── seguridad.py         # Hash scrypt, política de contraseñas, CSRF,
│   │   │                        # rate limiting, decoradores login/rol
│   │   ├── correo.py            # Envío SMTP sanitizado (Mailpit en local)
│   │   ├── api_externa.py       # Cliente Open mHealth con prevención SSRF
│   │   ├── archivos.py          # Tarjetas profesionales: magic bytes, UUID,
│   │   │                        # rutas seguras, PNG de ejemplo
│   │   └── referidos.py         # Acreditación idempotente de puntos
│   │
│   └── utils/                   # UTILIDADES PURAS (sin I/O)
│       └── utilidades.py        # Parseo decimal/fechas, iso(), serializar_cuenta
│
├── tests/                       # Pruebas unitarias (pytest, sin Docker)
│   ├── conftest.py              # Fixtures: app, cliente, conexión MySQL falsa,
│   │                            # auth_paciente/auth_profesional/auth_admin
│   ├── test_utils.py            # Helpers puros
│   ├── test_seguridad.py        # Hash, CSRF, rate limit, decoradores
│   ├── test_db.py               # Capa de datos con conexión falsa
│   ├── test_config.py           # Carga de configuración por entorno
│   ├── test_correo.py           # Sanitización y envío SMTP
│   ├── test_api_externa.py      # Prevención SSRF
│   ├── test_archivos.py         # Magic bytes y rutas seguras
│   ├── test_servicio_referidos.py # Acreditación de puntos
│   └── test_controllers/        # Una suite por blueprint (9 archivos)
│       ├── test_auth.py
│       ├── test_admin.py
│       ├── test_alertas.py
│       ├── test_consultas.py
│       ├── test_creditos.py
│       ├── test_generales.py
│       ├── test_internas.py
│       ├── test_referidos.py
│       └── test_wearables.py
│
├── Dockerfile                   # python:3.13-slim + gunicorn (app:create_app())
├── gunicorn.conf.py             # 2 workers × 2 threads, logs a stdout
├── pytest.ini                   # Configuración de pytest
├── requirements.txt             # Dependencias de producción (versiones fijas)
└── requirements-dev.txt         # Producción + pytest (solo desarrollo)
```

### Reglas de la estructura

- **controllers/**: solo validación de entrada, autorización y orquestación.
  No contiene SQL directo ni lógica de negocio compleja.
- **services/**: lógica reutilizable entre controllers; es donde viven las
  reglas de negocio con efectos secundarios (BD, red, sistema de archivos).
- **models/**: único lugar que toca MySQL. Toda consulta va parametrizada.
- **utils/**: funciones puras y deterministas, trivialmente testeables.

---

## Comandos útiles

### Pruebas unitarias

```bash
cd backend

# Instalar dependencias de desarrollo (incluye pytest)
pip install -r requirements-dev.txt

# Suite completa (223 pruebas, sin Docker ni MySQL)
python -m pytest

# Verboso, un archivo, o un test puntual
python -m pytest -v
python -m pytest tests/test_seguridad.py
python -m pytest tests/test_controllers/test_auth.py::TestIngresar

# Cobertura (requiere pip install pytest-cov)
python -m pytest --cov=app --cov-report=term-missing
```

### Ejecutar el backend en local (sin Docker)

```bash
cd backend
pip install -r requirements.txt

# Requiere MySQL accesible; ver .env.example para las variables
set DB_HOST=localhost          # (Windows)  |  export DB_HOST=localhost (Linux)
python -m app.seed             # poblar base de datos (una vez)
gunicorn -c gunicorn.conf.py app:create_app()
```

### Verificación rápida

```bash
python -c "from app import create_app; app = create_app(); print(len(list(app.url_map.iter_rules())))"
# Debe imprimir 37 (rutas registradas, incluida la de /static)
```

---

## Pruebas unitarias

### Estrategia

- **Sin Docker ni MySQL**: `tests/conftest.py` sustituye
  `mysql.connector.connect` por una `ConexionFalsa` programable
  (`conexion_falsa.programar(fila1, fila2)` define lo que devolverá la
  siguiente consulta).
- **Autenticación en tests**: los decoradores `login_requerido`/`rol_requerido`
  resuelven `usuario_actual()` dentro de `app.services.seguridad`; por eso los
  fixtures `auth_paciente`, `auth_profesional` y `auth_admin` mockean
  `app.services.seguridad.consultar` (la carga del usuario desde la "BD") y
  crean la sesión firmada.
- **Servicios externos**: `smtplib.SMTP` y `requests.get/post` se mockean en
  los tests de correo y API externa.

### Cobertura por suite

| Archivo | Qué prueba |
|---|---|
| `test_utils.py` | Parseo de decimales/fechas, serialización segura de cuentas |
| `test_seguridad.py` | Hash, política de contraseñas, CSRF, rate limit, decoradores |
| `test_db.py` | Consultas, transacciones, conexión por request |
| `test_config.py` | Carga de configuración desde variables de entorno |
| `test_correo.py` | Sanitización anti-inyección SMTP y envío |
| `test_api_externa.py` | Prevención SSRF y cliente HTTP |
| `test_archivos.py` | Magic bytes PNG/JPG/WebP, rutas seguras |
| `test_servicio_referidos.py` | Acreditación idempotente de puntos |
| `test_controllers/test_auth.py` | Registro (paciente/profesional), login, logout |
| `test_controllers/test_admin.py` | Aprobación/rechazo de profesionales |
| `test_controllers/test_alertas.py` | CRUD de alertas con umbrales |
| `test_controllers/test_consultas.py` | Agenda, cobro de créditos, validaciones |
| `test_controllers/test_creditos.py` | Transferencias atómicas |
| `test_controllers/test_generales.py` | Salud, config, directorio, perfil |
| `test_controllers/test_internas.py` | Token interno, validación de profesionales |
| `test_controllers/test_referidos.py` | Resumen y canje de puntos |
| `test_controllers/test_wearables.py` | Dispositivos y sincronización |

---

## Variables de entorno relevantes

| Variable | Por defecto | Descripción |
|---|---|---|
| `DB_HOST` / `DB_USER` / `DB_PASSWORD` | `db` / `healthsync_app` | Conexión MySQL |
| `MYSQL_DATABASE` | `app` | Base de datos |
| `SECRET_KEY` | — | Firma de sesiones |
| `SMTP_HOST` / `SMTP_PORT` | `mailpit` / `1025` | Servidor de correo |
| `EXTERNAL_API_BASE_URL` | `http://mock-api:9000/openmhealth/v1` | API de wearables |
| `EXTERNAL_API_KEY` | *(vacía)* | Bearer token para la API externa |
| `WORKER_TOKEN` | *(vacía)* | Token de la API interna (`/api/internal`) |
| `UPLOAD_DIR` | `/var/lib/healthsync/uploads` | Tarjetas profesionales |
| `CORS_ALLOWED_ORIGINS` | *(vacía)* | Orígenes permitidos separados por coma |
| `SESSION_COOKIE_SECURE` | `false` | Cookie solo por HTTPS en producción |
