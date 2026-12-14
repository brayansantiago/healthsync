"""Carga de configuración de HealthSync desde variables de entorno con valores seguros por defecto."""
import copy
import os
import secrets
from datetime import timedelta
from pathlib import Path

CONFIG_HEALTHSYNC = {
    "clave": "healthsync",
    "nombre": "HealthSync",
    "roles": {
        "paciente": {"etiqueta": "Paciente", "registro_publico": True, "requiere_aprobacion": False},
        "profesional": {"etiqueta": "Profesional de salud", "registro_publico": True, "requiere_aprobacion": True},
        "admin": {"etiqueta": "Administrador", "registro_publico": False, "requiere_aprobacion": False},
    },
    "cuentas_prueba": [
        {
            "nombre": "Laura Gómez (Paciente 1)",
            "email": "paciente1@healthsync.test",
            "rol": "paciente",
            "estado": "activo",
            "fecha_nacimiento": "1992-05-14",
            "saldo_creditos": 500.0,
            "codigo_referido": "HS-PACIENTE1",
            "puntos_referido": 200,
        },
        {
            "nombre": "Carlos Ruiz (Paciente 2)",
            "email": "paciente2@healthsync.test",
            "rol": "paciente",
            "estado": "activo",
            "fecha_nacimiento": "1995-09-22",
            "saldo_creditos": 500.0,
            "codigo_referido": "HS-PACIENTE2",
            "referido_por_email": "paciente1@healthsync.test",
            "puntos_referido": 0,
        },
        {
            "nombre": "Dra. Ana Martínez",
            "email": "profesional1@healthsync.test",
            "rol": "profesional",
            "estado": "activo",
            "fecha_nacimiento": "1984-03-10",
            "especialidad": "Cardiología",
            "tarifa_consulta": 60.0,
            "saldo_creditos": 100.0,
            "codigo_referido": "HS-PROFE001",
            "generar_tarjeta": True,
        },
        {
            "nombre": "Dr. Julián Torres",
            "email": "profesional2@healthsync.test",
            "rol": "profesional",
            "estado": "activo",
            "fecha_nacimiento": "1981-11-28",
            "especialidad": "Medicina Interna",
            "tarifa_consulta": 45.0,
            "saldo_creditos": 100.0,
            "codigo_referido": "HS-PROFE002",
            "generar_tarjeta": True,
        },
        {
            "nombre": "Dra. Sofía Méndez (Pendiente Manual)",
            "email": "pendiente.manual@healthsync.test",
            "rol": "profesional",
            "estado": "pendiente",
            "fecha_nacimiento": None,
            "especialidad": "Neurología",
            "tarifa_consulta": 70.0,
            "saldo_creditos": 0.0,
            "codigo_referido": "HS-PEND0001",
            "generar_tarjeta": False,
        },
    ],
    "api_externa": {
        "nombre": "Open mHealth (simulada)",
        "url_simulador": "http://mock-api:9000/openmhealth/v1",
    },
}


def cargar_caso() -> dict:
    """Devuelve la definición de roles, cuentas semilla y API externa de HealthSync."""
    caso = os.environ.get("CASO", "healthsync").strip().lower()
    if caso != "healthsync":
        raise ValueError(f"Caso no soportado en este proyecto: {caso!r}")
    return copy.deepcopy(CONFIG_HEALTHSYNC)


def parametros_db() -> dict:
    usuario = os.environ.get("DB_USER") or os.environ.get("MYSQL_USER") or "healthsync_app"
    if usuario == "root":
        password = os.environ.get("DB_PASSWORD") or os.environ.get("MYSQL_ROOT_PASSWORD", "")
    else:
        password = os.environ.get("DB_PASSWORD") or os.environ.get("MYSQL_PASSWORD", "")
    return {
        "host": os.environ.get("DB_HOST", "db"),
        "port": int(os.environ.get("DB_PORT", "3306")),
        "user": usuario,
        "password": password,
        "database": os.environ.get("MYSQL_DATABASE", "app"),
        "connection_timeout": 5,
    }


def _origenes_cors() -> set[str]:
    crudo = os.environ.get("CORS_ALLOWED_ORIGINS", "")
    return {origen.strip() for origen in crudo.split(",") if origen.strip()}


def _secret_key() -> str:
    """Usa SECRET_KEY solo si es robusta; si viene vacía o con el valor de ejemplo, genera una aleatoria."""
    clave = os.environ.get("SECRET_KEY", "").strip()
    if len(clave) < 32 or clave.lower().startswith("cambiar"):
        return secrets.token_hex(32)
    return clave


def _entorno_actual() -> str:
    return os.environ.get("APP_ENV", "production").strip().lower() or "production"


def _session_cookie_secure(entorno: str) -> bool:
    """Activa Secure por defecto fuera de desarrollo/pruebas locales."""
    valor = os.environ.get("SESSION_COOKIE_SECURE")
    if valor is not None and valor.strip() != "":
        return valor.strip().lower() == "true"
    return entorno not in ("development", "local", "test")


def cargar_configuracion() -> dict:
    caso = cargar_caso()
    entorno = _entorno_actual()
    url_externa = os.environ.get("EXTERNAL_API_BASE_URL", "").strip() or caso["api_externa"]["url_simulador"]
    upload_dir = Path(os.environ.get("UPLOAD_DIR", "/var/lib/healthsync/uploads")).resolve()
    return {
        "APP_ENV": entorno,
        "SECRET_KEY": _secret_key(),
        "SESSION_COOKIE_NAME": "hs_sesion",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": _session_cookie_secure(entorno),
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=8),
        "REQUIRE_SESSION_ID": True,
        "RATE_LIMIT_BACKEND": os.environ.get("RATE_LIMIT_BACKEND", "db").strip().lower(),
        "MAX_CONTENT_LENGTH": 5 * 1024 * 1024,
        "CASO": caso,
        "DB": parametros_db(),
        "WORKER_TOKEN": os.environ.get("WORKER_TOKEN", ""),
        "SMTP_HOST": os.environ.get("SMTP_HOST", "mailpit"),
        "SMTP_PORT": int(os.environ.get("SMTP_PORT", "1025")),
        "MAIL_FROM": os.environ.get("MAIL_FROM", f"no-responder@{caso['clave']}.test"),
        "EXTERNAL_API_BASE_URL": url_externa.rstrip("/"),
        "EXTERNAL_API_KEY": os.environ.get("EXTERNAL_API_KEY", ""),
        "UPLOAD_DIR": upload_dir,
        "CORS_ALLOWED_ORIGINS": _origenes_cors(),
        "PUNTOS_POR_REFERIDO": 100,
        "PUNTOS_POR_MES_PREMIUM": 200,
    }
