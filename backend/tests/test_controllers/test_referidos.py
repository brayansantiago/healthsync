"""Pruebas unitarias de app.controllers.referidos (resumen y canje de puntos)."""
from unittest import mock


class TestResumenReferidos:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/referidos").status_code == 401

    def test_devuelve_resumen(self, cliente, auth_paciente):
        with mock.patch("app.controllers.referidos.consultar") as consultar_falso:
            consultar_falso.side_effect = [[], []]  # referidos, canjes
            respuesta = cliente.get("/api/referidos")
            assert respuesta.status_code == 200
            cuerpo = respuesta.get_json()
            assert cuerpo["codigo_referido"] == "HS-ABC12345"
            assert cuerpo["puntos_referido"] == 200
            assert cuerpo["puntos_por_referido"] == 100
            assert cuerpo["referidos"] == []
            assert cuerpo["canjes"] == []


class TestCanjearPuntos:
    def test_canje_exitoso(self, cliente, auth_paciente):
        with mock.patch("app.controllers.referidos.consultar") as consultar_falso, \
             mock.patch("app.controllers.referidos.ejecutar"), \
             mock.patch("app.controllers.referidos.confirmar"):
            consultar_falso.return_value = {"puntos_referido": 600, "premium_hasta": None}
            respuesta = cliente.post("/api/referidos/canjear", json={"meses": 2}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200
            cuerpo = respuesta.get_json()
            assert cuerpo["puntos_restantes"] == 200  # 600 puntos - 400 usados
            assert "premium_hasta" in cuerpo

    def test_puntos_insuficientes_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.referidos.consultar") as consultar_falso, \
             mock.patch("app.controllers.referidos.revertir"):
            consultar_falso.return_value = {"puntos_referido": 100, "premium_hasta": None}
            respuesta = cliente.post("/api/referidos/canjear", json={"meses": 2}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400
            assert "Puntos insuficientes" in respuesta.get_json()["error"]

    def test_meses_fuera_de_rango_da_400(self, cliente, auth_paciente):
        assert cliente.post("/api/referidos/canjear", json={"meses": 0}, headers={"X-CSRF-Token": "t"}).status_code == 400
        assert cliente.post("/api/referidos/canjear", json={"meses": 13}, headers={"X-CSRF-Token": "t"}).status_code == 400

    def test_meses_no_entero_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/referidos/canjear", json={"meses": "abc"}, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_sin_sesion_da_401(self, cliente):
        assert cliente.post("/api/referidos/canjear", json={"meses": 1}).status_code == 401
