"""Utilidades de autenticación, autorización, CSRF, contraseñas y rate limiting."""
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, g, request, session
from werkzeug.security import check_password_hash, generate_password_hash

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


def verificar_rate_limit(clave: str, max_intentos: int = 15, ventana_segundos: int = 300) -> bool:
    """Devuelve True si la petición está permitida, False si excedió el límite."""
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


def usuario_actual():
    """Carga el usuario autenticado verificando en BD que la cuenta siga activa."""
    if "id_cuenta" not in session:
        return None
    if hasattr(g, "_usuario_actual"):
        return g._usuario_actual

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
