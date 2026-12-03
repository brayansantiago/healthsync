"""Pruebas unitarias de app.controllers.consultas (agenda, cobro, consentimiento)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest import mock


def _futuro():
    return (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S")


class TestListarConsultas:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/consultas").status_code == 401

    def test_paciente_lista_consultas(self, cliente, auth_paciente):
        with mock.patch("app.controllers.consultas.consultar") as consultar_falso:
            consultar_falso.return_value = [{
                "id": 8, "paciente_id": 1, "profesional_id": 3, "fecha_hora": None,
                "motivo": "Dolor de pecho", "estado": "agendada", "costo_creditos": Decimal("60.00"),
                "consentimiento_wearable": 1, "creado_en": None,
            }]
            respuesta = cliente.get("/api/consultas")
            assert respuesta.status_code == 200
            consulta = respuesta.get_json()["consultas"][0]
            assert consulta["estado"] == "agendada"
            assert consulta["costo_creditos"] == 60.0


class TestAgendarConsulta:
    def test_agenda_y_cobra(self, cliente, auth_paciente):
        with mock.patch("app.controllers.consultas.consultar") as consultar_falso, \
             mock.patch("app.controllers.consultas.ejecutar", return_value=30) as ejecutar_falso, \
             mock.patch("app.controllers.consultas.confirmar"), \
             mock.patch("app.controllers.consultas.correo.enviar", return_value=True):
            consultar_falso.return_value = [
                {"id": 1, "nombre": "Laura", "email": "laura@test", "rol": "paciente", "estado": "activo", "saldo_creditos": Decimal("500.00")},
                {"id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "activo", "saldo_creditos": Decimal("100.00"), "tarifa_consulta": Decimal("60.00")},
            ]
            respuesta = cliente.post("/api/consultas", json={
                "profesional_id": 3, "fecha_hora": _futuro(), "motivo": "Chequeo cardíaco anual",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 201
            cuerpo = respuesta.get_json()
            assert cuerpo["costo_creditos"] == 60.0
            assert cuerpo["saldo_restante"] == 440.0
            # 4 escrituras: 2 updates de saldo, insert consulta, insert transferencia
            assert ejecutar_falso.call_count == 4

    def test_profesional_invalido_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/consultas", json={
            "profesional_id": "x", "fecha_hora": _futuro(), "motivo": "chequeo",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_agendar_consigo_mismo_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/consultas", json={
            "profesional_id": 1, "fecha_hora": _futuro(), "motivo": "chequeo",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_fecha_pasada_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/consultas", json={
            "profesional_id": 3, "fecha_hora": "2020-01-01T10:00:00", "motivo": "chequeo",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_motivo_corto_da_400(self, cliente, auth_paciente):
        respuesta = cliente.post("/api/consultas", json={
            "profesional_id": 3, "fecha_hora": _futuro(), "motivo": "abc",
        }, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_profesional_no_disponible_da_404(self, cliente, auth_paciente):
        with mock.patch("app.controllers.consultas.consultar") as consultar_falso, \
             mock.patch("app.controllers.consultas.revertir"):
            consultar_falso.return_value = [
                {"id": 1, "nombre": "Laura", "email": "l", "rol": "paciente", "estado": "activo", "saldo_creditos": Decimal("500.00")},
            ]
            respuesta = cliente.post("/api/consultas", json={
                "profesional_id": 99, "fecha_hora": _futuro(), "motivo": "chequeo",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 404

    def test_saldo_insuficiente_da_400(self, cliente, auth_paciente):
        with mock.patch("app.controllers.consultas.consultar") as consultar_falso, \
             mock.patch("app.controllers.consultas.revertir"):
            consultar_falso.return_value = [
                {"id": 1, "nombre": "Laura", "email": "l", "rol": "paciente", "estado": "activo", "saldo_creditos": Decimal("10.00")},
                {"id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "activo", "tarifa_consulta": Decimal("60.00")},
            ]
            respuesta = cliente.post("/api/consultas", json={
                "profesional_id": 3, "fecha_hora": _futuro(), "motivo": "chequeo",
            }, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 400
            assert "Saldo insuficiente" in respuesta.get_json()["error"]


class TestConsentimiento:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.patch("/api/consultas/1/consentimiento", json={"autorizar": True}).status_code == 401


class TestAtender:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.patch("/api/consultas/1/atender", json={}).status_code == 401


class TestCancelar:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.post("/api/consultas/1/cancelar", json={}).status_code == 401

    def _consulta(self, horas):
        ahora = datetime.now(timezone.utc).replace(tzinfo=None)
        return {
            "id": 9, "paciente_id": 1, "profesional_id": 2, "estado": "agendada",
            "costo_creditos": Decimal("60.00"), "fecha_hora": ahora + timedelta(hours=horas),
        }

    def test_no_cancela_consulta_cuya_hora_ya_paso(self, cliente, auth_paciente):
        with mock.patch("app.controllers.consultas.consultar", return_value=self._consulta(-2)), \
             mock.patch("app.controllers.consultas.ejecutar") as ejecutar_falso, \
             mock.patch("app.controllers.consultas.revertir"):
            respuesta = cliente.post("/api/consultas/9/cancelar", json={}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 409
            assert "ya pasó" in respuesta.get_json()["error"]
            ejecutar_falso.assert_not_called()

    def test_cancela_y_reembolsa_consulta_futura(self, cliente, auth_paciente):
        cuentas = [
            {"id": 1, "nombre": "Laura", "email": "laura@test", "saldo_creditos": Decimal("440.00")},
            {"id": 2, "nombre": "Ana", "email": "ana@test", "saldo_creditos": Decimal("160.00")},
        ]
        with mock.patch("app.controllers.consultas.consultar", side_effect=[self._consulta(24), cuentas]), \
             mock.patch("app.controllers.consultas.ejecutar") as ejecutar_falso, \
             mock.patch("app.controllers.consultas.confirmar"), \
             mock.patch("app.controllers.consultas.correo.enviar", return_value=True):
            respuesta = cliente.post("/api/consultas/9/cancelar", json={}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200
            assert ejecutar_falso.call_count == 4
