"""Programa de referidos y canje de puntos por meses de suscripción premium."""
from datetime import date, timedelta

from flask import Blueprint, abort, current_app, jsonify, request

from ..models.db import confirmar, consultar, ejecutar, revertir
from ..services.seguridad import login_requerido, usuario_actual
from ..utils.utilidades import iso

bp = Blueprint("referidos", __name__, url_prefix="/api/referidos")


@bp.get("")
@login_requerido
def resumen_referidos():
    actual = usuario_actual()
    referidos = consultar(
        """
        SELECT c.nombre, c.rol, c.estado, rr.puntos_otorgados, c.creado_en
        FROM cuentas c
        LEFT JOIN referidos_recompensados rr ON rr.referido_id = c.id
        WHERE c.referido_por_id = %s
        ORDER BY c.creado_en DESC
        LIMIT 50
        """,
        (actual["id"],),
    )
    canjes = consultar(
        """
        SELECT id, puntos_usados, meses_agregados, premium_hasta_resultante, creado_en
        FROM canjes_referidos
        WHERE usuario_id = %s
        ORDER BY creado_en DESC
        LIMIT 50
        """,
        (actual["id"],),
    )
    return jsonify(
        codigo_referido=actual["codigo_referido"],
        puntos_referido=int(actual["puntos_referido"] or 0),
        premium_hasta=iso(actual["premium_hasta"]),
        puntos_por_referido=current_app.config["PUNTOS_POR_REFERIDO"],
        puntos_por_mes_premium=current_app.config["PUNTOS_POR_MES_PREMIUM"],
        referidos=[
            {
                "nombre": r["nombre"],
                "rol": r["rol"],
                "estado": r["estado"],
                "puntos_otorgados": int(r["puntos_otorgados"] or 0),
                "creado_en": iso(r["creado_en"]),
            }
            for r in referidos
        ],
        canjes=[
            {
                "id": c["id"],
                "puntos_usados": int(c["puntos_usados"]),
                "meses_agregados": int(c["meses_agregados"]),
                "premium_hasta_resultante": iso(c["premium_hasta_resultante"]),
                "creado_en": iso(c["creado_en"]),
            }
            for c in canjes
        ],
    )


@bp.post("/canjear")
@login_requerido
def canjear_puntos():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}
    try:
        meses = int(datos.get("meses", 1))
    except (TypeError, ValueError):
        abort(400, description="La cantidad de meses debe ser un entero entre 1 y 12.")
    if meses < 1 or meses > 12:
        abort(400, description="La cantidad de meses debe estar entre 1 y 12.")

    costo_puntos = meses * int(current_app.config["PUNTOS_POR_MES_PREMIUM"])

    try:
        fila = consultar(
            "SELECT puntos_referido, premium_hasta FROM cuentas WHERE id = %s FOR UPDATE",
            (actual["id"],),
            uno=True,
        )
        puntos_actuales = int(fila["puntos_referido"] or 0)
        if puntos_actuales < costo_puntos:
            revertir()
            return jsonify(
                error=f"Puntos insuficientes. Requiere {costo_puntos} puntos y dispone de {puntos_actuales}."
            ), 400

        hoy = date.today()
        base = fila["premium_hasta"] if fila["premium_hasta"] and fila["premium_hasta"] > hoy else hoy
        nueva_fecha = base + timedelta(days=30 * meses)

        ejecutar(
            "UPDATE cuentas SET puntos_referido = puntos_referido - %s, premium_hasta = %s WHERE id = %s",
            (costo_puntos, nueva_fecha, actual["id"]),
        )
        ejecutar(
            """
            INSERT INTO canjes_referidos (usuario_id, puntos_usados, meses_agregados, premium_hasta_resultante)
            VALUES (%s, %s, %s, %s)
            """,
            (actual["id"], costo_puntos, meses, nueva_fecha),
        )
        confirmar()
    except Exception:
        revertir()
        raise

    return jsonify(
        mensaje=f"Canje exitoso: +{meses} mes(es) de suscripción premium.",
        puntos_restantes=puntos_actuales - costo_puntos,
        premium_hasta=nueva_fecha.isoformat(),
    )
