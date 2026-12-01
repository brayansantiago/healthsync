"""Panel de administración: gestión de solicitudes de activación de profesionales."""
from flask import Blueprint, abort, jsonify, request

from ..services import correo
from ..services.archivos import ruta_tarjeta_segura
from ..models.db import confirmar, consultar, ejecutar, revertir
from ..services.seguridad import rol_requerido
from ..services.referidos import acreditar_referido_si_aplica
from ..utils.utilidades import serializar_cuenta

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.get("/solicitudes")
@rol_requerido("admin")
def listar_solicitudes():
    estado = str(request.args.get("estado", "pendiente")).strip().lower()
    if estado not in ("pendiente", "activo", "rechazado", "todos"):
        abort(400, description="Filtro de estado inválido.")

    if estado == "todos":
        filas = consultar(
            """
            SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
                   tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
                   codigo_referido, puntos_referido, premium_hasta, motivo_rechazo, creado_en
            FROM cuentas
            WHERE rol = 'profesional'
            ORDER BY creado_en DESC
            """
        )
    else:
        filas = consultar(
            """
            SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
                   tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
                   codigo_referido, puntos_referido, premium_hasta, motivo_rechazo, creado_en
            FROM cuentas
            WHERE rol = 'profesional' AND estado = %s
            ORDER BY creado_en ASC
            """,
            (estado,),
        )

    solicitudes = []
    for fila in filas:
        item = serializar_cuenta(fila)
        item["documentacion_completa"] = bool(
            fila["fecha_nacimiento"]
            and fila["especialidad"]
            and ruta_tarjeta_segura(fila["tarjeta_profesional_archivo"]) is not None
        )
        solicitudes.append(item)
    return jsonify(solicitudes=solicitudes)


@bp.post("/solicitudes/<int:id_cuenta>/aprobar")
@rol_requerido("admin")
def aprobar_solicitud(id_cuenta):
    cuenta = consultar(
        "SELECT id, nombre, email, rol, estado FROM cuentas WHERE id = %s",
        (id_cuenta,),
        uno=True,
    )
    if not cuenta or cuenta["rol"] != "profesional":
        abort(404, description="Solicitud de profesional no encontrada.")
    if cuenta["estado"] != "pendiente":
        abort(409, description="Solo se pueden aprobar solicitudes en estado pendiente.")

    try:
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
        "Cuenta profesional activada en HealthSync",
        (
            f"Hola {cuenta['nombre']}.\n\n"
            "Un administrador ha validado sus credenciales profesionales. "
            "Su cuenta ya se encuentra activa y visible en el directorio de HealthSync."
        ),
    )
    return jsonify(mensaje="Profesional aprobado y notificado por correo.", id=id_cuenta, estado="activo")


@bp.post("/solicitudes/<int:id_cuenta>/rechazar")
@rol_requerido("admin")
def rechazar_solicitud(id_cuenta):
    datos = request.get_json(silent=True) or {}
    motivo = str(datos.get("motivo", "")).strip()[:255]
    if len(motivo) < 5:
        abort(400, description="Indique un motivo de rechazo (mínimo 5 caracteres).")

    cuenta = consultar(
        "SELECT id, nombre, email, rol, estado FROM cuentas WHERE id = %s",
        (id_cuenta,),
        uno=True,
    )
    if not cuenta or cuenta["rol"] != "profesional":
        abort(404, description="Solicitud de profesional no encontrada.")
    if cuenta["estado"] != "pendiente":
        abort(409, description="Solo se pueden rechazar solicitudes en estado pendiente.")

    ejecutar(
        "UPDATE cuentas SET estado = 'rechazado', motivo_rechazo = %s WHERE id = %s AND estado = 'pendiente'",
        (motivo, id_cuenta),
    )
    confirmar()

    correo.enviar(
        cuenta["email"],
        "Solicitud de registro rechazada en HealthSync",
        (
            f"Hola {cuenta['nombre']}.\n\n"
            f"Su solicitud de registro profesional no fue aprobada. Motivo: {motivo}"
        ),
    )
    return jsonify(mensaje="Solicitud rechazada y notificada por correo.", id=id_cuenta, estado="rechazado")
