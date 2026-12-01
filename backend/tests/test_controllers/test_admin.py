"""Pruebas unitarias de app.controllers.admin (solicitudes de profesionales)."""
from unittest import mock


class TestListarSolicitudes:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/admin/solicitudes").status_code == 401

    def test_rol_no_admin_da_403(self, cliente, auth_paciente):
        assert cliente.get("/api/admin/solicitudes").status_code == 403

    def test_admin_lista_pendientes(self, cliente, auth_admin):
        with mock.patch("app.controllers.admin.consultar") as consultar_falso, \
             mock.patch("app.controllers.admin.ruta_tarjeta_segura", return_value=None):
            consultar_falso.return_value = [{
                "id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "pendiente",
                "fecha_nacimiento": None, "especialidad": "Neurología", "tarjeta_profesional_archivo": None,
            }]
            respuesta = cliente.get("/api/admin/solicitudes")
            assert respuesta.status_code == 200
            solicitudes = respuesta.get_json()["solicitudes"]
            assert solicitudes[0]["documentacion_completa"] is False

    def test_filtro_invalido_da_400(self, cliente, auth_admin):
        assert cliente.get("/api/admin/solicitudes?estado=raro").status_code == 400


class TestAprobarSolicitud:
    def test_aprueba_profesional_pendiente(self, cliente, auth_admin):
        with mock.patch("app.controllers.admin.consultar") as consultar_falso, \
             mock.patch("app.controllers.admin.ejecutar"), \
             mock.patch("app.controllers.admin.acreditar_referido_si_aplica", return_value=False), \
             mock.patch("app.controllers.admin.confirmar"), \
             mock.patch("app.controllers.admin.correo.enviar", return_value=True):
            consultar_falso.return_value = {"id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "pendiente"}
            respuesta = cliente.post("/api/admin/solicitudes/3/aprobar", headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200
            assert respuesta.get_json()["estado"] == "activo"

    def test_solicitud_inexistente_da_404(self, cliente, auth_admin):
        with mock.patch("app.controllers.admin.consultar", return_value=None):
            assert cliente.post("/api/admin/solicitudes/99/aprobar", headers={"X-CSRF-Token": "t"}).status_code == 404

    def test_solicitud_no_pendiente_da_409(self, cliente, auth_admin):
        with mock.patch("app.controllers.admin.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "activo"}
            assert cliente.post("/api/admin/solicitudes/3/aprobar", headers={"X-CSRF-Token": "t"}).status_code == 409


class TestRechazarSolicitud:
    def test_rechaza_con_motivo(self, cliente, auth_admin):
        with mock.patch("app.controllers.admin.consultar") as consultar_falso, \
             mock.patch("app.controllers.admin.ejecutar"), \
             mock.patch("app.controllers.admin.confirmar"), \
             mock.patch("app.controllers.admin.correo.enviar", return_value=True):
            consultar_falso.return_value = {"id": 3, "nombre": "Dra. Ana", "email": "ana@test", "rol": "profesional", "estado": "pendiente"}
            respuesta = cliente.post("/api/admin/solicitudes/3/rechazar", json={"motivo": "Documentación ilegible"}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200

    def test_motivo_corto_da_400(self, cliente, auth_admin):
        respuesta = cliente.post("/api/admin/solicitudes/3/rechazar", json={"motivo": "no"}, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400
