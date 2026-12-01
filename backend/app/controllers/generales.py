"""Rutas generales: salud, configuración, directorio de profesionales, perfil y archivos seguros."""
from decimal import Decimal

from flask import Blueprint, abort, current_app, jsonify, request, send_file

from ..services.archivos import ruta_tarjeta_segura
from ..models.db import confirmar, consultar, ejecutar
from ..services.seguridad import login_requerido, usuario_actual
from ..utils.utilidades import (
    ESQUEMAS_WEARABLE,
    a_numero,
    parsear_decimal,
    parsear_fecha_nacimiento,
    serializar_cuenta,
)

bp = Blueprint("general", __name__, url_prefix="/api")


@bp.get("/salud")
def salud():
    consultar("SELECT 1 AS ok", uno=True)
    return jsonify(estado="ok")


@bp.get("/config")
def config_publica():
    caso = current_app.config["CASO"]
    return jsonify(
        caso=caso["clave"],
        nombre=caso["nombre"],
        roles=caso["roles"],
        esquemas_wearable=list(ESQUEMAS_WEARABLE),
        puntos_por_referido=current_app.config["PUNTOS_POR_REFERIDO"],
        puntos_por_mes_premium=current_app.config["PUNTOS_POR_MES_PREMIUM"],
    )


@bp.get("/directorio")
def directorio():
    """Lista profesionales activos (búsqueda parametrizada por nombre o especialidad)."""
    termino = str(request.args.get("q", "")).strip()[:100]
    patron = f"%{termino}%"
    filas = consultar(
        """
        SELECT id, nombre, rol, especialidad, tarifa_consulta
        FROM cuentas
        WHERE estado = 'activo'
          AND rol = 'profesional'
          AND (nombre LIKE %s OR COALESCE(especialidad, '') LIKE %s)
        ORDER BY nombre ASC
        LIMIT 100
        """,
        (patron, patron),
    )
    resultados = [
        {
            "id": fila["id"],
            "nombre": fila["nombre"],
            "rol": fila["rol"],
            "especialidad": fila["especialidad"] or "Medicina general",
            "tarifa_consulta": a_numero(fila["tarifa_consulta"]),
        }
        for fila in filas
    ]
    return jsonify(resultados=resultados)


@bp.get("/cuentas/<int:id_cuenta>")
@login_requerido
def ver_cuenta(id_cuenta):
    actual = usuario_actual()
    if actual["id"] != id_cuenta and actual["rol"] != "admin":
        abort(403, description="No está autorizado para consultar este perfil.")
    cuenta = consultar(
        """
        SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
               tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
               codigo_referido, puntos_referido, premium_hasta, motivo_rechazo, creado_en
        FROM cuentas
        WHERE id = %s
        """,
        (id_cuenta,),
        uno=True,
    )
    if not cuenta:
        abort(404, description="Cuenta no encontrada.")
    return jsonify(cuenta=serializar_cuenta(cuenta))


@bp.put("/cuentas/<int:id_cuenta>")
@login_requerido
def actualizar_cuenta(id_cuenta):
    actual = usuario_actual()
    if actual["id"] != id_cuenta:
        abort(403, description="Solo puede modificar su propio perfil.")

    datos = request.get_json(silent=True) or {}
    if not isinstance(datos, dict) or not datos:
        abort(400, description="No hay datos para actualizar.")

    campos_permitidos = {"nombre", "fecha_nacimiento"}
    if actual["rol"] == "profesional":
        campos_permitidos.update({"especialidad", "tarifa_consulta"})
    if not any(k in campos_permitidos for k in datos):
        abort(400, description="Ninguno de los campos enviados es editable.")

    nombre = actual["nombre"]
    if "nombre" in datos:
        nombre = str(datos["nombre"]).strip()
        if len(nombre) < 2 or len(nombre) > 120:
            abort(400, description="El nombre debe tener entre 2 y 120 caracteres.")

    fecha_nac = actual["fecha_nacimiento"]
    if "fecha_nacimiento" in datos and datos["fecha_nacimiento"]:
        try:
            fecha_nac = parsear_fecha_nacimiento(str(datos["fecha_nacimiento"]))
        except ValueError as err:
            abort(400, description=str(err))

    especialidad = actual["especialidad"]
    tarifa = actual["tarifa_consulta"]
    if actual["rol"] == "profesional":
        if "especialidad" in datos:
            especialidad = str(datos["especialidad"]).strip()
            if len(especialidad) < 2 or len(especialidad) > 100:
                abort(400, description="La especialidad debe tener entre 2 y 100 caracteres.")
        if "tarifa_consulta" in datos:
            try:
                tarifa = parsear_decimal(
                    datos["tarifa_consulta"],
                    "tarifa_consulta",
                    minimo=Decimal("1.00"),
                    maximo=Decimal("10000.00"),
                )
            except ValueError as err:
                abort(400, description=str(err))

    ejecutar(
        """
        UPDATE cuentas
        SET nombre = %s, fecha_nacimiento = %s, especialidad = %s, tarifa_consulta = %s
        WHERE id = %s
        """,
        (nombre, fecha_nac, especialidad, tarifa, id_cuenta),
    )
    confirmar()

    cuenta_nueva = consultar(
        """
        SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
               tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
               codigo_referido, puntos_referido, premium_hasta, motivo_rechazo, creado_en
        FROM cuentas
        WHERE id = %s
        """,
        (id_cuenta,),
        uno=True,
    )
    return jsonify(cuenta=serializar_cuenta(cuenta_nueva))


@bp.get("/archivos/tarjeta/<int:id_cuenta>")
@login_requerido
def ver_tarjeta_profesional(id_cuenta):
    actual = usuario_actual()
    if actual["rol"] != "admin" and actual["id"] != id_cuenta:
        abort(403, description="No tiene permisos para ver esta tarjeta profesional.")

    cuenta = consultar(
        "SELECT id, tarjeta_profesional_archivo, tarjeta_profesional_mime FROM cuentas WHERE id = %s",
        (id_cuenta,),
        uno=True,
    )
    if not cuenta or not cuenta["tarjeta_profesional_archivo"]:
        abort(404, description="Tarjeta profesional no disponible.")

    ruta = ruta_tarjeta_segura(cuenta["tarjeta_profesional_archivo"])
    if ruta is None:
        abort(404, description="Archivo de tarjeta profesional no encontrado.")

    respuesta = send_file(
        ruta,
        mimetype=cuenta["tarjeta_profesional_mime"] or "image/png",
        as_attachment=False,
        max_age=0,
    )
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return respuesta
