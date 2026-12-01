"""Pruebas unitarias de app.controllers.auth (registro, ingresar, salir, yo)."""
from unittest import mock

import pytest

from app.services import seguridad


@pytest.fixture(autouse=True)
def _limpiar_rate_limit():
    seguridad._VENTANAS_RL.clear()
    yield
    seguridad._VENTANAS_RL.clear()


class TestRegistro:
    def test_registro_paciente_exitoso(self, cliente, conexion_falsa):
        # 1) email no existe; 2) código de referido no usado; 3) INSERT
        conexion_falsa.programar()          # SELECT email
        conexion_falsa.programar()          # SELECT codigo_referido (vacío)
        conexion_falsa.programar()          # INSERT
        conexion_falsa.programar()          # acreditar referido (sin referidor)
        respuesta = cliente.post("/api/auth/registro", json={
            "nombre": "Laura Gómez",
            "email": "laura@test.com",
            "password": "clave1234",
            "rol": "paciente",
            "fecha_nacimiento": "1992-05-14",
        })
        assert respuesta.status_code == 201
        cuerpo = respuesta.get_json()
        assert cuerpo["estado"] == "activo"
        assert cuerpo["codigo_referido"].startswith("HS-")

    def test_registro_profesional_queda_pendiente(self, cliente, conexion_falsa, tmp_path):
        import io
        conexion_falsa.programar()  # SELECT email
        conexion_falsa.programar()  # SELECT codigo_referido
        conexion_falsa.programar()  # INSERT
        respuesta = cliente.post("/api/auth/registro", data={
            "nombre": "Dra. Ana",
            "email": "ana@test.com",
            "password": "clave123",
            "rol": "profesional",
            "fecha_nacimiento": "1984-03-10",
            "especialidad": "Cardiología",
            "tarjeta_profesional": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"x" * 20), "tarjeta.png"),
        })
        assert respuesta.status_code == 201
        assert respuesta.get_json()["estado"] == "pendiente"

    def test_nombre_corto_rechazado(self, cliente):
        respuesta = cliente.post("/api/auth/registro", json={"nombre": "A", "email": "a@test.com", "password": "clave123", "rol": "paciente", "fecha_nacimiento": "1992-05-14"})
        assert respuesta.status_code == 400

    def test_email_invalido_rechazado(self, cliente):
        respuesta = cliente.post("/api/auth/registro", json={"nombre": "Ana", "email": "no-es-correo", "password": "clave123", "rol": "paciente", "fecha_nacimiento": "1992-05-14"})
        assert respuesta.status_code == 400

    def test_password_debil_rechazada(self, cliente):
        respuesta = cliente.post("/api/auth/registro", json={"nombre": "Ana", "email": "a@test.com", "password": "sololettras", "rol": "paciente", "fecha_nacimiento": "1992-05-14"})
        assert respuesta.status_code == 400

    def test_rol_admin_no_es_publico(self, cliente):
        respuesta = cliente.post("/api/auth/registro", json={"nombre": "Admin", "email": "a@test.com", "password": "clave123", "rol": "admin", "fecha_nacimiento": "1990-01-01"})
        assert respuesta.status_code == 400

    def test_email_duplicado_da_409(self, cliente, conexion_falsa):
        conexion_falsa.programar({"id": 7})  # email ya existe
        respuesta = cliente.post("/api/auth/registro", json={"nombre": "Ana", "email": "existe@test.com", "password": "clave123", "rol": "paciente", "fecha_nacimiento": "1992-05-14"})
        assert respuesta.status_code == 409

    def test_codigo_referido_invalido_rechazado(self, cliente, conexion_falsa):
        conexion_falsa.programar()  # email libre
        conexion_falsa.programar()  # referidor no encontrado
        respuesta = cliente.post("/api/auth/registro", json={
            "nombre": "Ana", "email": "a@test.com", "password": "clave123",
            "rol": "paciente", "fecha_nacimiento": "1992-05-14", "codigo_referido": "HS-NOEXISTE",
        })
        assert respuesta.status_code == 400

    def test_profesional_sin_tarjeta_rechazado(self, cliente):
        respuesta = cliente.post("/api/auth/registro", json={
            "nombre": "Dra. Ana", "email": "a@test.com", "password": "clave123",
            "rol": "profesional", "fecha_nacimiento": "1984-03-10", "especialidad": "Cardiología",
        })
        assert respuesta.status_code == 400


class TestIngresar:
    def test_credenciales_validas_inician_sesion(self, cliente, conexion_falsa):
        from werkzeug.security import generate_password_hash
        conexion_falsa.programar({
            "id": 1, "nombre": "Laura", "email": "laura@test.com", "rol": "paciente",
            "estado": "activo", "password_hash": generate_password_hash("clave123"),
        })
        respuesta = cliente.post("/api/auth/ingresar", json={"email": "laura@test.com", "password": "clave123"})
        assert respuesta.status_code == 200
        cuerpo = respuesta.get_json()
        assert cuerpo["usuario"]["email"] == "laura@test.com"
        assert "csrf_token" in cuerpo

    def test_password_incorrecta_da_401(self, cliente, conexion_falsa):
        from werkzeug.security import generate_password_hash
        conexion_falsa.programar({
            "id": 1, "nombre": "Laura", "email": "laura@test.com", "rol": "paciente",
            "estado": "activo", "password_hash": generate_password_hash("clave123"),
        })
        respuesta = cliente.post("/api/auth/ingresar", json={"email": "laura@test.com", "password": "mala"})
        assert respuesta.status_code == 401

    def test_email_inexistente_da_401(self, cliente, conexion_falsa):
        conexion_falsa.programar()
        respuesta = cliente.post("/api/auth/ingresar", json={"email": "nadie@test.com", "password": "clave123"})
        assert respuesta.status_code == 401

    def test_cuenta_pendiente_da_403(self, cliente, conexion_falsa):
        from werkzeug.security import generate_password_hash
        conexion_falsa.programar({
            "id": 1, "nombre": "Dra", "email": "d@test.com", "rol": "profesional",
            "estado": "pendiente", "password_hash": generate_password_hash("clave123"),
        })
        respuesta = cliente.post("/api/auth/ingresar", json={"email": "d@test.com", "password": "clave123"})
        assert respuesta.status_code == 403

    def test_cuenta_rechazada_da_403(self, cliente, conexion_falsa):
        from werkzeug.security import generate_password_hash
        conexion_falsa.programar({
            "id": 1, "nombre": "X", "email": "x@test.com", "rol": "paciente",
            "estado": "rechazado", "password_hash": generate_password_hash("clave123"),
        })
        respuesta = cliente.post("/api/auth/ingresar", json={"email": "x@test.com", "password": "clave123"})
        assert respuesta.status_code == 403


class TestSalir:
    def test_salir_limpia_sesion(self, cliente):
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "t"
        respuesta = cliente.post("/api/auth/salir", headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 200
        with cliente.session_transaction() as sesion:
            assert "id_cuenta" not in sesion


class TestYo:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/auth/yo").status_code == 401

    def test_con_sesion_devuelve_usuario(self, cliente, auth_paciente):
        respuesta = cliente.get("/api/auth/yo")
        assert respuesta.status_code == 200
        assert respuesta.get_json()["usuario"]["nombre"] == "Laura Gómez"
