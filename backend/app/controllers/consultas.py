"""Consultas médicas virtuales: agenda, cobro atómico en créditos, consentimiento y notas clínicas."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Blueprint, abort, jsonify, request

from ..services import correo
from ..models.db import confirmar, consultar, ejecutar, revertir
from ..services.seguridad import login_requerido, rol_requerido, usuario_actual
from ..utils.utilidades import ESQUEMAS_WEARABLE, a_numero, iso, parsear_fecha_hora

bp = Blueprint("consultas", __name__, url_prefix="/api/consultas")


def _serializar_consulta(c: dict) -> dict:
    return {
        "id": c["id"],
        "paciente_id": c["paciente_id"],
        "paciente_nombre": c.get("paciente_nombre"),
        "profesional_id": c["profesional_id"],
        "profesional_nombre": c.get("profesional_nombre"),
        "profesional_especialidad": c.get("profesional_especialidad"),
        "fecha_hora": iso(c["fecha_hora"]),
        "motivo": c["motivo"],
        "estado": c["estado"],
        "costo_creditos": a_numero(c["costo_creditos"]),
        "consentimiento_wearable": bool(c["consentimiento_wearable"]),
        "diagnostico_resumido": c.get("diagnostico_resumido"),
        "notas_clinicas": c.get("notas_clinicas"),
        "creado_en": iso(c["creado_en"]),
    }


@bp.get("")
@rol_requerido("paciente", "profesional")
def listar_consultas():
    actual = usuario_actual()
    if actual["rol"] == "paciente":
        filas = consultar(
            """
            SELECT c.*, pac.nombre AS paciente_nombre,
                   prof.nombre AS profesional_nombre, prof.especialidad AS profesional_especialidad
            FROM consultas c
            JOIN cuentas pac ON pac.id = c.paciente_id
            JOIN cuentas prof ON prof.id = c.profesional_id
            WHERE c.paciente_id = %s
            ORDER BY c.fecha_hora DESC, c.id DESC
            LIMIT 100
            """,
            (actual["id"],),
        )
    else:
        filas = consultar(
            """
            SELECT c.*, pac.nombre AS paciente_nombre,
                   prof.nombre AS profesional_nombre, prof.especialidad AS profesional_especialidad
            FROM consultas c
            JOIN cuentas pac ON pac.id = c.paciente_id
            JOIN cuentas prof ON prof.id = c.profesional_id
            WHERE c.profesional_id = %s
            ORDER BY c.fecha_hora DESC, c.id DESC
            LIMIT 100
            """,
            (actual["id"],),
        )
    return jsonify(consultas=[_serializar_consulta(f) for f in filas])


@bp.post("")
@rol_requerido("paciente")
def agendar_consulta():
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}

    try:
        profesional_id = int(datos.get("profesional_id"))
    except (TypeError, ValueError):
        abort(400, description="Debe seleccionar un profesional de salud válido.")

    if profesional_id == actual["id"]:
        abort(400, description="No puede agendar una consulta consigo mismo.")

    try:
        fecha_hora = parsear_fecha_hora(str(datos.get("fecha_hora", "")))
    except ValueError as err:
        abort(400, description=str(err))

    ahora_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    if fecha_hora < ahora_utc - timedelta(minutes=15) or fecha_hora > ahora_utc + timedelta(days=180):
        abort(400, description="La fecha de la consulta debe estar dentro de los próximos 180 días.")

    motivo = str(datos.get("motivo", "")).strip()
    if len(motivo) < 5 or len(motivo) > 300:
        abort(400, description="El motivo de la consulta debe tener entre 5 y 300 caracteres.")

    consentimiento = 1 if bool(datos.get("consentimiento_wearable", False)) else 0

    try:
        ids_ordenados = sorted([actual["id"], profesional_id])
        bloqueadas = consultar(
            """
            SELECT id, nombre, email, rol, estado, saldo_creditos, tarifa_consulta
            FROM cuentas
            WHERE id IN (%s, %s)
            ORDER BY id ASC
            FOR UPDATE
            """,
            (ids_ordenados[0], ids_ordenados[1]),
        )
        cuentas_map = {c["id"]: c for c in bloqueadas}
        paciente = cuentas_map.get(actual["id"])
        profesional = cuentas_map.get(profesional_id)

        if not profesional or profesional["rol"] != "profesional" or profesional["estado"] != "activo":
            revertir()
            abort(404, description="El profesional seleccionado no está disponible.")

        costo = Decimal(str(profesional["tarifa_consulta"])).quantize(Decimal("0.01"))
        saldo_paciente = Decimal(str(paciente["saldo_creditos"])).quantize(Decimal("0.01"))

        if saldo_paciente < costo:
            revertir()
            return jsonify(
                error=f"Saldo insuficiente. La consulta cuesta {costo} créditos y su saldo es {saldo_paciente}."
            ), 400

        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos - %s WHERE id = %s",
            (costo, paciente["id"]),
        )
        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos + %s WHERE id = %s",
            (costo, profesional["id"]),
        )
        consulta_id = ejecutar(
            """
            INSERT INTO consultas
                (paciente_id, profesional_id, fecha_hora, motivo, estado, costo_creditos, consentimiento_wearable)
            VALUES (%s, %s, %s, %s, 'agendada', %s, %s)
            """,
            (paciente["id"], profesional["id"], fecha_hora, motivo, costo, consentimiento),
        )
        ejecutar(
            """
            INSERT INTO transferencias_credito (origen_id, destino_id, monto, tipo, referencia_id, concepto)
            VALUES (%s, %s, %s, 'consulta', %s, %s)
            """,
            (
                paciente["id"],
                profesional["id"],
                costo,
                consulta_id,
                f"Pago de consulta virtual #{consulta_id}",
            ),
        )
        confirmar()
    except Exception:
        revertir()
        raise

    correo.enviar(
        paciente["email"],
        f"Consulta virtual confirmada #{consulta_id} — HealthSync",
        (
            f"Hola {paciente['nombre']}.\n\n"
            f"Su consulta con {profesional['nombre']} ha sido agendada para {fecha_hora.isoformat()}.\n"
            f"Costo descontado: {costo} créditos.\n"
            f"Consentimiento de acceso a métricas wearable: {'Autorizado' if consentimiento else 'No autorizado'}."
        ),
    )
    correo.enviar(
        profesional["email"],
        f"Nueva consulta virtual agendada #{consulta_id} — HealthSync",
        (
            f"Hola {profesional['nombre']}.\n\n"
            f"El paciente {paciente['nombre']} agendó una consulta para {fecha_hora.isoformat()}.\n"
            f"Motivo: {motivo}\nCréditos acreditados: {costo}."
        ),
    )

    return jsonify(
        mensaje="Consulta agendada y pagada correctamente.",
        id=consulta_id,
        costo_creditos=float(costo),
        saldo_restante=float(saldo_paciente - costo),
    ), 201


@bp.patch("/<int:id_consulta>/consentimiento")
@rol_requerido("paciente")
def actualizar_consentimiento(id_consulta):
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}
    if "consentimiento_wearable" not in datos or not isinstance(datos["consentimiento_wearable"], bool):
        abort(400, description="Debe indicar 'consentimiento_wearable' como valor booleano.")

    consulta = consultar(
        "SELECT id, paciente_id, estado FROM consultas WHERE id = %s",
        (id_consulta,),
        uno=True,
    )
    if not consulta or consulta["paciente_id"] != actual["id"]:
        abort(404, description="Consulta no encontrada.")
    if consulta["estado"] == "cancelada":
        abort(409, description="No puede modificar el consentimiento de una consulta cancelada.")

    nuevo_valor = 1 if datos["consentimiento_wearable"] else 0
    ejecutar(
        "UPDATE consultas SET consentimiento_wearable = %s WHERE id = %s",
        (nuevo_valor, id_consulta),
    )
    confirmar()
    return jsonify(
        mensaje="Consentimiento actualizado.",
        consentimiento_wearable=bool(nuevo_valor),
    )


@bp.get("/<int:id_consulta>/metricas-paciente")
@rol_requerido("profesional")
def ver_metricas_paciente_consulta(id_consulta):
    actual = usuario_actual()
    consulta = consultar(
        """
        SELECT c.id, c.paciente_id, c.profesional_id, c.estado, c.consentimiento_wearable, p.nombre AS paciente_nombre
        FROM consultas c
        JOIN cuentas p ON p.id = c.paciente_id
        WHERE c.id = %s
        """,
        (id_consulta,),
        uno=True,
    )
    if not consulta or consulta["profesional_id"] != actual["id"]:
        abort(403, description="No tiene permisos para acceder a esta consulta.")
    if consulta["estado"] == "cancelada":
        abort(403, description="No puede consultar métricas en una cita cancelada.")
    if not consulta["consentimiento_wearable"]:
        abort(403, description="El paciente no ha otorgado consentimiento para ver sus métricas wearable.")

    filas = consultar(
        """
        SELECT id, esquema, valor, unidad, medido_en
        FROM metricas_wearable
        WHERE paciente_id = %s
        ORDER BY medido_en DESC, id DESC
        LIMIT 80
        """,
        (consulta["paciente_id"],),
    )
    resumen = {}
    for esq in ESQUEMAS_WEARABLE:
        ultima = consultar(
            """
            SELECT valor, unidad, medido_en
            FROM metricas_wearable
            WHERE paciente_id = %s AND esquema = %s
            ORDER BY medido_en DESC, id DESC
            LIMIT 1
            """,
            (consulta["paciente_id"], esq),
            uno=True,
        )
        if ultima:
            resumen[esq] = {
                "valor": a_numero(ultima["valor"]),
                "unidad": ultima["unidad"],
                "medido_en": iso(ultima["medido_en"]),
            }

    return jsonify(
        paciente_nombre=consulta["paciente_nombre"],
        resumen=resumen,
        metricas=[
            {
                "id": m["id"],
                "esquema": m["esquema"],
                "valor": a_numero(m["valor"]),
                "unidad": m["unidad"],
                "medido_en": iso(m["medido_en"]),
            }
            for m in filas
        ],
    )


@bp.patch("/<int:id_consulta>/atender")
@rol_requerido("profesional")
def atender_consulta(id_consulta):
    actual = usuario_actual()
    datos = request.get_json(silent=True) or {}

    consulta = consultar(
        """
        SELECT c.id, c.paciente_id, c.profesional_id, c.estado, p.nombre AS paciente_nombre, p.email AS paciente_email
        FROM consultas c
        JOIN cuentas p ON p.id = c.paciente_id
        WHERE c.id = %s
        """,
        (id_consulta,),
        uno=True,
    )
    if not consulta or consulta["profesional_id"] != actual["id"]:
        abort(403, description="No está autorizado para atender esta consulta.")
    if consulta["estado"] not in ("agendada", "en_curso"):
        abort(409, description="Solo se pueden atender consultas agendadas o en curso.")

    diagnostico = str(datos.get("diagnostico_resumido", "")).strip()
    notas = str(datos.get("notas_clinicas", "")).strip()
    nuevo_estado = str(datos.get("estado", "completada")).strip().lower()

    if nuevo_estado not in ("en_curso", "completada"):
        abort(400, description="El estado debe ser 'en_curso' o 'completada'.")
    if nuevo_estado == "completada" and (len(diagnostico) < 3 or len(notas) < 5):
        abort(400, description="Para completar la consulta debe registrar diagnóstico resumido y notas clínicas.")
    if len(diagnostico) > 300 or len(notas) > 4000:
        abort(400, description="El diagnóstico o las notas clínicas superan la longitud máxima permitida.")

    ejecutar(
        """
        UPDATE consultas
        SET diagnostico_resumido = %s, notas_clinicas = %s, estado = %s
        WHERE id = %s
        """,
        (diagnostico or None, notas or None, nuevo_estado, id_consulta),
    )
    confirmar()

    if nuevo_estado == "completada":
        correo.enviar(
            consulta["paciente_email"],
            f"Consulta virtual #{id_consulta} completada — HealthSync",
            (
                f"Hola {consulta['paciente_nombre']}.\n\n"
                f"El profesional {actual['nombre']} ha finalizado su consulta #{id_consulta}.\n"
                f"Diagnóstico resumido: {diagnostico}\n"
                "Puede revisar las notas clínicas completas en su historial de consultas."
            ),
        )

    return jsonify(mensaje="Consulta actualizada correctamente.", estado=nuevo_estado)


@bp.post("/<int:id_consulta>/cancelar")
@login_requerido
def cancelar_consulta(id_consulta):
    actual = usuario_actual()
    try:
        consulta = consultar(
            "SELECT * FROM consultas WHERE id = %s FOR UPDATE",
            (id_consulta,),
            uno=True,
        )
        if not consulta or actual["id"] not in (consulta["paciente_id"], consulta["profesional_id"]):
            revertir()
            abort(403, description="No está autorizado para cancelar esta consulta.")
        if consulta["estado"] != "agendada":
            revertir()
            abort(409, description="Solo se pueden cancelar consultas en estado agendada.")
        if consulta["fecha_hora"] <= datetime.now(timezone.utc).replace(tzinfo=None):
            revertir()
            abort(409, description="No se puede cancelar una consulta cuya hora ya pasó.")

        ids_ordenados = sorted([consulta["paciente_id"], consulta["profesional_id"]])
        cuentas = {
            c["id"]: c
            for c in consultar(
                "SELECT id, nombre, email, saldo_creditos FROM cuentas WHERE id IN (%s, %s) ORDER BY id ASC FOR UPDATE",
                (ids_ordenados[0], ids_ordenados[1]),
            )
        }
        paciente = cuentas[consulta["paciente_id"]]
        profesional = cuentas[consulta["profesional_id"]]
        costo = Decimal(str(consulta["costo_creditos"])).quantize(Decimal("0.01"))

        if Decimal(str(profesional["saldo_creditos"])) < costo:
            revertir()
            return jsonify(error="No es posible procesar el reembolso en este momento."), 409

        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos - %s WHERE id = %s",
            (costo, profesional["id"]),
        )
        ejecutar(
            "UPDATE cuentas SET saldo_creditos = saldo_creditos + %s WHERE id = %s",
            (costo, paciente["id"]),
        )
        ejecutar("UPDATE consultas SET estado = 'cancelada' WHERE id = %s", (id_consulta,))
        ejecutar(
            """
            INSERT INTO transferencias_credito (origen_id, destino_id, monto, tipo, referencia_id, concepto)
            VALUES (%s, %s, %s, 'reembolso', %s, %s)
            """,
            (
                profesional["id"],
                paciente["id"],
                costo,
                id_consulta,
                f"Reembolso por cancelación de consulta #{id_consulta}",
            ),
        )
        confirmar()
    except Exception:
        revertir()
        raise

    correo.enviar(
        paciente["email"],
        f"Consulta #{id_consulta} cancelada y reembolsada — HealthSync",
        f"Hola {paciente['nombre']}.\n\nLa consulta #{id_consulta} fue cancelada y se reembolsaron {costo} créditos a su saldo.",
    )
    correo.enviar(
        profesional["email"],
        f"Consulta #{id_consulta} cancelada — HealthSync",
        f"Hola {profesional['nombre']}.\n\nLa consulta #{id_consulta} con {paciente['nombre']} fue cancelada.",
    )
    return jsonify(mensaje="Consulta cancelada y créditos reembolsados correctamente.")
