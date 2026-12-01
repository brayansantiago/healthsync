"""Pruebas unitarias de app.services.api_externa (prevención SSRF y cliente HTTP)."""
from unittest import mock

import pytest
import requests
from flask import Flask

from app.services import api_externa


@pytest.fixture()
def contexto_app():
    app = Flask(__name__)
    app.config.update(EXTERNAL_API_BASE_URL="http://mock-api:9000/openmhealth/v1", EXTERNAL_API_KEY="llave-123")
    with app.app_context():
        yield app


class TestUrlSegura:
    def test_construye_url_bajo_base(self, contexto_app):
        assert api_externa.url_segura("dataPoints") == "http://mock-api:9000/openmhealth/v1/dataPoints"

    def test_acepta_barra_inicial(self, contexto_app):
        assert api_externa.url_segura("/dataPoints").endswith("/dataPoints")

    def test_url_absoluta_rechazada(self, contexto_app):
        with pytest.raises(api_externa.ErrorApiExterna):
            api_externa.url_segura("http://evil.com/robar")

    def test_doble_barra_rechazada(self, contexto_app):
        with pytest.raises(api_externa.ErrorApiExterna):
            api_externa.url_segura("//evil.com")

    def test_traversal_rechazado(self, contexto_app):
        with pytest.raises(api_externa.ErrorApiExterna):
            api_externa.url_segura("../../admin")

    def test_ruta_vacia_rechazada(self, contexto_app):
        with pytest.raises(api_externa.ErrorApiExterna):
            api_externa.url_segura("")

    def test_base_sin_esquema_rechazada(self):
        app = Flask(__name__)
        app.config.update(EXTERNAL_API_BASE_URL="ftp://x", EXTERNAL_API_KEY="")
        with app.app_context():
            with pytest.raises(api_externa.ErrorApiExterna):
                api_externa.url_segura("dataPoints")


class TestEncabezados:
    def test_incluye_bearer_con_llave(self, contexto_app):
        assert api_externa._encabezados()["Authorization"] == "Bearer llave-123"

    def test_sin_llave_no_incluye_authorization(self):
        app = Flask(__name__)
        app.config.update(EXTERNAL_API_BASE_URL="http://x.test", EXTERNAL_API_KEY="")
        with app.app_context():
            assert "Authorization" not in api_externa._encabezados()


class TestGetRuta:
    def test_get_exitoso(self, contexto_app):
        with mock.patch("app.services.api_externa.requests.get") as get_falso:
            api_externa.get_ruta("dataPoints", params={"schema": "heart-rate"})
            args, kwargs = get_falso.call_args
            assert args[0] == "http://mock-api:9000/openmhealth/v1/dataPoints"
            assert kwargs["allow_redirects"] is False
            assert kwargs["headers"]["Authorization"] == "Bearer llave-123"

    def test_error_de_red_se_traduce_a_error_dominio(self, contexto_app):
        with mock.patch("app.services.api_externa.requests.get", side_effect=requests.ConnectionError()):
            with pytest.raises(api_externa.ErrorApiExterna):
                api_externa.get_ruta("dataPoints")


class TestPostRuta:
    def test_post_exitoso(self, contexto_app):
        with mock.patch("app.services.api_externa.requests.post") as post_falso:
            api_externa.post_ruta("dataPoints", {"a": 1})
            args, kwargs = post_falso.call_args
            assert args[0] == "http://mock-api:9000/openmhealth/v1/dataPoints"
            assert kwargs["json"] == {"a": 1}

    def test_error_de_red_se_traduce_a_error_dominio(self, contexto_app):
        with mock.patch("app.services.api_externa.requests.post", side_effect=requests.Timeout()):
            with pytest.raises(api_externa.ErrorApiExterna):
                api_externa.post_ruta("dataPoints", {})
