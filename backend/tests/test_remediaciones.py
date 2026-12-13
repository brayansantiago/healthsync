"""Pruebas de verificación de remediaciones de seguridad (H01, H02, H05, H06, H07, H08)."""
import importlib.util
from pathlib import Path
from unittest import mock

import pytest
from werkzeug.security import generate_password_hash

from app import config, seed
from app.services import seguridad


class TestH01CsrfVerificacion:
    def test_rutas_mutantes_exigen_csrf(self, cliente, auth_paciente):
        assert cliente.post("/api/creditos/transferir", json={"destino_email": "x@y.test", "monto": 10}).status_code == 403
        assert cliente.post(
            "/api/creditos/transferir",
            json={"destino_email": "x@y.test", "monto": 10},
            headers={"X-CSRF-Token": "invalido"},
        ).status_code == 403
        assert cliente.post("/api/alertas", json={"esquema": "heart-rate"}).status_code == 403
        assert cliente.post("/api/auth/salir").status_code == 403

    def test_salir_con_csrf_valido_responde_200(self, cliente, auth_paciente):
        with mock.patch("app.controllers.auth.revocar_sesion") as revocar_mock:
            respuesta = cliente.post("/api/auth/salir", headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200
            revocar_mock.assert_called_once_with("sid-prueba", 1)


class TestH02SeedSinCredencialesFijas:
    def test_bloquea_seed_en_produccion_por_defecto(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.delenv("ALLOW_SEED", raising=False)
        with pytest.raises(SystemExit, match="deshabilitada en producción"):
            seed.main()

    @pytest.mark.parametrize("valor", ["", "corta123", "cambiar-por-clave-admin-robusta-12-chars"])
    def test_rechaza_secretos_ausentes_debiles_o_ejemplo(self, monkeypatch, valor):
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("SEED_PASSWORD", valor)
        monkeypatch.setenv("ADMIN_PASSWORD", "ClaveAdminMuySegura#2026")
        with pytest.raises(SystemExit, match="SEED_PASSWORD"):
            seed.main()

    def test_rechaza_admin_password_ausente(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("SEED_PASSWORD", "ClaveSeedMuySegura#2026")
        monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
        with pytest.raises(SystemExit, match="ADMIN_PASSWORD"):
            seed.main()


class TestH05TransporteYCookieSecure:
    def test_secure_cookie_activa_por_defecto_en_produccion(self, monkeypatch):
        monkeypatch.delenv("APP_ENV", raising=False)
        monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
        assert config.cargar_configuracion()["SESSION_COOKIE_SECURE"] is True

    def test_secure_cookie_desactivada_en_desarrollo_local(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
        assert config.cargar_configuracion()["SESSION_COOKIE_SECURE"] is False

    def test_hsts_solo_sobre_https(self, cliente):
        resp_http = cliente.get("/api/config")
        assert "Strict-Transport-Security" not in resp_http.headers

        resp_https = cliente.get("/api/config", headers={"X-Forwarded-Proto": "https"})
        assert "max-age=31536000" in resp_https.headers.get("Strict-Transport-Security", "")


class TestH06RevocacionSesionServidor:
    def test_ingresar_asigna_sid_y_salir_lo_revoca(self, cliente, conexion_falsa):
        seguridad._VENTANAS_RL.clear()
        conexion_falsa.programar({
            "id": 1,
            "nombre": "Laura",
            "email": "laura@test.com",
            "rol": "paciente",
            "estado": "activo",
            "password_hash": generate_password_hash("clave123"),
        })
        resp_login = cliente.post("/api/auth/ingresar", json={"email": "laura@test.com", "password": "clave123"})
        assert resp_login.status_code == 200
        csrf = resp_login.get_json()["csrf_token"]

        with cliente.session_transaction() as sesion:
            sid = sesion.get("sid")
            assert sid and len(sid) >= 32

        with mock.patch("app.controllers.auth.revocar_sesion") as revocar_mock:
            resp_logout = cliente.post("/api/auth/salir", headers={"X-CSRF-Token": csrf})
            assert resp_logout.status_code == 200
            revocar_mock.assert_called_once_with(sid, 1)

    def test_replay_de_cookie_revocada_devuelve_401(self, cliente):
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["sid"] = "sid-revocado-123"
            sesion["csrf_token"] = "t"

        with mock.patch("app.services.seguridad.sesion_esta_revocada", return_value=True) as mock_rev, \
             mock.patch("app.services.seguridad.consultar") as mock_consultar:
            resp = cliente.get("/api/auth/yo")
            assert resp.status_code == 401
            mock_rev.assert_called_once_with("sid-revocado-123")
            mock_consultar.assert_not_called()

    def test_sesion_sin_sid_rechazada_con_401(self, cliente):
        with cliente.session_transaction() as sesion:
            sesion["id_cuenta"] = 1
            sesion["csrf_token"] = "t"
        assert cliente.get("/api/auth/yo").status_code == 401


class TestH07RateLimitCompartidoEIp:
    def test_rate_limit_db_persiste_con_autocommit_y_bloquea(self, app):
        app.config["RATE_LIMIT_BACKEND"] = "db"

        class _CursorConteo:
            def __init__(self, conteo):
                self._conteo = conteo
                self.consultas = []

            def execute(self, sql, params=None):
                self.consultas.append((sql, params))

            def fetchone(self):
                return (self._conteo,)

            def close(self):
                pass

        class _ConnFalsa:
            def __init__(self, conteo):
                self.cursor_obj = _CursorConteo(conteo)
                self.cerrada = False

            def cursor(self):
                return self.cursor_obj

            def close(self):
                self.cerrada = True

        conn_ok = _ConnFalsa(conteo=2)
        with app.app_context(), mock.patch("app.services.seguridad.db.mysql.connector.connect", return_value=conn_ok) as conn_mock:
            assert seguridad.verificar_rate_limit("login:1.2.3.4:a@b.test", max_intentos=3, ventana_segundos=300) is True
            assert conn_mock.call_args.kwargs["autocommit"] is True
            assert any("INSERT INTO rate_limit_intentos" in sql for sql, _ in conn_ok.cursor_obj.consultas)
            assert conn_ok.cerrada is True

        conn_bloqueada = _ConnFalsa(conteo=3)
        with app.app_context(), mock.patch("app.services.seguridad.db.mysql.connector.connect", return_value=conn_bloqueada):
            assert seguridad.verificar_rate_limit("login:1.2.3.4:a@b.test", max_intentos=3, ventana_segundos=300) is False
            assert not any("INSERT INTO rate_limit_intentos" in sql for sql, _ in conn_bloqueada.cursor_obj.consultas)

    def test_limite_por_ip_frena_password_spraying(self, cliente, conexion_falsa):
        seguridad._VENTANAS_RL.clear()
        for idx in range(30):
            conexion_falsa.programar()
            resp = cliente.post(
                "/api/auth/ingresar",
                json={"email": f"user{idx}@test.com", "password": "incorrecta"},
                headers={"X-Real-IP": "198.51.100.10"},
            )
            assert resp.status_code == 401

        resp_bloqueada = cliente.post(
            "/api/auth/ingresar",
            json={"email": "otra@test.com", "password": "incorrecta"},
            headers={"X-Real-IP": "198.51.100.10"},
        )
        assert resp_bloqueada.status_code == 429


class TestH08MockApiBearer:
    def _cargar_mock_api(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "development")
        ruta = Path(__file__).resolve().parents[2] / "mock-api" / "app.py"
        spec = importlib.util.spec_from_file_location("mock_api_app_test", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo.app.test_client()

    def test_rechaza_token_arbitrario_y_acepta_secreto_valido(self, monkeypatch):
        cliente_mock = self._cargar_mock_api(monkeypatch)
        monkeypatch.setenv("EXTERNAL_API_KEY", "secreto-real-openmhealth")

        assert cliente_mock.get("/openmhealth/v1/dataPoints?schema=heart-rate&usuario=u1").status_code == 401
        assert cliente_mock.get(
            "/openmhealth/v1/dataPoints?schema=heart-rate&usuario=u1",
            headers={"Authorization": "Bearer cualquier-cosa"},
        ).status_code == 401

        resp_ok = cliente_mock.get(
            "/openmhealth/v1/dataPoints?schema=heart-rate&usuario=u1",
            headers={"Authorization": "Bearer secreto-real-openmhealth"},
        )
        assert resp_ok.status_code == 200

    def test_bloquea_en_produccion(self, monkeypatch):
        cliente_mock = self._cargar_mock_api(monkeypatch)
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("EXTERNAL_API_KEY", "secreto-real-openmhealth")
        resp = cliente_mock.get(
            "/openmhealth/v1/dataPoints?schema=heart-rate&usuario=u1",
            headers={"Authorization": "Bearer secreto-real-openmhealth"},
        )
        assert resp.status_code == 403
