"""Pruebas unitarias de app.config (carga desde variables de entorno)."""
from datetime import timedelta

import pytest

from app import config


class TestCargarCaso:
    def test_caso_por_defecto_es_healthsync(self, monkeypatch):
        monkeypatch.delenv("CASO", raising=False)
        caso = config.cargar_caso()
        assert caso["clave"] == "healthsync"
        assert set(caso["roles"]) == {"paciente", "profesional", "admin"}

    def test_caso_desconocido_rechazado(self, monkeypatch):
        monkeypatch.setenv("CASO", "otro")
        with pytest.raises(ValueError):
            config.cargar_caso()

    def test_devuelve_copia_profunda(self, monkeypatch):
        monkeypatch.delenv("CASO", raising=False)
        caso1 = config.cargar_caso()
        caso1["roles"]["paciente"]["etiqueta"] = "modificado"
        assert config.cargar_caso()["roles"]["paciente"]["etiqueta"] == "Paciente"


class TestParametrosDb:
    def test_valores_por_defecto(self, monkeypatch):
        for variable in ("DB_USER", "MYSQL_USER", "DB_PASSWORD", "MYSQL_PASSWORD", "DB_HOST", "DB_PORT", "MYSQL_DATABASE"):
            monkeypatch.delenv(variable, raising=False)
        parametros = config.parametros_db()
        assert parametros["user"] == "healthsync_app"
        assert parametros["host"] == "db"
        assert parametros["port"] == 3306
        assert parametros["database"] == "app"

    def test_usuario_root_usa_password_root(self, monkeypatch):
        monkeypatch.setenv("DB_USER", "root")
        monkeypatch.setenv("MYSQL_ROOT_PASSWORD", "clave-root")
        assert config.parametros_db()["password"] == "clave-root"

    def test_usuario_aplicacion_usa_su_password(self, monkeypatch):
        monkeypatch.setenv("DB_USER", "healthsync_app")
        monkeypatch.setenv("DB_PASSWORD", "clave-app")
        assert config.parametros_db()["password"] == "clave-app"


class TestCargarConfiguracion:
    def test_valores_por_defecto(self, monkeypatch):
        for variable in ("SECRET_KEY", "SMTP_HOST", "SMTP_PORT", "EXTERNAL_API_BASE_URL", "EXTERNAL_API_KEY", "UPLOAD_DIR", "CORS_ALLOWED_ORIGINS"):
            monkeypatch.delenv(variable, raising=False)
        valores = config.cargar_configuracion()
        assert valores["SESSION_COOKIE_HTTPONLY"] is True
        assert valores["SESSION_COOKIE_SAMESITE"] == "Lax"
        assert valores["PERMANENT_SESSION_LIFETIME"] == timedelta(hours=8)
        assert valores["MAX_CONTENT_LENGTH"] == 5 * 1024 * 1024
        assert valores["PUNTOS_POR_REFERIDO"] == 100
        assert valores["SMTP_PORT"] == 1025

    def test_upload_dir_se_resuelve(self, monkeypatch, tmp_path):
        monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "datos"))
        valores = config.cargar_configuracion()
        assert valores["UPLOAD_DIR"] == (tmp_path / "datos").resolve()

    def test_cors_se_parsea_de_lista(self, monkeypatch):
        monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://a.test, http://b.test")
        assert config.cargar_configuracion()["CORS_ALLOWED_ORIGINS"] == {"http://a.test", "http://b.test"}

    def test_url_externa_por_defecto_del_caso(self, monkeypatch):
        monkeypatch.delenv("EXTERNAL_API_BASE_URL", raising=False)
        valores = config.cargar_configuracion()
        assert valores["EXTERNAL_API_BASE_URL"] == "http://mock-api:9000/openmhealth/v1"


class TestSecretKey:
    """La app nunca debe arrancar con una SECRET_KEY conocida (permitiría falsificar sesiones)."""

    @pytest.mark.parametrize("valor", ["", "corta", "cambiar-por-clave-aleatoria-de-al-menos-32-caracteres-hex"])
    def test_genera_clave_aleatoria_si_es_debil_o_de_ejemplo(self, monkeypatch, valor):
        monkeypatch.setenv("SECRET_KEY", valor)
        primera = config.cargar_configuracion()["SECRET_KEY"]
        segunda = config.cargar_configuracion()["SECRET_KEY"]
        assert primera != valor and len(primera) == 64
        assert primera != segunda

    def test_respeta_clave_robusta(self, monkeypatch):
        clave = "a3f9" * 16
        monkeypatch.setenv("SECRET_KEY", clave)
        assert config.cargar_configuracion()["SECRET_KEY"] == clave
