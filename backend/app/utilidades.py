"""Validadores, serializadores y utilidades de dominio para HealthSync."""
import secrets
import string
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import current_app

from .db import consultar, ejecutar, ejecutar_con_conteo

ESQUEMAS_WEARABLE = ("heart-rate", "step-count", "oxygen-saturation", "sleep-duration")
OPERADORES_ALERTA = ("mayor_que", "menor_que")
ALFABETO_REFERIDO = string.ascii_uppercase + string.digits


def generar_codigo_referido() -> str:
    sufijo = "".join(secrets.choice(ALFABETO_REFERIDO) for _ in range(8))
    return f"HS-{sufijo}"


def parsear_decimal(
    valor,
    nombre: str,
    minimo: Decimal = Decimal("0.01"),
    maximo: Decimal = Decimal("1000000.00"),
) -> Decimal:
    if isinstance(valor, bool) or valor is None:
        raise ValueError(f"El campo '{nombre}' debe ser un número válido.")
    try:
        dec = Decimal(str(valor).strip())
    except (InvalidOperation, AttributeError) as err:
        raise ValueError(f"El campo '{nombre}' debe ser un número válido.") from err
    if not dec.is_finite():
        raise ValueError(f"El campo '{nombre}' debe ser un número finito.")
    if dec.as_tuple().exponent < -2:
        raise ValueError(f"El campo '{nombre}' admite como máximo 2 decimales.")
    if dec < minimo or dec > maximo:
        raise ValueError(f"El campo '{nombre}' debe estar entre {minimo} y {maximo}.")
    return dec.quantize(Decimal("0.01"))


def parsear_fecha_nacimiento(valor: str) -> date:
    if not valor or not isinstance(valor, str):
        raise ValueError("La fecha de nacimiento es obligatoria (formato AAAA-MM-DD).")
    try:
        fecha = date.fromisoformat(valor.strip())
    except ValueError as err:
        raise ValueError("Formato de fecha de nacimiento inválido (use AAAA-MM-DD).") from err
    hoy = date.today()
    if fecha < date(1900, 1, 1) or fecha >= hoy:
        raise ValueError("La fecha de nacimiento está fuera de un rango válido.")
    return fecha


def parsear_fecha_hora(valor: str) -> datetime:
    if not valor or not isinstance(valor, str):
        raise ValueError("La fecha y hora son obligatorias.")
    texto = valor.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError as err:
        raise ValueError("Formato de fecha y hora inválido (use ISO-8601).") from err
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def iso(valor):
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return valor


def a_numero(valor):
    if isinstance(valor, Decimal):
        return float(valor)
    return valor


def serializar_cuenta(cuenta: dict | None) -> dict | None:
    """Devuelve únicamente campos seguros de una cuenta (jamás expone password_hash)."""
    if not cuenta:
        return None
    return {
        "id": cuenta["id"],
        "nombre": cuenta["nombre"],
        "email": cuenta["email"],
        "rol": cuenta["rol"],
        "estado": cuenta["estado"],
        "fecha_nacimiento": iso(cuenta.get("fecha_nacimiento")),
        "especialidad": cuenta.get("especialidad"),
        "tarifa_consulta": a_numero(cuenta.get("tarifa_consulta", 0)),
        "tiene_tarjeta_profesional": bool(cuenta.get("tarjeta_profesional_archivo")),
        "saldo_creditos": a_numero(cuenta.get("saldo_creditos", 0)),
        "codigo_referido": cuenta.get("codigo_referido"),
        "puntos_referido": int(cuenta.get("puntos_referido") or 0),
        "premium_hasta": iso(cuenta.get("premium_hasta")),
        "motivo_rechazo": cuenta.get("motivo_rechazo"),
        "creado_en": iso(cuenta.get("creado_en")),
    }


def acreditar_referido_si_aplica(id_referido: int) -> bool:
    """Acredita puntos de referido de manera idempotente cuando el referido está activo."""
    cuenta = consultar(
        "SELECT id, referido_por_id, estado FROM cuentas WHERE id = %s",
        (id_referido,),
        uno=True,
    )
    if not cuenta or not cuenta["referido_por_id"] or cuenta["estado"] != "activo":
        return False
    referidor_id = cuenta["referido_por_id"]
    if referidor_id == id_referido:
        return False
    puntos = int(current_app.config.get("PUNTOS_POR_REFERIDO", 100))
    _, afectadas = ejecutar_con_conteo(
        "INSERT IGNORE INTO referidos_recompensados (referidor_id, referido_id, puntos_otorgados) "
        "VALUES (%s, %s, %s)",
        (referidor_id, id_referido, puntos),
    )
    if afectadas > 0:
        ejecutar(
            "UPDATE cuentas SET puntos_referido = puntos_referido + %s WHERE id = %s",
            (puntos, referidor_id),
        )
        return True
    return False
