"""Alertas de salud programadas: configuración de umbrales e historial de notificaciones."""
from decimal import Decimal

from flask import Blueprint, abort, jsonify, request

from ..models.db import confirmar, consultar, ejecutar, ejecutar_con_conteo
from ..services.seguridad import rol_requerido, usuario_actual
from ..utils.utilidades import ESQUEMAS_WEARABLE, OPERADORES_ALERTA, a_numero, iso, parsear_decimal

bp = Blueprint("alertas", __name__, url_prefix="/api/alertas")


def _validar_profesional_vinculado(notificar: bool, profesional_id_raw):
    if not notificar:
        return None
    try:
        profesional_id = int(profesional_id_raw)
    except (TypeError, ValueError):
        abort(400, description="Si autoriza notificar a un profesional, debe seleccionar uno válido.")
    prof = consultar(
        "SELECT id FROM cuentas WHERE id = %s AND rol = 'profesional' AND estado = 'activo'",
        (profesional_id,),
        uno=True,
    )
    if not prof:
        abort(404, description="El profesional seleccionado no existe o no está activo.")
    return profesional_id


@bp.get("")
@rol_requerido("paciente")
def listar_alertas():
    actual = usuario_actual()
    filas = consultar(
        """
        SELECT a.*, p.nombre AS profesional_nombre, p.especialidad AS profesional_especialidad
        FROM alertas_configuradas a
        LEFT JOIN cuentas p ON p.id = a.profesional_id
        WHERE a.paciente_id = %s
        ORDER BY a.creado_en DESC
        """,
        (actual["id"],),
    )
    return jsonify(
        alertas=[
            {
                "id": a["id"],
                "esquema": a["esquema"],
                "operador": a["operador"],
                "umbral": a_numero(a["umbral"]),
                "activa": bool(a["activa"]),
                "notificar_profesional": bool(a["notificar_profesional"]),
                "profesional_id": a["profesional_id"],
                "profesional_nombre": a.get("profesional_nombre"),
                "profesional_especialidad": a.get("profesional_especialidad"),
                "creado_en": iso(a["creado_en"]),
            }
            for a in filas
        ]
    )


@bp.post("")
@rol_requerido("paciente")
def crear_alerta():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}

    esquema = str(datos.get("esquema", "")).strip()
    operador = str(datos.get("operador", "")).strip()
    if esquema not in ESQUEMAS_WEARABLE:
        abort(400, description="Métrica no válida para alerta.")
    if operador not in OPERADORES_ALERTA:
        abort(400, description="Operador no válido (use 'mayor_que' o 'menor_que').")

    try:
        umbral = parsear_decimal(datos.get("umbral"), "umbral", minimo=Decimal("0.00"), maximo=Decimal("100000.00"))
    except ValueError as err:
        abort(400, description=str(err))

    notificar_profesional = bool(datos.get("notificar_profesional", False))
    profesional_id = _validar_profesional_vinculado(notificar_profesional, datos.get("profesional_id"))

    alerta_id = ejecutar(
        """
        INSERT INTO alertas_configuradas
            (paciente_id, esquema, operador, umbral, activa, notificar_profesional, profesional_id)
        VALUES (%s, %s, %s, %s, 1, %s, %s)
        """,
        (actual["id"], esquema, operador, umbral, 1 if notificar_profesional else 0, profesional_id),
    )
    confirmar()
    return jsonify(mensaje="Alerta de salud configurada correctamente.", id=alerta_id), 201


@bp.patch("/<int:id_alerta>")
@rol_requerido("paciente")
def actualizar_alerta(id_alerta):
    actual = usuario_actual()
    alerta = consultar(
        "SELECT * FROM alertas_configuradas WHERE id = %s AND paciente_id = %s",
        (id_alerta, actual["id"]),
        uno=True,
    )
    if not alerta:
        abort(404, description="Alerta no encontrada.")

    datos = request.get_json(silent=True) or {}
    activa = bool(datos.get("activa", bool(alerta["activa"])))
    operador = str(datos.get("operador", alerta["operador"])).strip()
    if operador not in OPERADORES_ALERTA:
        abort(400, description="Operador no válido.")

    if "umbral" in datos:
        try:
            umbral = parsear_decimal(datos["umbral"], "umbral", minimo=Decimal("0.00"), maximo=Decimal("100000.00"))
        except ValueError as err:
            abort(400, description=str(err))
    else:
        umbral = alerta["umbral"]

    notificar = bool(datos.get("notificar_profesional", bool(alerta["notificar_profesional"])))
    profesional_id = _validar_profesional_vinculado(
        notificar,
        datos.get("profesional_id", alerta["profesional_id"]),
    )

    reiniciar_ultima = operador != alerta["operador"] or Decimal(str(umbral)) != Decimal(str(alerta["umbral"]))
    ultima = None if reiniciar_ultima else alerta["ultima_metrica_disparada_id"]

    ejecutar(
        """
        UPDATE alertas_configuradas
        SET operador = %s, umbral = %s, activa = %s,
            notificar_profesional = %s, profesional_id = %s,
            ultima_metrica_disparada_id = %s
        WHERE id = %s AND paciente_id = %s
        """,
        (operador, umbral, 1 if activa else 0, 1 if notificar else 0, profesional_id, ultima, id_alerta, actual["id"]),
    )
    confirmar()
    return jsonify(mensaje="Alerta actualizada correctamente.")


@bp.delete("/<int:id_alerta>")
@rol_requerido("paciente")
def eliminar_alerta(id_alerta):
    actual = usuario_actual()
    _, afectadas = ejecutar_con_conteo(
        "DELETE FROM alertas_configuradas WHERE id = %s AND paciente_id = %s",
        (id_alerta, actual["id"]),
    )
    if afectadas == 0:
        abort(404, description="Alerta no encontrada.")
    confirmar()
    return jsonify(mensaje="Alerta eliminada correctamente.")


@bp.get("/historial")
@rol_requerido("paciente", "profesional")
def historial_alertas():
    actual = usuario_actual()
    if actual["rol"] == "paciente":
        filas = consultar(
            """
            SELECT ad.*, pac.nombre AS paciente_nombre, prof.nombre AS profesional_nombre
            FROM alertas_disparadas ad
            JOIN cuentas pac ON pac.id = ad.paciente_id
            LEFT JOIN cuentas prof ON prof.id = ad.profesional_id
            WHERE ad.paciente_id = %s
            ORDER BY ad.disparada_en DESC, ad.id DESC
            LIMIT 100
            """,
            (actual["id"],),
        )
    else:
        filas = consultar(
            """
            SELECT ad.*, pac.nombre AS paciente_nombre, prof.nombre AS profesional_nombre
            FROM alertas_disparadas ad
            JOIN cuentas pac ON pac.id = ad.paciente_id
            LEFT JOIN cuentas prof ON prof.id = ad.profesional_id
            WHERE ad.profesional_id = %s AND ad.notificado_profesional = 1
            ORDER BY ad.disparada_en DESC, ad.id DESC
            LIMIT 100
            """,
            (actual["id"],),
        )

    return jsonify(
        eventos=[
            {
                "id": e["id"],
                "alerta_id": e["alerta_id"],
                "paciente_nombre": e["paciente_nombre"],
                "profesional_nombre": e.get("profesional_nombre"),
                "esquema": e["esquema"],
                "valor_registrado": a_numero(e["valor_registrado"]),
                "unidad": e["unidad"],
                "operador": e["operador"],
                "umbral": a_numero(e["umbral"]),
                "notificado_paciente": bool(e["notificado_paciente"]),
                "notificado_profesional": bool(e["notificado_profesional"]),
                "disparada_en": iso(e["disparada_en"]),
            }
            for e in filas
        ]
    )
