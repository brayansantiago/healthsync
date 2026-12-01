"""Pruebas unitarias de app.services.referidos (acreditación idempotente de puntos)."""
from unittest import mock

from app.services import referidos


class TestAcreditarReferidoSiAplica:
    def _configurar_app(self, app):
        app.config.update(PUNTOS_POR_REFERIDO=100)

    def test_acredita_cuando_referido_activo(self, app, conexion_falsa):
        self._configurar_app(app)
        conexion_falsa.programar({"id": 2, "referido_por_id": 1, "estado": "activo"})
        conexion_falsa.programar()  # INSERT IGNORE -> sin filas que leer
        with mock.patch.object(referidos, "ejecutar_con_conteo", return_value=(1, 1)) as insertar, \
             mock.patch.object(referidos, "ejecutar") as actualizar:
            with app.app_context():
                assert referidos.acreditar_referido_si_aplica(2) is True
            insertar.assert_called_once()
            actualizar.assert_called_once()

    def test_no_acredita_si_cuenta_no_existe(self, app, conexion_falsa):
        self._configurar_app(app)
        conexion_falsa.programar()
        with app.app_context():
            assert referidos.acreditar_referido_si_aplica(99) is False

    def test_no_acredita_si_no_tiene_referidor(self, app, conexion_falsa):
        self._configurar_app(app)
        conexion_falsa.programar({"id": 2, "referido_por_id": None, "estado": "activo"})
        with app.app_context():
            assert referidos.acreditar_referido_si_aplica(2) is False

    def test_no_acredita_si_no_esta_activo(self, app, conexion_falsa):
        self._configurar_app(app)
        conexion_falsa.programar({"id": 2, "referido_por_id": 1, "estado": "pendiente"})
        with app.app_context():
            assert referidos.acreditar_referido_si_aplica(2) is False

    def test_no_acredita_auto_referido(self, app, conexion_falsa):
        self._configurar_app(app)
        conexion_falsa.programar({"id": 5, "referido_por_id": 5, "estado": "activo"})
        with app.app_context():
            assert referidos.acreditar_referido_si_aplica(5) is False

    def test_insert_ignorado_no_vuelve_a_acreditar(self, app, conexion_falsa):
        """INSERT IGNORE con 0 filas afectadas => ya estaba recompensado (idempotencia)."""
        self._configurar_app(app)
        conexion_falsa.programar({"id": 2, "referido_por_id": 1, "estado": "activo"})
        with mock.patch.object(referidos, "ejecutar_con_conteo", return_value=(0, 0)), \
             mock.patch.object(referidos, "ejecutar") as actualizar:
            with app.app_context():
                assert referidos.acreditar_referido_si_aplica(2) is False
            actualizar.assert_not_called()
