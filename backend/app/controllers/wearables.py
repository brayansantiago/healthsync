"""Sincronización de dispositivos wearables con Open mHealth (simulada o real)."""
from datetime import datetime, timezone
from decimal import Decimal

from flask import Blueprint, abort, jsonify, request

from ..services import api_externa
from ..models.db import confirmar, consultar, ejecutar, ejecutar_con_conteo, revertir
from ..services.seguridad import rol_requerido, usuario_actual
from ..utils.utilidades import ESQUEMAS_WEARABLE, a_numero, iso, parsear_fecha_hora

bp = Blueprint("wearables", __name__, url_prefix="/api/wearables")

CAMPOS_OMH = {
    "heart-rate": ("heart_rate", "beats/min"),
    "step-count": ("step_count", "steps"),
    "oxygen-saturation": ("oxygen_saturation", "%"),
    "sleep-duration": ("sleep_duration", "h"),
}


@bp.get("/dispositivos")
@rol_requerido("paciente")
def listar_dispositivos():
    actual = usuario_actual()
    filas = consultar(
        """
        SELECT id, nombre_dispositivo, fabricante, identificador_externo, activo, ultima_sincronizacion, creado_en
        FROM dispositivos_wearable
        WHERE paciente_id = %s
        ORDER BY activo DESC, creado_en DESC
        """,
        (actual["id"],),
    )
    return jsonify(
        dispositivos=[
            {
                "id": d["id"],
                "nombre_dispositivo": d["nombre_dispositivo"],
                "fabricante": d["fabricante"],
                "identificador_externo": d["identificador_externo"],
                "activo": bool(d["activo"]),
                "ultima_sincronizacion": iso(d["ultima_sincronizacion"]),
                "creado_en": iso(d["creado_en"]),
            }
            for d in filas
        ]
    )


@bp.post("/dispositivos")
@rol_requerido("paciente")
def vincular_dispositivo():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}
    nombre = str(datos.get("nombre_dispositivo", "")).strip()
    fabricante = str(datos.get("fabricante", "")).strip()
    identificador = str(datos.get("identificador_externo", "")).strip()

    if len(nombre) < 2 or len(nombre) > 100:
        abort(400, description="El nombre del dispositivo debe tener entre 2 y 100 caracteres.")
    if len(fabricante) < 2 or len(fabricante) > 80:
        abort(400, description="El fabricante debe tener entre 2 y 80 caracteres.")
    if len(identificador) < 3 or len(identificador) > 100:
        abort(400, description="El identificador externo debe tener entre 3 y 100 caracteres.")

    existente = consultar(
        "SELECT id, activo FROM dispositivos_wearable WHERE paciente_id = %s AND identificador_externo = %s",
        (actual["id"], identificador),
        uno=True,
    )
    if existente:
        if existente["activo"]:
            return jsonify(error="Este dispositivo ya se encuentra vinculado."), 409
        ejecutar(
            "UPDATE dispositivos_wearable SET nombre_dispositivo = %s, fabricante = %s, activo = 1 WHERE id = %s",
            (nombre, fabricante, existente["id"]),
        )
        confirmar()
        return jsonify(mensaje="Dispositivo revinculado correctamente.", id=existente["id"]), 200

    nuevo_id = ejecutar(
        """
        INSERT INTO dispositivos_wearable (paciente_id, nombre_dispositivo, fabricante, identificador_externo)
        VALUES (%s, %s, %s, %s)
        """,
        (actual["id"], nombre, fabricante, identificador),
    )
    confirmar()
    return jsonify(mensaje="Dispositivo wearable vinculado correctamente.", id=nuevo_id), 201


@bp.delete("/dispositivos/<int:id_dispositivo>")
@rol_requerido("paciente")
def desvincular_dispositivo(id_dispositivo):
    actual = usuario_actual()
    _, afectadas = ejecutar_con_conteo(
        "UPDATE dispositivos_wearable SET activo = 0 WHERE id = %s AND paciente_id = %s AND activo = 1",
        (id_dispositivo, actual["id"]),
    )
    if afectadas == 0:
        abort(404, description="Dispositivo activo no encontrado.")
    confirmar()
    return jsonify(mensaje="Dispositivo desvinculado correctamente.")


@bp.post("/sincronizar")
@rol_requerido("paciente")
def sincronizar_wearable():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}

    try:
        dias = int(datos.get("dias", 3))
    except (TypeError, ValueError):
        abort(400, description="El parámetro 'dias' debe ser un entero entre 1 y 30.")
    if dias < 1 or dias > 30:
        abort(400, description="El parámetro 'dias' debe estar entre 1 y 30.")

    esquemas_req = datos.get("esquemas")
    if esquemas_req is None:
        esquemas = list(ESQUEMAS_WEARABLE)
    elif isinstance(esquemas_req, list) and esquemas_req and all(e in ESQUEMAS_WEARABLE for e in esquemas_req):
        esquemas = list(dict.fromkeys(esquemas_req))
    else:
        abort(400, description="Lista de métricas no válida.")

    dispositivo_id = datos.get("dispositivo_id")
    if dispositivo_id is not None:
        dispositivo = consultar(
            "SELECT id FROM dispositivos_wearable WHERE id = %s AND paciente_id = %s AND activo = 1",
            (dispositivo_id, actual["id"]),
            uno=True,
        )
    else:
        dispositivo = consultar(
            "SELECT id FROM dispositivos_wearable WHERE paciente_id = %s AND activo = 1 ORDER BY id ASC LIMIT 1",
            (actual["id"],),
            uno=True,
        )

    if not dispositivo:
        abort(400, description="Debe vincular al menos un dispositivo wearable activo antes de sincronizar.")

    importadas = 0
    total_recibidas = 0
    try:
        for esquema in esquemas:
            campo_cuerpo, unidad_defecto = CAMPOS_OMH[esquema]
            respuesta = api_externa.get_ruta(
                "dataPoints",
                params={"schema": esquema, "usuario": actual["id"], "dias": dias},
            )
            if respuesta.status_code != 200:
                revertir()
                return jsonify(error=f"Error al consultar Open mHealth para {esquema}."), 502

            puntos = respuesta.json()
            if not isinstance(puntos, list):
                continue

            for punto in puntos:
                header = punto.get("header") or {}
                body = punto.get("body") or {}
                metrica_obj = body.get(campo_cuerpo) or {}
                external_id = str(header.get("id", "")).strip()[:64]
                fecha_txt = (body.get("effective_time_frame") or {}).get("date_time") or header.get("creation_date_time")
                if not external_id or "value" not in metrica_obj or not fecha_txt:
                    continue
                try:
                    valor = Decimal(str(metrica_obj["value"])).quantize(Decimal("0.01"))
                    medido_en = parsear_fecha_hora(str(fecha_txt))
                except Exception:
                    continue
                unidad = str(metrica_obj.get("unit", unidad_defecto))[:30]
                total_recibidas += 1
                _, ins = ejecutar_con_conteo(
                    """
                    INSERT IGNORE INTO metricas_wearable
                        (paciente_id, dispositivo_id, esquema, valor, unidad, medido_en, external_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (actual["id"], dispositivo["id"], esquema, valor, unidad, medido_en, external_id),
                )
                importadas += ins

        ejecutar(
            "UPDATE dispositivos_wearable SET ultima_sincronizacion = %s WHERE id = %s",
            (datetime.now(timezone.utc).replace(tzinfo=None), dispositivo["id"]),
        )
        confirmar()
    except api_externa.ErrorApiExterna:
        revertir()
        return jsonify(error="No fue posible conectar con el servicio Open mHealth."), 502
    except Exception:
        revertir()
        raise

    return jsonify(
        mensaje="Sincronización completada.",
        recibidas=total_recibidas,
        nuevas_importadas=importadas,
        esquemas=esquemas,
    )


@bp.get("/metricas")
@rol_requerido("paciente")
def listar_metricas():
    actual = usuario_actual()
    esquema = str(request.args.get("esquema", "")).strip()
    if esquema and esquema not in ESQUEMAS_WEARABLE:
        abort(400, description="Esquema de métrica no válido.")
    try:
        limite = min(max(int(request.args.get("limite", "60")), 1), 200)
    except ValueError:
        abort(400, description="Parámetro 'limite' inválido.")

    if esquema:
        filas = consultar(
            """
            SELECT id, dispositivo_id, esquema, valor, unidad, medido_en, importado_en
            FROM metricas_wearable
            WHERE paciente_id = %s AND esquema = %s
            ORDER BY medido_en DESC, id DESC
            LIMIT %s
            """,
            (actual["id"], esquema, limite),
        )
    else:
        filas = consultar(
            """
            SELECT id, dispositivo_id, esquema, valor, unidad, medido_en, importado_en
            FROM metricas_wearable
            WHERE paciente_id = %s
            ORDER BY medido_en DESC, id DESC
            LIMIT %s
            """,
            (actual["id"], limite),
        )

    resumen = {}
    for esq in ESQUEMAS_WEARABLE:
        ultima = consultar(
            """
            SELECT id, valor, unidad, medido_en
            FROM metricas_wearable
            WHERE paciente_id = %s AND esquema = %s
            ORDER BY medido_en DESC, id DESC
            LIMIT 1
            """,
            (actual["id"], esq),
            uno=True,
        )
        if ultima:
            resumen[esq] = {
                "id": ultima["id"],
                "valor": a_numero(ultima["valor"]),
                "unidad": ultima["unidad"],
                "medido_en": iso(ultima["medido_en"]),
            }

    return jsonify(
        resumen=resumen,
        metricas=[
            {
                "id": m["id"],
                "dispositivo_id": m["dispositivo_id"],
                "esquema": m["esquema"],
                "valor": a_numero(m["valor"]),
                "unidad": m["unidad"],
                "medido_en": iso(m["medido_en"]),
                "importado_en": iso(m["importado_en"]),
            }
            for m in filas
        ],
    )
