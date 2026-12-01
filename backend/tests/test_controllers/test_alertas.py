"""Pruebas unitarias de app.controllers.alertas (CRUD de alertas programadas)."""
from unittest import mock


class TestListarAlertas:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/alertas").status_code == 401

    def test_paciente_lista_sus_alertas(self, cliente, auth_paciente):
        with mock.patch("app.controllers.alertas.consultar") as consultar_falso:
            consultar_falso.return_value = [{
                "id": 5, "esquema": "heart-rate", "operador": "mayor_que", "umbral": 120,
                "activa": 1, "notificar_profesional": 1, "profesional_id": 3,
                "profesional_nombre": "Dra. Ana", "profesional_especialidad": "Cardiología",
                "creado_en": None,
            }]
            respuesta = cliente.get("/api/alertas")
            assert respuesta.status_code == 200
            alerta = respuesta.get_json()["alertas"][0]
            assert alerta["esquema"] == "heart-rate"
            assert alerta["activa"] is True
            assert alerta["profesional_nombre"] == "Dra. Ana"


class TestCrearAlerta:
    def test_crea_alerta_valida(self, cliente, auth_paciente):
        with mock.patch("app.controllers.alertas.ejecutar", return_value=7), \
             mock.patch("app.controllers.alertas.confirmar"):
            respuesta = cliente.post("/api/alertas", json={
                "esquema": "heart-rate", "operador": "mayor_que", "umbral": "120",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 201
            assert respuesta.get_json()["id"] == 7

    def test_esquema_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/alertas", json={
            "esquema": "temperatura", "operador": "mayor_que", "umbral": "40",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_operador_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/alertas", json={
            "esquema": "heart-rate", "operador": "igual", "umbral": "100",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_umbral_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/alertas", json={
            "esquema": "heart-rate", "operador": "mayor_que", "umbral": "abc",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_notificar_profesional_inexistente_da_404(self, cliente, auth_paciente):
        with mock.patch("app.controllers.alertas.consultar", return_value=None):
            respuesta = cliente.post("/api/alertas", json={
                "esquema": "heart-rate", "operador": "mayor_que", "umbral": "120",
                "notificar_profesional": True, "profesional_id": 99,
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 404

    def test_notificar_sin_profesional_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/alertas", json={
            "esquema": "heart-rate", "operador": "mayor_que", "umbral": "120",
            "notificar_profesional": True,
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400


class TestActualizarAlerta:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.patch("/api/alertas/1", json={"activa": False}).status_code == 401


class TestEliminarAlerta:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.delete("/api/alertas/1").status_code == 401


class TestHistorial:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/alertas/historial").status_code == 401
