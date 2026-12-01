"""Pruebas unitarias de app.services.seguridad (hash, política, CSRF, rate limit, roles)."""
import time
from unittest import mock

import pytest
from flask import Flask, session

from app.services import seguridad


class TestHashPassword:
    def test_hash_no_devuelve_texto_plano(self):
        resultado = seguridad.hash_password("Clave123")
        assert resultado != "Clave123"
        assert resultado.startswith("scrypt:")

    def test_verificacion_correcta(self):
        hash_generado = seguridad.hash_password("Clave123")
        assert seguridad.verificar_password(hash_generado, "Clave123") is True

    def test_verificacion_incorrecta(self):
        hash_generado = seguridad.hash_password("Clave123")
        assert seguridad.verificar_password(hash_generado, "OtraClave") is False

    def test_verificacion_con_valores_vacios(self):
        assert seguridad.verificar_password("", "algo") is False
        assert seguridad.verificar_password("scrypt:x", "") is False


class TestValidarPoliticaPassword:
    def test_valida(self):
        assert seguridad.validar_politica_password("abc12345") is None

    def test_corta_rechazada(self):
        assert seguridad.validar_politica_password("ab1") is not None

    def test_muy_larga_rechazada(self):
        assert seguridad.validar_politica_password("a" * 129) is not None

    def test_sin_numero_rechazada(self):
        assert seguridad.validar_politica_password("abcdefgh") is not None

    def test_sin_letra_rechazada(self):
        assert seguridad.validar_politica_password("12345678") is not None


class TestAsegurarCsrfToken:
    def test_genera_token_y_lo_persiste_en_sesion(self):
        app = Flask(__name__)
        app.secret_key = "prueba"
        with app.test_request_context():
            token1 = seguridad.asegurar_csrf_token()
            token2 = session["csrf_token"]
            assert token1 == token2
            assert len(token1) >= 32

    def test_reutiliza_token_existente(self):
        app = Flask(__name__)
        app.secret_key = "prueba"
        with app.test_request_context():
            session["csrf_token"] = "token-previo"
            assert seguridad.asegurar_csrf_token() == "token-previo"


class TestValidarCsrfPeticion:
    def _app(self):
        app = Flask(__name__)
        app.secret_key = "prueba"

        @app.post("/api/accion")
        def accion():
            seguridad.validar_csrf_peticion()
            return "ok"

        return app

    def test_get_no_exige_token(self):
        app = self._app()

        @app.get("/api/lectura")
        def lectura():
            seguridad.validar_csrf_peticion()
            return "ok"

        cliente = app.test_client()
        assert cliente.get("/api/lectura").status_code == 200

    def test_post_con_token_valido_pasa(self):
        app = self._app()
        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "token-secreto"
        respuesta = cliente.post("/api/accion", headers={"X-CSRF-Token": "token-secreto"})
        assert respuesta.status_code == 200

    def test_post_sin_token_rechazado(self):
        app = self._app()
        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "token-secreto"
        respuesta = cliente.post("/api/accion")
        assert respuesta.status_code == 403

    def test_post_con_token_distinto_rechazado(self):
        app = self._app()
        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "token-secreto"
        respuesta = cliente.post("/api/accion", headers={"X-CSRF-Token": "otro-token"})
        assert respuesta.status_code == 403

    def test_usuario_anonimo_no_exige_token(self):
        app = self._app()
        cliente = app.test_client()
        respuesta = cliente.post("/api/accion")
        assert respuesta.status_code == 200

    def test_rutas_internas_exentas(self):
        app = self._app()

        @app.post("/api/internal/tarea")
        def interna():
            seguridad.validar_csrf_peticion()
            return "ok"

        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "token-secreto"
        assert cliente.post("/api/internal/tarea").status_code == 200


class TestVerificarRateLimit:
    def setup_method(self):
        seguridad._VENTANAS_RL.clear()

    def test_permite_hasta_el_limite(self):
        for _ in range(3):
            assert seguridad.verificar_rate_limit("clave-a", max_intentos=3) is True

    def test_bloquea_al_exceder(self):
        for _ in range(3):
            seguridad.verificar_rate_limit("clave-b", max_intentos=3)
        assert seguridad.verificar_rate_limit("clave-b", max_intentos=3) is False

    def test_claves_independientes(self):
        for _ in range(3):
            seguridad.verificar_rate_limit("clave-c", max_intentos=3)
        assert seguridad.verificar_rate_limit("clave-d", max_intentos=3) is True

    def test_ventana_expirada_libera(self):
        with mock.patch("app.services.seguridad.time.monotonic", side_effect=[0, 0, 10_000]):
            seguridad.verificar_rate_limit("clave-e", max_intentos=1, ventana_segundos=5)
            seguridad.verificar_rate_limit("clave-e", max_intentos=1, ventana_segundos=5)
            assert seguridad.verificar_rate_limit("clave-e", max_intentos=1, ventana_segundos=5) is True


class TestIpCliente:
    def test_usa_x_real_ip_si_existe(self):
        app = Flask(__name__)
        with app.test_request_context(headers={"X-Real-IP": "10.0.0.5"}):
            assert seguridad.ip_cliente() == "10.0.0.5"

    def test_toma_primer_valor_de_lista(self):
        app = Flask(__name__)
        with app.test_request_context(headers={"X-Real-IP": "1.2.3.4, 5.6.7.8"}):
            assert seguridad.ip_cliente() == "1.2.3.4"


class TestDecoradores:
    def _app_con_rutas(self):
        app = Flask(__name__)
        app.secret_key = "prueba"

        @app.get("/protegida")
        @seguridad.login_requerido
        def protegida():
            return "ok"

        @app.get("/solo-admin")
        @seguridad.rol_requerido("admin")
        def solo_admin():
            return "ok"

        return app

    def test_login_requerido_sin_sesion_da_401(self):
        app = self._app_con_rutas()
        assert app.test_client().get("/protegida").status_code == 401

    def test_login_requerido_con_sesion_pasa(self):
        app = self._app_con_rutas()
        cliente = app.test_client()
        with mock.patch("app.services.seguridad.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 1, "estado": "activo", "rol": "paciente"}
            with cliente.session_transaction() as sesion:
                sesion["id_cuenta"] = 1
            assert cliente.get("/protegida").status_code == 200

    def test_rol_requerido_con_rol_insuficiente_da_403(self):
        app = self._app_con_rutas()
        cliente = app.test_client()
        with mock.patch("app.services.seguridad.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 1, "estado": "activo", "rol": "paciente"}
            with cliente.session_transaction() as sesion:
                sesion["id_cuenta"] = 1
            assert cliente.get("/solo-admin").status_code == 403

    def test_rol_requerido_con_rol_valido_pasa(self):
        app = self._app_con_rutas()
        cliente = app.test_client()
        with mock.patch("app.services.seguridad.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 9, "estado": "activo", "rol": "admin"}
            with cliente.session_transaction() as sesion:
                sesion["id_cuenta"] = 9
            assert cliente.get("/solo-admin").status_code == 200

    def test_usuario_inactivo_se_desloguea(self):
        app = self._app_con_rutas()
        cliente = app.test_client()
        with mock.patch("app.services.seguridad.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 1, "estado": "rechazado", "rol": "paciente"}
            with cliente.session_transaction() as sesion:
                sesion["id_cuenta"] = 1
            assert cliente.get("/protegida").status_code == 401
