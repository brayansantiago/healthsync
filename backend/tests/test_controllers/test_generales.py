"""Pruebas unitarias de app.controllers.generales (salud, config, directorio, perfil, archivos)."""
from unittest import mock


class TestSalud:
    def test_salud_ok(self, cliente, conexion_falsa):
        conexion_falsa.programar({"ok": 1})
        respuesta = cliente.get("/api/salud")
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "ok"


class TestConfigPublica:
    def test_devuelve_roles_y_esquemas(self, cliente):
        respuesta = cliente.get("/api/config")
        assert respuesta.status_code == 200
        cuerpo = respuesta.get_json()
        assert cuerpo["caso"] == "healthsync"
        assert set(cuerpo["roles"]) == {"paciente", "profesional", "admin"}
        assert "heart-rate" in cuerpo["esquemas_wearable"]
        assert cuerpo["puntos_por_referido"] == 100


class TestDirectorio:
    def test_lista_profesionales(self, cliente, conexion_falsa):
        conexion_falsa.programar(
            {"id": 3, "nombre": "Dra. Ana", "rol": "profesional", "especialidad": "Cardiología", "tarifa_consulta": 60},
        )
        respuesta = cliente.get("/api/directorio")
        assert respuesta.status_code == 200
        resultados = respuesta.get_json()["resultados"]
        assert len(resultados) == 1
        assert resultados[0]["especialidad"] == "Cardiología"

    def test_sin_resultados_devuelve_lista_vacia(self, cliente, conexion_falsa):
        conexion_falsa.programar()
        respuesta = cliente.get("/api/directorio?q=nadie")
        assert respuesta.status_code == 200
        assert respuesta.get_json()["resultados"] == []


class TestVerCuenta:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/cuentas/1").status_code == 401

    def test_otro_usuario_da_403(self, cliente, auth_paciente):
        assert cliente.get("/api/cuentas/99").status_code == 403

    def test_propio_perfil_devuelve_datos(self, cliente, auth_paciente):
        with mock.patch("app.controllers.generales.consultar") as consultar_falso:
            consultar_falso.return_value = {
                "id": 1, "nombre": "Laura", "email": "laura@test", "rol": "paciente", "estado": "activo",
            }
            respuesta = cliente.get("/api/cuentas/1")
            assert respuesta.status_code == 200
            assert respuesta.get_json()["cuenta"]["nombre"] == "Laura"

    def test_admin_puede_ver_cualquier_cuenta(self, cliente, auth_admin):
        with mock.patch("app.controllers.generales.consultar") as consultar_falso:
            consultar_falso.return_value = {"id": 1, "nombre": "Laura", "email": "l", "rol": "paciente", "estado": "activo"}
            assert cliente.get("/api/cuentas/1").status_code == 200

    def test_cuenta_inexistente_da_404(self, cliente, auth_paciente):
        with mock.patch("app.controllers.generales.consultar", return_value=None):
            assert cliente.get("/api/cuentas/1").status_code == 404


class TestActualizarCuenta:
    def test_actualiza_nombre(self, cliente, auth_paciente):
        with mock.patch("app.controllers.generales.consultar") as consultar_falso, \
             mock.patch("app.controllers.generales.ejecutar"), \
             mock.patch("app.controllers.generales.confirmar"):
            consultar_falso.return_value = {"id": 1, "nombre": "Nombre Nuevo", "email": "l", "rol": "paciente", "estado": "activo"}
            respuesta = cliente.put("/api/cuentas/1", json={"nombre": "Nombre Nuevo"}, headers={"X-CSRF-Token": "t"})
            assert respuesta.status_code == 200

    def test_sin_csrf_da_403(self, cliente, auth_paciente):
        respuesta = cliente.put("/api/cuentas/1", json={"nombre": "Nuevo"})
        assert respuesta.status_code == 403

    def test_campo_no_editable_rechazado(self, cliente, auth_paciente):
        respuesta = cliente.put("/api/cuentas/1", json={"rol": "admin"}, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400

    def test_nombre_muy_corto_rechazado(self, cliente, auth_paciente):
        respuesta = cliente.put("/api/cuentas/1", json={"nombre": "A"}, headers={"X-CSRF-Token": "t"})
        assert respuesta.status_code == 400


class TestArchivoTarjeta:
    def test_sin_sesion_da_401(self, cliente):
        assert cliente.get("/api/archivos/tarjeta/1").status_code == 401

    def test_otro_usuario_da_403(self, cliente, auth_paciente):
        assert cliente.get("/api/archivos/tarjeta/99").status_code == 403
