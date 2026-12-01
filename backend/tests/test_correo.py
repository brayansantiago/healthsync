"""Pruebas unitarias de app.services.correo (sanitización y envío SMTP mockeado)."""
from unittest import mock

import pytest
from flask import Flask

from app.services import correo


@pytest.fixture()
def contexto_app():
    app = Flask(__name__)
    app.config.update(SMTP_HOST="smtp-prueba.test", SMTP_PORT=1025, MAIL_FROM="no-responder@healthsync.test")
    with app.app_context():
        yield app


class TestSanitizarCabecera:
    def test_elimina_saltos_de_linea(self):
        assert correo._sanitizar_cabecera("asunto\nBcc: victima@test") == "asunto Bcc: victima@test"

    def test_elimina_retornos_de_carro(self):
        assert correo._sanitizar_cabecera("asunto\r\ninyeccion") == "asunto  inyeccion"

    def test_elimina_espacios_extremos(self):
        assert correo._sanitizar_cabecera("  texto  ") == "texto"


class TestEnviar:
    def test_envio_exitoso_devuelve_true(self, contexto_app):
        with mock.patch("app.services.correo.smtplib.SMTP") as smtp_falso:
            assert correo.enviar("destino@test", "Asunto", "Cuerpo") is True
            smtp_falso.assert_called_once_with("smtp-prueba.test", 1025, timeout=5)
            smtp_falso.return_value.__enter__.return_value.send_message.assert_called_once()

    def test_fallo_smtp_devuelve_false_sin_explotar(self, contexto_app):
        with mock.patch("app.services.correo.smtplib.SMTP", side_effect=OSError("sin conexión")):
            assert correo.enviar("destino@test", "Asunto", "Cuerpo") is False

    def test_mensaje_lleva_destinatario_y_asunto_sanitizados(self, contexto_app):
        capturado = {}

        def capturar(mensaje):
            capturado["to"] = mensaje["To"]
            capturado["subject"] = mensaje["Subject"]
            capturado["from"] = mensaje["From"]

        with mock.patch("app.services.correo.smtplib.SMTP") as smtp_falso:
            smtp_falso.return_value.__enter__.return_value.send_message.side_effect = capturar
            correo.enviar("destino@test\nBcc: x@test", "Asunto\nmalo", "Cuerpo")

        assert "\n" not in capturado["to"]
        assert "\n" not in capturado["subject"]
        assert capturado["from"] == "no-responder@healthsync.test"
