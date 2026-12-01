"""Pruebas unitarias de app.controllers.internas (API interna de los workers C++)."""
from unittest import mock

import pytest


@pytest.fixture()
def _token(app):
    app.config.update(WORKER_TOKEN="token-interno-secreto")
    return "token-interno-secreto"


class TestVerificarToken:
    def test_sin_token_da_401(self, cliente, _token):
        assert cliente.get("/api/internal/profesionales/pendientes-validables").status_code == 401

    def test_token_incorrecto_da_401(self, cliente, _token):
        assert cliente.get(
            "/api/internal/profesionales/pendientes-validables",
            headers={"X-Internal-Token": "malo"},
        ).status_code == 401

    def test_token_correcto_pasa(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar", return_value=[]):
            respuesta = cliente.get(
                "/api/internal/profesionales/pendientes-validables",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            assert respuesta.status_code == 200

    def test_token_vacio_en_config_bloquea_todo(self, cliente, app):
        app.config.update(WORKER_TOKEN="")
        assert cliente.get(
            "/api/internal/profesionales/pendientes-validables",
            headers={"X-Internal-Token": ""},
        ).status_code == 401


class TestPendientesValidables:
    def test_devuelve_ids_con_documentacion_completa(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar") as consultar_falso, \
             mock.patch("app.controllers.internas.ruta_tarjeta_segura") as ruta_falsa:
            consultar_falso.return_value = [
                {"id": 3, "fecha_nacimiento": "1984-01-01", "especialidad": "Cardio", "tarjeta_profesional_archivo": "a.png"},
                {"id": 4, "fecha_nacimiento": None, "especialidad": "Cardio", "tarjeta_profesional_archivo": "b.png"},
            ]
            ruta_falsa.side_effect = [object(), None]  # 3 completa, 4 incompleta
            respuesta = cliente.get(
                "/api/internal/profesionales/pendientes-validables",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            assert respuesta.status_code == 200
            assert respuesta.data == b"3\n"

    def test_sin_pendientes_devuelve_cuerpo_vacio(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar", return_value=[]):
            respuesta = cliente.get(
                "/api/internal/profesionales/pendientes-validables",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            assert respuesta.data == b""


class TestAprobarProfesionalAutomatico:
    def test_aprueba_con_documentacion_completa(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar") as consultar_falso, \
             mock.patch("app.controllers.internas.ruta_tarjeta_segura", return_value=object()), \
             mock.patch("app.controllers.internas.ejecutar"), \
             mock.patch("app.controllers.internas.acreditar_referido_si_aplica", return_value=False), \
             mock.patch("app.controllers.internas.confirmar"), \
             mock.patch("app.controllers.internas.correo.enviar", return_value=True):
            consultar_falso.return_value = {
                "id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional",
                "estado": "pendiente", "fecha_nacimiento": "1984-01-01",
                "especialidad": "Cardio", "tarjeta_profesional_archivo": "a.png",
            }
            respuesta = cliente.post(
                "/api/internal/profesionales/3/aprobar",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            assert respuesta.status_code == 200
            assert respuesta.get_json()["aprobado"] is True

    def test_no_pendiente_devuelve_motivo(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar") as consultar_falso, \
             mock.patch("app.controllers.internas.revertir"):
            consultar_falso.return_value = {"id": 3, "rol": "profesional", "estado": "activo"}
            respuesta = cliente.post(
                "/api/internal/profesionales/3/aprobar",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            cuerpo = respuesta.get_json()
            assert cuerpo["aprobado"] is False
            assert cuerpo["motivo"] == "no_pendiente"

    def test_documentacion_incompleta_no_aprueba(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar") as consultar_falso, \
             mock.patch("app.controllers.internas.ruta_tarjeta_segura", return_value=None), \
             mock.patch("app.controllers.internas.revertir"):
            consultar_falso.return_value = {
                "id": 3, "nombre": "Ana", "email": "ana@test", "rol": "profesional",
                "estado": "pendiente", "fecha_nacimiento": None, "especialidad": "Cardio",
                "tarjeta_profesional_archivo": None,
            }
            respuesta = cliente.post(
                "/api/internal/profesionales/3/aprobar",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            cuerpo = respuesta.get_json()
            assert cuerpo["aprobado"] is False
            assert cuerpo["motivo"] == "documentacion_incompleta"


class TestEvaluarAlertas:
    def test_token_requerido(self, cliente, _token):
        assert cliente.post("/api/internal/alertas/evaluar").status_code == 401

    def test_evaluacion_sin_alertas(self, cliente, _token):
        with mock.patch("app.controllers.internas.consultar", return_value=[]):
            respuesta = cliente.post(
                "/api/internal/alertas/evaluar",
                headers={"X-Internal-Token": "token-interno-secreto"},
            )
            assert respuesta.status_code == 200
