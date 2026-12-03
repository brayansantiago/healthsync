"""Transferencias de crédito entre usuarios registrados con transacciones atómicas."""
from decimal import Decimal

from flask import Blueprint, abort, jsonify, request

from ..services import correo
from ..models.db import confirmar, consultar, ejecutar, revertir
from ..services.seguridad import rol_requerido, usuario_actual
from ..utils.utilidades import a_numero, iso, parsear_decimal

bp = Blueprint("creditos", __name__, url_prefix="/api/creditos")


@bp.get("")
@rol_requerido("paciente", "profesional")
def ver_creditos():
    actual = usuario_actual()
    movimientos = consultar(
        """
        SELECT t.id, t.origen_id, t.destino_id, t.monto, t.tipo, t.concepto, t.creado_en,
               o.nombre AS origen_nombre, o.email AS origen_email,
               d.nombre AS destino_nombre, d.email AS destino_email
        FROM transferencias_credito t
        LEFT JOIN cuentas o ON o.id = t.origen_id
        JOIN cuentas d ON d.id = t.destino_id
        WHERE t.origen_id = %s OR t.destino_id = %s
        ORDER BY t.creado_en DESC, t.id DESC
        LIMIT 100
        """,
        (actual["id"], actual["id"]),
    )
    return jsonify(
        saldo_creditos=a_numero(actual["saldo_creditos"]),
        movimientos=[
            {
                "id": m["id"],
                "direccion": "entrada" if m["destino_id"] == actual["id"] else "salida",
                "tipo": m["tipo"],
                "monto": a_numero(m["monto"]),
                "concepto": m["concepto"],
                "contraparte_nombre": m["origen_nombre"] if m["destino_id"] == actual["id"] else m["destino_nombre"],
                "contraparte_email": m["origen_email"] if m["destino_id"] == actual["id"] else m["destino_email"],
                "creado_en": iso(m["creado_en"]),
            }
            for m in movimientos
        ],
    )


@bp.post("/transferir")
@rol_requerido("paciente", "profesional")
def transferir_creditos():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}

    email_destino = str(datos.get("email_destino", "")).strip().lower()
    concepto = str(datos.get("concepto", "")).strip()[:200] or "Transferencia de créditos"

    if not email_destino or "@" not in email_destino:
        abort(400, description="Debe indicar un correo de destinatario válido.")

    try:
        monto = parsear_decimal(
            datos.get("monto"),
            "monto",
            minimo=Decimal("0.01"),
            maximo=Decimal("100000.00"),
        )
    except ValueError as err:
        abort(400, description=str(err))

    destino_ref = consultar(
        "SELECT id FROM cuentas WHERE email = %s AND estado = 'activo' AND rol IN ('paciente', 'profesional')",
        (email_destino,),
        uno=True,
    )
    if not destino_ref:
        abort(404, description="No se encontró un usuario activo con ese correo.")
    if destino_ref["id"] == actual["id"]:
        abort(400, description="No puede transferir créditos a su propia cuenta.")

    try:
        ids_ordenados = sorted([actual["id"], destino_ref["id"]])
        bloqueadas = consultar(
            """
            SELECT id, nombre, email, estado, saldo_creditos
            FROM cuentas
            WHERE id IN (%s, %s)
            ORDER BY id ASC
            FOR UPDATE
            """,
            (ids_ordenados[0], ids_ordenados[1]),
        )
        cuentas = {c["id"]: c for c in bloqueadas}
        origen = cuentas.get(actual["id"])
        destino = cuentas.get(destino_ref["id"])

        if not origen or not destino or origen["estado"] != "activo" or destino["estado"] != "activo":
            revertir()
            abort(400, description="Las cuentas involucradas deben estar activas.")

        saldo_origen = Decimal(str(origen["saldo_creditos"])).quantize(Decimal("0.01"))
        # Lo cobrado por consultas aún agendadas queda retenido para garantizar el reembolso.
        retenido = consultar(
            "SELECT COALESCE(SUM(costo_creditos), 0) AS retenido FROM consultas "
            "WHERE profesional_id = %s AND estado = 'agendada'",
            (origen["id"],),
            uno=True,
        )
        disponible = saldo_origen - Decimal(str((retenido or {}).get("retenido") or 0)).quantize(Decimal("0.01"))
        if disponible < monto:
            revertir()
            return jsonify(
                error=f"Saldo insuficiente. Dispone de {max(disponible, Decimal('0.00'))} créditos transferibles."
            ), 400

        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos - %s WHERE id = %s",
            (monto, origen["id"]),
        )
        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos + %s WHERE id = %s",
            (monto, destino["id"]),
        )
        trans_id = ejecutar(
            """
            INSERT INTO transferencias_credito (origen_id, destino_id, monto, tipo, concepto)
            VALUES (%s, %s, %s, 'transferencia', %s)
            """,
            (origen["id"], destino["id"], monto, concepto),
        )
        confirmar()
    except Exception:
        revertir()
        raise

    correo.enviar(
        origen["email"],
        f"Transferencia enviada (#{trans_id}) — HealthSync",
        f"Hola {origen['nombre']}.\n\nEnvió {monto} créditos a {destino['nombre']} ({destino['email']}).\nConcepto: {concepto}",
    )
    correo.enviar(
        destino["email"],
        f"Transferencia recibida (#{trans_id}) — HealthSync",
        f"Hola {destino['nombre']}.\n\nRecibió {monto} créditos de {origen['nombre']} ({origen['email']}).\nConcepto: {concepto}",
    )

    return jsonify(
        mensaje="Transferencia realizada con éxito.",
        id=trans_id,
        monto=float(monto),
        saldo_restante=float(saldo_origen - monto),
    ), 201
