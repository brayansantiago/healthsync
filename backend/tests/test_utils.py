"""Pruebas unitarias de app.utils.utilidades (helpers puros)."""
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.utils.utilidades import (
    ESQUEMAS_WEARABLE,
    a_numero,
    generar_codigo_referido,
    iso,
    parsear_decimal,
    parsear_fecha_hora,
    parsear_fecha_nacimiento,
    serializar_cuenta,
)


class TestGenerarCodigoReferido:
    def test_formato_prefijo_hs(self):
        codigo = generar_codigo_referido()
        assert codigo.startswith("HS-")
        assert len(codigo) == len("HS-") + 8

    def test_solo_caracteres_permitidos(self):
        permitidos = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        sufijo = generar_codigo_referido()[3:]
        assert set(sufijo) <= permitidos

    def test_codigos_distintos_en_varias_llamadas(self):
        codigos = {generar_codigo_referido() for _ in range(20)}
        assert len(codigos) > 1


class TestParsearDecimal:
    def test_valor_valido(self):
        assert parsear_decimal("12.5", "tarifa") == Decimal("12.50")

    def test_redondeo_a_dos_decimales(self):
        assert parsear_decimal(10, "tarifa") == Decimal("10.00")

    def test_booleano_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal(True, "tarifa")

    def test_none_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal(None, "tarifa")

    def test_texto_no_numerico_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal("abc", "tarifa")

    def test_infinito_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal("Infinity", "tarifa")

    def test_tres_decimales_rechazados(self):
        with pytest.raises(ValueError):
            parsear_decimal("1.234", "tarifa")

    def test_por_debajo_del_minimo_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal("0.001", "tarifa")

    def test_por_encima_del_maximo_rechazado(self):
        with pytest.raises(ValueError):
            parsear_decimal("2000000", "tarifa")

    def test_mensaje_incluye_nombre_del_campo(self):
        with pytest.raises(ValueError, match="tarifa"):
            parsear_decimal("xyz", "tarifa")


class TestParsearFechaNacimiento:
    def test_fecha_valida(self):
        assert parsear_fecha_nacimiento("1992-05-14") == date(1992, 5, 14)

    def test_vacia_rechazada(self):
        with pytest.raises(ValueError):
            parsear_fecha_nacimiento("")

    def test_no_string_rechazado(self):
        with pytest.raises(ValueError):
            parsear_fecha_nacimiento(19920514)

    def test_formato_invalido_rechazado(self):
        with pytest.raises(ValueError):
            parsear_fecha_nacimiento("14/05/1992")

    def test_fecha_futura_rechazada(self):
        with pytest.raises(ValueError):
            parsear_fecha_nacimiento("2999-01-01")

    def test_fecha_anterior_a_1900_rechazada(self):
        with pytest.raises(ValueError):
            parsear_fecha_nacimiento("1899-12-31")


class TestParsearFechaHora:
    def test_iso_sin_zona(self):
        assert parsear_fecha_hora("2026-01-15T10:30:00") == datetime(2026, 1, 15, 10, 30)

    def test_iso_con_z_se_convierte_a_utc_naive(self):
        resultado = parsear_fecha_hora("2026-01-15T10:30:00Z")
        assert resultado == datetime(2026, 1, 15, 10, 30)

    def test_iso_con_offset_se_normaliza_a_utc(self):
        resultado = parsear_fecha_hora("2026-01-15T12:30:00+02:00")
        assert resultado == datetime(2026, 1, 15, 10, 30)

    def test_vacia_rechazada(self):
        with pytest.raises(ValueError):
            parsear_fecha_hora("")

    def test_formato_invalido_rechazado(self):
        with pytest.raises(ValueError):
            parsear_fecha_hora("mañana a las 10")


class TestIso:
    def test_datetime(self):
        assert iso(datetime(2026, 1, 15, 10, 0)) == "2026-01-15T10:00:00"

    def test_date(self):
        assert iso(date(2026, 1, 15)) == "2026-01-15"

    def test_otro_tipo_pasa_intacto(self):
        assert iso("texto") == "texto"
        assert iso(None) is None


class TestANumero:
    def test_decimal_a_float(self):
        assert a_numero(Decimal("10.50")) == 10.5

    def test_otro_tipo_pasa_intacto(self):
        assert a_numero(7) == 7
        assert a_numero("x") == "x"


class TestSerializarCuenta:
    def test_none_devuelve_none(self):
        assert serializar_cuenta(None) is None

    def test_campos_seguros_y_sin_password(self):
        cuenta = {
            "id": 1,
            "nombre": "Laura",
            "email": "laura@test",
            "rol": "paciente",
            "estado": "activo",
            "password_hash": "secreto",
            "tarifa_consulta": Decimal("60.00"),
            "saldo_creditos": Decimal("500.00"),
            "puntos_referido": 200,
            "fecha_nacimiento": date(1992, 5, 14),
        }
        datos = serializar_cuenta(cuenta)
        assert datos["id"] == 1
        assert datos["tarifa_consulta"] == 60.0
        assert datos["saldo_creditos"] == 500.0
        assert datos["fecha_nacimiento"] == "1992-05-14"
        assert "password_hash" not in datos
        assert "password" not in datos

    def test_esquemas_wearable_constantes(self):
        assert set(ESQUEMAS_WEARABLE) == {"heart-rate", "step-count", "oxygen-saturation", "sleep-duration"}
