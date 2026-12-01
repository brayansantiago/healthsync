"""Endpoints internos para los robots C++ (worker-validador y worker-monitor).

Protegidos en red interna Docker (bloqueados por nginx) y con validación en tiempo
constante del encabezado X-Internal-Token.
"""
import hmac
from decimal import Decimal

from flask import Blueprint, Response, abort, current_app, jsonify, request

from ..services import correo
from ..services.archivos import ruta_tarjeta_segura
from ..models.db import confirmar, consultar, ejecutar, ejecutar_con_conteo, revertir
from ..services.referidos import acreditar_referido_si_aplica

bp = Blueprint("interno", __name__, url_prefix="/api/internal")


@bp.before_request
def verificar_token():
    esperado = current_app.config.get("WORKER_TOKEN", "")
    recibido = request.headers.get("X-Internal-Token", "")
    if not esperado or not hmac.compare_digest(esperado, recibido):
        abort(401, description="Token interno inválido.")


@bp.get("/profesionales/pendientes-validables")
def profesionales_pendientes_validables():
    """Devuelve IDs (uno por línea) de profesionales pendientes con documentación completa."""
    cuentas = consultar(
        """
        SELECT id, fecha_nacimiento, especialidad, tarjeta_profesional_archivo
        FROM cuentas
        WHERE rol = 'profesional' AND estado = 'pendiente'
        ORDER BY id ASC
        """
    )
    ids_validables = []
    for c in cuentas:
        if (
            c["fecha_nacimiento"] is not None
            and c["especialidad"]
            and ruta_tarjeta_segura(c["tarjeta_profesional_archivo"]) is not None
        ):
            ids_validables.append(str(c["id"]))
    cuerpo = "\n".join(ids_validables) + ("\n" if ids_validables else "")
    return Response(cuerpo, mimetype="text/plain")


@bp.post("/profesionales/<int:id_cuenta>/aprobar")
def aprobar_profesional_automatico(id_cuenta):
    """Aprueba un profesional pendiente verificando que su documentación siga completa."""
    try:
        cuenta = consultar(
            """
            SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad, tarjeta_profesional_archivo
            FROM cuentas
            WHERE id = %s
            FOR UPDATE
            """,
            (id_cuenta,),
            uno=True,
        )
        if not cuenta or cuenta["rol"] != "profesional" or cuenta["estado"] != "pendiente":
            revertir()
            return jsonify(aprobado=False, motivo="no_pendiente"), 200

        if (
            cuenta["fecha_nacimiento"] is None
            or not cuenta["especialidad"]
            or ruta_tarjeta_segura(cuenta["tarjeta_profesional_archivo"]) is None
        ):
            revertir()
            return jsonify(aprobado=False, motivo="documentacion_incompleta"), 200

        ejecutar(
            "UPDATE cuentas SET estado = 'activo', motivo_rechazo = NULL WHERE id = %s AND estado = 'pendiente'",
            (id_cuenta,),
        )
        acreditar_referido_si_aplica(id_cuenta)
        confirmar()
    except Exception:
        revertir()
        raise

    correo.enviar(
        cuenta["email"],
        "Cuenta profesional activada automáticamente — HealthSync",
        (
            f"Hola {cuenta['nombre']}.\n\n"
            "Nuestro sistema de validación verificó que su documentación profesional está completa. "
            "Su cuenta ya se encuentra activa y visible en el directorio de HealthSync."
        ),
    )
    return jsonify(aprobado=True, id=id_cuenta)


@bp.post("/alertas/evaluar")
def evaluar_alertas():
    """Evalúa las métricas más recientes de pacientes activos contra sus umbrales configurados."""
    alertas = consultar(
        """
        SELECT a.id, a.paciente_id, a.esquema, a.operador, a.umbral,
               a.notificar_profesional, a.profesional_id, a.ultima_metrica_disparada_id,
               pac.nombre AS paciente_nombre, pac.email AS paciente_email,
               prof.nombre AS profesional_nombre, prof.email AS profesional_email,
               prof.estado AS profesional_estado
        FROM alertas_configuradas a
        JOIN cuentas pac ON pac.id = a.paciente_id
        LEFT JOIN cuentas prof ON prof.id = a.profesional_id
        WHERE a.activa = 1 AND pac.estado = 'activo'
        ORDER BY a.id ASC
        """
    )

    disparadas = 0
    notificaciones: list[tuple[str, str, str]] = []

    for alerta in alertas:
        ultima_metrica = consultar(
            """
            SELECT id, valor, unidad, medido_en
            FROM metricas_wearable
            WHERE paciente_id = %s AND esquema = %s
            ORDER BY medido_en DESC, id DESC
            LIMIT 1
            """,
            (alerta["paciente_id"], alerta["esquema"]),
            uno=True,
        )
        if not ultima_metrica:
            continue
        if alerta["ultima_metrica_disparada_id"] == ultima_metrica["id"]:
            continue

        valor = Decimal(str(ultima_metrica["valor"]))
        umbral = Decimal(str(alerta["umbral"]))
        cumple = (
            (alerta["operador"] == "mayor_que" and valor > umbral)
            or (alerta["operador"] == "menor_que" and valor < umbral)
        )
        if not cumple:
            continue

        notificar_prof = bool(
            alerta["notificar_profesional"]
            and alerta["profesional_id"]
            and alerta["profesional_estado"] == "activo"
            and alerta["profesional_email"]
        )

        try:
            _, insertada = ejecutar_con_conteo(
                """
                INSERT IGNORE INTO alertas_disparadas (
                    alerta_id, paciente_id, metrica_id, esquema, valor_registrado, unidad,
                    operador, umbral, notificado_paciente, notificado_profesional, profesional_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, %s, %s)
                """,
                (
                    alerta["id"],
                    alerta["paciente_id"],
                    ultima_metrica["id"],
                    alerta["esquema"],
                    valor,
                    ultima_metrica["unidad"],
                    alerta["operador"],
                    umbral,
                    1 if notificar_prof else 0,
                    alerta["profesional_id"] if notificar_prof else None,
                ),
            )
            ejecutar(
                "UPDATE alertas_configuradas SET ultima_metrica_disparada_id = %s WHERE id = %s",
                (ultima_metrica["id"], alerta["id"]),
            )
            confirmar()
        except Exception:
            revertir()
            raise

        if insertada > 0:
            disparadas += 1
            condicion_txt = "superó" if alerta["operador"] == "mayor_que" else "cayó por debajo de"
            asunto = f"Alerta de salud ({alerta['esquema']}) — HealthSync"
            cuerpo_pac = (
                f"Hola {alerta['paciente_nombre']}.\n\n"
                f"Su métrica '{alerta['esquema']}' registró {valor} {ultima_metrica['unidad']} "
                f"y {condicion_txt} el umbral configurado de {umbral} {ultima_metrica['unidad']}.\n"
                f"Fecha de lectura: {ultima_metrica['medido_en']}"
            )
            notificaciones.append((alerta["paciente_email"], asunto, cuerpo_pac))
            if notificar_prof:
                cuerpo_prof = (
                    f"Hola {alerta['profesional_nombre']}.\n\n"
                    f"El paciente {alerta['paciente_nombre']} autorizó notificarle una alerta de salud:\n"
                    f"Métrica: {alerta['esquema']} = {valor} {ultima_metrica['unidad']} "
                    f"({condicion_txt} {umbral} {ultima_metrica['unidad']}).\n"
                    f"Fecha de lectura: {ultima_metrica['medido_en']}"
                )
                notificaciones.append((alerta["profesional_email"], f"[Paciente] {asunto}", cuerpo_prof))

    for destinatario, asunto, cuerpo in notificaciones:
        correo.enviar(destinatario, asunto, cuerpo)

    return jsonify(evaluadas=len(alertas), disparadas=disparadas)
