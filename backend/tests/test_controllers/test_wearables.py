"""Pruebas unitarias de app.controllers.wearables (dispositivos y sincronización)."""
from unittest import mock


class TestListarDispositivos:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/wearables/dispositivos").status_code == 401

    def test_paciente_lista_dispositivos(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.consultar") as consultar_falso:
            consultar_falso.return_value = [{
                "id": 4, "nombre_dispositivo": "Pulsera X", "fabricante": "FitCo",
                "identificador_externo": "ABC-123", "activo": 1,
                "ultima_sincronizacion": None, "creado_en": None,
            }]
            respuesta = cliente.get("/api/wearables/dispositivos")
            assert respuesta.status_code == 200
            dispositivo = respuesta.get_json()["dispositivos"][0]
            assert dispositivo["nombre_dispositivo"] == "Pulsera X"
            assert dispositivo["activo"] is True


class TestVincularDispositivo:
    def test_vincula_dispositivo_nuevo(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.consultar", return_value=None), \
             mock.patch("app.controllers.wearables.ejecutar", return_value=12), \
             mock.patch("app.controllers.wearables.confirmar"):
            respuesta = cliente.post("/api/wearables/dispositivos", json={
                "nombre_dispositivo": "Pulsera X", "fabricante": "FitCo", "identificador_externo": "ID-123",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 201
            assert respuesta.get_json()["id"] == 12

    def test_dispositivo_ya_vinculado_da_409(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 4, "activo": 1}
            respuesta = cliente.post("/api/wearables/dispositivos", json={
                "nombre_dispositivo": "Pulsera X", "fabricante": "FitCo", "identificador_externo": "ABC",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 409

    def test_dispositivo_inactivo_se_revincula(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.consultar") as consultar_falso, \
             mock.patch("app.controllers.wearables.ejecutar"), \
             mock.patch("app.controllers.wearables.confirmar"):
            consultar_falso.return_value = {"id": 4, "activo": 0}
            respuesta = cliente.post("/api/wearables/dispositivos", json={
                "nombre_dispositivo": "Pulsera X", "fabricante": "FitCo", "identificador_externo": "ABC",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200
            assert "revinculado" in respuesta.get_json()["mensaje"]

    def test_campos_cortos_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/wearables/dispositivos", json={
            "nombre_dispositivo": "x", "fabricante": "F", "identificador_externo": "1",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400


class TestDesvincularDispositivo:
    def test_desvincula_dispositivo_propio(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.ejecutar_con_conteo", return_value=(4, 1)), \
             mock.patch("app.controllers.wearables.confirmar"):
            respuesta = cliente.delete("/api/wearables/dispositivos/4", headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200

    def test_dispositivo_inexistente_da_404(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.ejecutar_con_conteo", return_value=(0, 0)):
            assert cliente.delete("/api/wearables/dispositivos/99", headers={"X-CSRF-Token": "t"}).status_code == 404


class TestSincronizar:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.post("/api/wearables/sincronizar", json={}).status_code == 401

    def test_dias_invalidos_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/wearables/sincronizar", json={"dias": 99}, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_sin_dispositivos_activos_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.wearables.consultar", return_value=[]):
            respuesta = cliente.post("/api/wearables/sincronizar", json={}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400
