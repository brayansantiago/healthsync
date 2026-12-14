"""Fixtures compartidos para las pruebas unitarias de HealthSync.

Estrategia: no se toca MySQL, SMTP ni la API externa real. La capa de datos
(app.models.db) se mockea a nivel de conexión, y los servicios externos se
sustituyen por dobles de prueba.
"""
import os
import sys
from pathlib import Path
from unittest import mock

import pytest

# Permite importar el paquete `app` desde backend/
sys.path.insert(0, str(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class _CursorFalso:
    """Cursor que simula mysql.connector sobre resultados precargados."""

    def __init__(self, resultados):
        self._resultados = list(resultados)
        self._indice = 0
        self.lastrowid = 1
        self.rowcount = 0

    def execute(self, _sql, _params=None):
        pass

    def fetchone(self):
        if self._indice < len(self._resultados):
            fila = self._resultados[self._indice]
            self._indice += 1
            return fila
        return None

    def fetchall(self):
        filas = self._resultados[self._indice:]
        self._indice = len(self._resultados)
        return list(filas)

    def close(self):
        pass


class ConexionFalsa:
    """Reemplaza mysql.connector.connect para pruebas sin base de datos."""

    def __init__(self):
        self.confirmada = False
        self.revertida = False
        self.cerrada = False
        self._resultados = []

    # --- programación de resultados por consulta ---
    def programar(self, *filas):
        self._resultados.append(list(filas))

    def _cursor(self):
        cursor = _CursorFalso(self._resultados.pop(0) if self._resultados else [])
        return cursor

    def cursor(self, dictionary=False):
        return self._cursor()

    def commit(self):
        self.confirmada = True

    def rollback(self):
        self.revertida = True

    def close(self):
        self.cerrada = True


@pytest.fixture()
def conexion_falsa(monkeypatch):
    """Sustituye la conexión MySQL por una falsa programable.

    Uso: conexion_falsa.programar(fila1, fila2) -> el próximo cursor devolverá esas filas.
    """
    conexion = ConexionFalsa()
    monkeypatch.setattr(
        "app.models.db.mysql.connector.connect",
        lambda **_kwargs: conexion,
    )
    return conexion


@pytest.fixture()
def app(tmp_path):
    """Aplicación Flask configurada para pruebas (sin servicios externos reales)."""
    os.environ["APP_ENV"] = "test"
    os.environ["SESSION_COOKIE_SECURE"] = "false"
    os.environ["RATE_LIMIT_BACKEND"] = "memory"
    os.environ["UPLOAD_DIR"] = str(tmp_path / "uploads")
    os.environ["EXTERNAL_API_BASE_URL"] = "http://mock-api.test"
    os.environ["EXTERNAL_API_KEY"] = "llave-prueba"
    os.environ["SMTP_HOST"] = "smtp-prueba.test"

    from app import create_app

    aplicacion = create_app()
    aplicacion.config.update(TESTING=True, SECRET_KEY="clave-de-pruebas")
    yield aplicacion

    for variable in (
        "APP_ENV",
        "SESSION_COOKIE_SECURE",
        "RATE_LIMIT_BACKEND",
        "UPLOAD_DIR",
        "EXTERNAL_API_BASE_URL",
        "EXTERNAL_API_KEY",
        "SMTP_HOST",
    ):
        os.environ.pop(variable, None)


@pytest.fixture()
def cliente(app):
    """Cliente HTTP de prueba de Flask."""
    return app.test_client()


def _autenticar(cliente, usuario):
    """Mockea la carga del usuario en app.services.seguridad y crea la sesión.

    Los decoradores login_requerido/rol_requerido resuelven usuario_actual()
    dentro de app.services.seguridad, por lo que el mock debe ir allí.
    El parche permanece activo hasta el final del test.
    """
    parche_consultar = mock.patch("app.services.seguridad.consultar", return_value=usuario)
    parche_revocada = mock.patch("app.services.seguridad.sesion_esta_revocada", return_value=False)
    parche_consultar.start()
    parche_revocada.start()
    with cliente.session_transaction() as sesion:
        sesion["id_cuenta"] = usuario["id"]
        sesion["sid"] = "sid-prueba"
        sesion["csrf_token"] = "t"
    yield parche_consultar
    parche_revocada.stop()
    parche_consultar.stop()


@pytest.fixture()
def auth_paciente(app, cliente):
    """Usuario autenticado como paciente (id=1). Devuelve el dict del usuario."""
    usuario = {
        "id": 1,
        "nombre": "Laura Gómez",
        "email": "paciente1@healthsync.test",
        "rol": "paciente",
        "estado": "activo",
        "saldo_creditos": 500.0,
        "codigo_referido": "HS-ABC12345",
        "puntos_referido": 200,
        "premium_hasta": None,
        "fecha_nacimiento": None,
        "especialidad": None,
        "tarifa_consulta": 0,
    }
    for _ in _autenticar(cliente, usuario):
        yield usuario


@pytest.fixture()
def auth_profesional(app, cliente):
    """Usuario autenticado como profesional (id=3)."""
    usuario = {
        "id": 3,
        "nombre": "Dra. Ana",
        "email": "profesional1@healthsync.test",
        "rol": "profesional",
        "estado": "activo",
        "saldo_creditos": 100.0,
        "codigo_referido": "HS-PROFE001",
        "puntos_referido": 0,
        "premium_hasta": None,
        "fecha_nacimiento": None,
        "especialidad": "Cardiología",
        "tarifa_consulta": 60.0,
    }
    for _ in _autenticar(cliente, usuario):
        yield usuario


@pytest.fixture()
def auth_admin(app, cliente):
    """Usuario autenticado como administrador (id=9)."""
    usuario = {
        "id": 9,
        "nombre": "Admin",
        "email": "admin@healthsync.test",
        "rol": "admin",
        "estado": "activo",
        "saldo_creditos": 0.0,
        "codigo_referido": "HS-ADMIN001",
        "puntos_referido": 0,
        "premium_hasta": None,
        "fecha_nacimiento": None,
        "especialidad": None,
        "tarifa_consulta": 0,
    }
    for _ in _autenticar(cliente, usuario):
        yield usuario
