"""Pruebas unitarias de app.models.db con conexión MySQL falsa (sin Docker)."""
import pytest

from app.models import db


class TestConsultar:
    def test_fetchall_devuelve_filas_programadas(self, app, conexion_falsa):
        with app.app_context():
            conexion_falsa.programar({"id": 1}, {"id": 2})
            filas = db.consultar("SELECT * FROM cuentas")
            assert filas == [{"id": 1}, {"id": 2}]

    def test_fetchone_devuelve_una_fila(self, app, conexion_falsa):
        with app.app_context():
            conexion_falsa.programar({"id": 1})
            fila = db.consultar("SELECT * FROM cuentas WHERE id = 1", uno=True)
            assert fila == {"id": 1}

    def test_sin_resultados_devuelve_lista_vacia(self, app, conexion_falsa):
        with app.app_context():
            conexion_falsa.programar()
            assert db.consultar("SELECT 1") == []

    def test_fetchone_sin_resultados_devuelve_none(self, app, conexion_falsa):
        with app.app_context():
            conexion_falsa.programar()
            assert db.consultar("SELECT 1", uno=True) is None


class TestEjecutar:
    def test_devuelve_lastrowid(self, app, conexion_falsa):
        with app.app_context():
            resultado = db.ejecutar("INSERT INTO cuentas (nombre) VALUES (%s)", ("Ana",))
            assert resultado == 1  # lastrowid del cursor falso
            assert conexion_falsa.confirmada is False  # el commit lo hace la vista

    def test_ejecutar_con_conteo_devuelve_tupla(self, app, conexion_falsa):
        with app.app_context():
            resultado = db.ejecutar_con_conteo("UPDATE cuentas SET estado = 'activo'")
            assert resultado == (1, 0)  # (lastrowid, rowcount)


class TestTransacciones:
    def test_confirmar_hace_commit(self, app, conexion_falsa):
        with app.app_context():
            db.consultar("SELECT 1")
            db.confirmar()
            assert conexion_falsa.confirmada is True

    def test_revertir_hace_rollback(self, app, conexion_falsa):
        with app.app_context():
            db.consultar("SELECT 1")
            db.revertir()
            assert conexion_falsa.revertida is True

    def test_cerrar_con_excepcion_hace_rollback(self, app, conexion_falsa):
        with app.app_context():
            db.consultar("SELECT 1")
            db.cerrar(Exception("fallo"))
            assert conexion_falsa.revertida is True
            assert conexion_falsa.cerrada is True

    def test_cerrar_sin_excepcion_no_hace_rollback(self, app, conexion_falsa):
        with app.app_context():
            db.consultar("SELECT 1")
            db.cerrar()
            assert conexion_falsa.revertida is False
            assert conexion_falsa.cerrada is True


class TestConexionPorContexto:
    def test_reutiliza_conexion_en_el_mismo_contexto(self, app, conexion_falsa, monkeypatch):
        llamadas = []
        conexion_real = conexion_falsa

        def conectar(**_kwargs):
            llamadas.append(1)
            return conexion_real

        monkeypatch.setattr("app.models.db.mysql.connector.connect", conectar)
        with app.test_request_context():
            db.consultar("SELECT 1")
            db.consultar("SELECT 2")
        # Una sola conexión para las dos consultas del mismo contexto
        assert len(llamadas) == 1
