"""Pruebas unitarias de app.controllers.creditos (consulta de saldo y transferencias)."""
from decimal import Decimal
from unittest import mock


class TestVerCreditos:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/creditos").status_code == 401

    def test_devuelve_saldo_y_movimientos(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso:
            consultar_falso.return_value = [{
                "id": 10, "origen_id": 1, "destino_id": 2, "monto": Decimal("50.00"),
                "tipo": "transferencia", "concepto": "pago", "creado_en": None,
                "origen_nombre": "Laura", "origen_email": "laura@test",
                "destino_nombre": "Carlos", "destino_email": "carlos@test",
            }]
            respuesta = cliente.get("/api/creditos")
            assert respuesta.status_code == 200
            cuerpo = respuesta.get_json()
            assert cuerpo["saldo_creditos"] == 500.0
            assert cuerpo["movimientos"][0]["direccion"] == "salida"
            assert cuerpo["movimientos"][0]["contraparte_nombre"] == "Carlos"


class TestTransferirCreditos:
    def test_transferencia_exitosa(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso, \
             mock.patch("app.controllers.creditos.ejecutar", return_value=55), \
             mock.patch("app.controllers.creditos.confirmar"), \
             mock.patch("app.controllers.creditos.correo.enviar", return_value=True):
            # 1) buscar destino; 2) bloquear cuentas
            consultar_falso.side_effect = [
                {"id": 2},
                [
                    {"id": 1, "nombre": "Laura", "email": "laura@test", "estado": "activo", "saldo_creditos": Decimal("500.00")},
                    {"id": 2, "nombre": "Carlos", "email": "carlos@test", "estado": "activo", "saldo_creditos": Decimal("50.00")},
                ],
                {"retenido": Decimal("0.00")},
            ]
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "carlos@test", "monto": "50.00", "concepto": "consulta",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 201
            cuerpo = respuesta.get_json()
            assert cuerpo["monto"] == 50.0
            assert cuerpo["saldo_restante"] == 450.0

    def test_email_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/creditos/transferir", json={
            "email_destino": "sin-arroba", "monto": "10",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_monto_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/creditos/transferir", json={
            "email_destino": "c@test", "monto": "abc",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_destino_inexistente_da_404(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar", return_value=None):
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "nadie@test", "monto": "10",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 404

    def test_transferencia_a_si_mismo_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 1}
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "paciente1@healthsync.test", "monto": "10",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400

    def test_saldo_insuficiente_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso, \
             mock.patch("app.controllers.creditos.revertir"):
            consultar_falso.side_effect = [
                {"id": 2},
                [
                    {"id": 1, "nombre": "Laura", "email": "laura@test", "estado": "activo", "saldo_creditos": Decimal("5.00")},
                    {"id": 2, "nombre": "Carlos", "email": "carlos@test", "estado": "activo", "saldo_creditos": Decimal("50.00")},
                ],
                {"retenido": Decimal("0.00")},
            ]
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "carlos@test", "monto": "50",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400
            assert "Saldo insuficiente" in respuesta.get_json()["error"]

    def test_cuenta_inactiva_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso, \
             mock.patch("app.controllers.creditos.revertir"):
            consultar_falso.side_effect = [
                {"id": 2},
                [
                    {"id": 1, "nombre": "Laura", "email": "laura@test", "estado": "activo", "saldo_creditos": Decimal("500.00")},
                    {"id": 2, "nombre": "Carlos", "email": "carlos@test", "estado": "rechazado", "saldo_creditos": Decimal("50.00")},
                ],
            ]
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "carlos@test", "monto": "10",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400


class TestCreditosRetenidos:
    """Lo cobrado por consultas agendadas no se puede transferir (garantiza el reembolso)."""

    def test_no_puede_transferir_creditos_retenidos(self, cliente, auth_paciente):
        with mock.patch("app.controllers.creditos.consultar") as consultar_falso, \
             mock.patch("app.controllers.creditos.ejecutar") as ejecutar_falso, \
             mock.patch("app.controllers.creditos.revertir"):
            consultar_falso.side_effect = [
                {"id": 2},
                [
                    {"id": 1, "nombre": "Ana", "email": "ana@test", "estado": "activo", "saldo_creditos": Decimal("160.00")},
                    {"id": 2, "nombre": "Carlos", "email": "carlos@test", "estado": "activo", "saldo_creditos": Decimal("0.00")},
                ],
                {"retenido": Decimal("60.00")},
            ]
            respuesta = cliente.post("/api/creditos/transferir", json={
                "email_destino": "carlos@test", "monto": "150",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400
            assert "100.00" in respuesta.get_json()["error"]
            ejecutar_falso.assert_not_called()
