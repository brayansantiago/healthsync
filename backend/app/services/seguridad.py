"""Utilidades de autenticación, autorización, CSRF, contraseñas y rate limiting."""
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import abort, current_app, g, has_app_context, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from ..models import db
from ..models.db import consultar

_BLOQUEO_RL = threading.Lock()
_VENTANAS_RL: dict[str, deque[float]] = defaultdict(deque)


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def verificar_password(password_hash: str, password: str) -> bool:
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def validar_politica_password(password: str) -> str | None:
    if len(password) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if len(password) > 128:
        return "La contraseña no puede superar los 128 caracteres."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "La contraseña debe incluir al menos una letra y un número."
    return None


def asegurar_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validar_csrf_peticion() -> None:
    """Exige cabecera X-CSRF-Token en peticiones mutantes de usuarios autenticados."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.path.startswith("/api/internal/"):
        return
    if request.path in ("/api/auth/ingresar", "/api/auth/registro"):
        return
    if "id_cuenta" not in session:
        return
    esperado = session.get("csrf_token", "")
    recibido = request.headers.get("X-CSRF-Token", "")
    if not esperado or not hmac.compare_digest(esperado, recibido):
        abort(403, description="Token CSRF inválido o ausente.")


def _verificar_rate_limit_db(clave: str, max_intentos: int, ventana_segundos: int) -> bool:
    """Persiste contadores de rate limiting en MySQL con autocommit para compartirlos entre workers."""
    ahora = time.time()
    expira_en = ahora + ventana_segundos
    conn = db.mysql.connector.connect(**current_app.config["DB"], autocommit=True)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM rate_limit_intentos WHERE clave = %s AND expira_en <= %s",
            (clave, ahora),
        )
        cursor.execute(
            "SELECT COUNT(*) FROM rate_limit_intentos WHERE clave = %s AND expira_en > %s",
            (clave, ahora),
        )
        fila = cursor.fetchone()
        conteo = int(fila[0]) if fila else 0
        if conteo >= max_intentos:
            return False
        cursor.execute(
            "INSERT INTO rate_limit_intentos (clave, creado_en, expira_en) VALUES (%s, %s, %s)",
            (clave, ahora, expira_en),
        )
        return True
    finally:
        cursor.close()
        conn.close()


def verificar_rate_limit(clave: str, max_intentos: int = 15, ventana_segundos: int = 300) -> bool:
    """Devuelve True si la petición está permitida, False si excedió el límite."""
    if has_app_context() and current_app.config.get("RATE_LIMIT_BACKEND") == "db":
        return _verificar_rate_limit_db(clave, max_intentos, ventana_segundos)

    ahora = time.monotonic()
    with _BLOQUEO_RL:
        cola = _VENTANAS_RL[clave]
        limite = ahora - ventana_segundos
        while cola and cola[0] < limite:
            cola.popleft()
        if len(cola) >= max_intentos:
            return False
        cola.append(ahora)
        return True


def ip_cliente() -> str:
    reenviado = request.headers.get("X-Real-IP") or request.remote_addr or "desconocida"
    return reenviado.split(",")[0].strip()


def generar_id_sesion() -> str:
    """Genera un identificador único de sesión para permitir revocación en servidor."""
    return secrets.token_urlsafe(32)


def revocar_sesion(sid: str, id_cuenta: int, duracion: timedelta | None = None) -> None:
    """Registra el identificador de sesión como revocado en BD hasta su expiración."""
    if not sid or not id_cuenta:
        return
    vida = duracion or current_app.config.get("PERMANENT_SESSION_LIFETIME", timedelta(hours=8))
    expira_en = (datetime.now(timezone.utc) + vida).replace(tzinfo=None)
    try:
        db.ejecutar(
            """
            INSERT INTO sesiones_revocadas (sid, cuenta_id, expira_en)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE expira_en = VALUES(expira_en)
            """,
            (sid, int(id_cuenta), expira_en),
        )
        db.ejecutar("DELETE FROM sesiones_revocadas WHERE expira_en <= UTC_TIMESTAMP()")
        db.confirmar()
    except Exception:
        db.revertir()
        raise


def sesion_esta_revocada(sid: str) -> bool:
    """Comprueba en servidor si una sesión ya fue revocada y sigue dentro de vigencia."""
    if not sid:
        return False
    fila = db.consultar(
        """
        SELECT 1 AS revocada
        FROM sesiones_revocadas
        WHERE sid = %s AND expira_en > UTC_TIMESTAMP()
        LIMIT 1
        """,
        (sid,),
        uno=True,
    )
    return bool(fila)


def usuario_actual():
    """Carga el usuario autenticado verificando en BD revocación de sesión y estado activo."""
    if "id_cuenta" not in session:
        return None
    if hasattr(g, "_usuario_actual"):
        return g._usuario_actual

    sid = session.get("sid")
    if current_app.config.get("REQUIRE_SESSION_ID", False) and not sid:
        session.clear()
        g._usuario_actual = None
        return None
    if sid and sesion_esta_revocada(sid):
        session.clear()
        g._usuario_actual = None
        return None

    cuenta = consultar(
        """
        SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
               tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
               codigo_referido, puntos_referido, premium_hasta, motivo_rechazo, creado_en
        FROM cuentas
        WHERE id = %s
        """,
        (session["id_cuenta"],),
        uno=True,
    )
    if not cuenta or cuenta["estado"] != "activo":
        session.clear()
        g._usuario_actual = None
        return None

    g._usuario_actual = cuenta
    return cuenta


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if usuario_actual() is None:
            abort(401, description="Debe iniciar sesión para realizar esta acción.")
        return vista(*args, **kwargs)

    return envoltura


def rol_requerido(*roles):
    """Uso: @rol_requerido("admin") debajo de la definición de la ruta."""

    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            usuario = usuario_actual()
            if usuario is None:
                abort(401, description="Debe iniciar sesión para realizar esta acción.")
            if usuario["rol"] not in roles:
                abort(403, description="No tiene permisos para acceder a este recurso.")
            return vista(*args, **kwargs)

        return envoltura

    return decorador
