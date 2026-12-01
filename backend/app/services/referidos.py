"""Lógica de negocio de referidos: acreditación de puntos."""
from flask import current_app

from ..models.db import consultar, ejecutar, ejecutar_con_conteo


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
