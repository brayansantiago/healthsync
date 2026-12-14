"""Registro, inicio y cierre de sesión endurecidos para HealthSync."""
import re
from decimal import Decimal

from flask import Blueprint, abort, current_app, jsonify, request, session

from ..services import correo
from ..services.archivos import guardar_tarjeta_upload
from ..models.db import confirmar, consultar, ejecutar, revertir
from ..services.seguridad import (
    asegurar_csrf_token,
    generar_id_sesion,
    hash_password,
    ip_cliente,
    login_requerido,
    revocar_sesion,
    usuario_actual,
    validar_politica_password,
    verificar_password,
    verificar_rate_limit,
)
from ..services.referidos import acreditar_referido_si_aplica
from ..utils.utilidades import (
    generar_codigo_referido,
    parsear_decimal,
    parsear_fecha_nacimiento,
    serializar_cuenta,
)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

PATRON_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _datos_peticion() -> dict:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


@bp.post("/registro")
def registro():
    if not verificar_rate_limit(f"registro:{ip_cliente()}", max_intentos=15, ventana_segundos=300):
        return jsonify(error="Demasiados intentos de registro. Intente nuevamente en unos minutos."), 429

    datos = _datos_peticion()
    nombre = str(datos.get("nombre", "")).strip()
    email = str(datos.get("email", "")).strip().lower()
    password = str(datos.get("password", ""))
    rol = str(datos.get("rol", "")).strip().lower()
    codigo_referido_usado = str(datos.get("codigo_referido", "")).strip().upper()

    if len(nombre) < 2 or len(nombre) > 120:
        abort(400, description="El nombre debe tener entre 2 y 120 caracteres.")
    if not email or len(email) > 254 or not PATRON_EMAIL.fullmatch(email):
        abort(400, description="Ingrese un correo electrónico válido.")

    error_pw = validar_politica_password(password)
    if error_pw:
        abort(400, description=error_pw)

    try:
        fecha_nacimiento = parsear_fecha_nacimiento(str(datos.get("fecha_nacimiento", "")))
    except ValueError as err:
        abort(400, description=str(err))

    roles_caso = current_app.config["CASO"]["roles"]
    info_rol = roles_caso.get(rol)
    if not info_rol or not info_rol.get("registro_publico"):
        abort(400, description="Tipo de cuenta no válido para registro público.")

    especialidad = None
    tarifa_consulta = Decimal("50.00")
    archivo_tarjeta = None
    mime_tarjeta = None

    if rol == "profesional":
        especialidad = str(datos.get("especialidad", "")).strip()
        if len(especialidad) < 2 or len(especialidad) > 100:
            abort(400, description="La especialidad profesional es obligatoria (2 a 100 caracteres).")
        tarifa_cruda = datos.get("tarifa_consulta")
        if tarifa_cruda not in (None, ""):
            try:
                tarifa_consulta = parsear_decimal(
                    tarifa_cruda,
                    "tarifa_consulta",
                    minimo=Decimal("1.00"),
                    maximo=Decimal("10000.00"),
                )
            except ValueError as err:
                abort(400, description=str(err))

        archivo = request.files.get("tarjeta_profesional")
        if not archivo or not archivo.filename:
            abort(400, description="Los profesionales deben adjuntar la foto de su tarjeta profesional.")
        try:
            archivo_tarjeta, mime_tarjeta = guardar_tarjeta_upload(archivo)
        except ValueError as err:
            abort(400, description=str(err))

    if consultar("SELECT id FROM cuentas WHERE email = %s", (email,), uno=True):
        return jsonify(error="El correo electrónico ya se encuentra registrado."), 409

    referido_por_id = None
    if codigo_referido_usado:
        referidor = consultar(
            "SELECT id FROM cuentas WHERE codigo_referido = %s AND estado = 'activo'",
            (codigo_referido_usado,),
            uno=True,
        )
        if not referidor:
            abort(400, description="El código de referido ingresado no es válido.")
        referido_por_id = referidor["id"]

    estado = "pendiente" if info_rol.get("requiere_aprobacion") else "activo"
    codigo_propio = generar_codigo_referido()

    try:
        nuevo_id = ejecutar(
            """
            INSERT INTO cuentas (
                nombre, email, password_hash, rol, estado,
                fecha_nacimiento, especialidad, tarifa_consulta,
                tarjeta_profesional_archivo, tarjeta_profesional_mime,
                saldo_creditos, codigo_referido, referido_por_id
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                nombre,
                email,
                hash_password(password),
                rol,
                estado,
                fecha_nacimiento,
                especialidad,
                tarifa_consulta,
                archivo_tarjeta,
                mime_tarjeta,
                Decimal("0.00"),
                codigo_propio,
                referido_por_id,
            ),
        )
        if estado == "activo":
            acreditar_referido_si_aplica(nuevo_id)
        confirmar()
    except Exception:
        revertir()
        raise

    texto = (
        "Su cuenta profesional fue creada y quedó pendiente de validación por un administrador."
        if estado == "pendiente"
        else "Su cuenta fue creada y ya puede iniciar sesión en HealthSync."
    )
    correo.enviar(
        email,
        "Registro recibido en HealthSync",
        f"Hola {nombre}.\n\n{texto}\nSu código de referido personal es: {codigo_propio}",
    )
    return jsonify(mensaje=texto, estado=estado, codigo_referido=codigo_propio), 201


@bp.post("/ingresar")
def ingresar():
    datos = _datos_peticion()
    email = str(datos.get("email", "")).strip().lower()
    password = str(datos.get("password", ""))

    ip = ip_cliente()
    if not verificar_rate_limit(f"login-ip:{ip}", max_intentos=30, ventana_segundos=300):
        return jsonify(error="Demasiados intentos de inicio de sesión. Espere unos minutos."), 429

    clave_rl = f"login:{ip}:{email}"
    if not verificar_rate_limit(clave_rl, max_intentos=12, ventana_segundos=300):
        return jsonify(error="Demasiados intentos de inicio de sesión. Espere unos minutos."), 429

    cuenta = consultar(
        """
        SELECT id, nombre, email, rol, estado, fecha_nacimiento, especialidad,
               tarifa_consulta, tarjeta_profesional_archivo, saldo_creditos,
               codigo_referido, puntos_referido, premium_hasta, motivo_rechazo,
               creado_en, password_hash
        FROM cuentas
        WHERE email = %s
        """,
        (email,),
        uno=True,
    )
    if not cuenta or not verificar_password(cuenta["password_hash"], password):
        return jsonify(error="Correo o contraseña incorrectos."), 401

    if cuenta["estado"] == "pendiente":
        return jsonify(error="Su cuenta está pendiente de validación por un administrador."), 403
    if cuenta["estado"] != "activo":
        return jsonify(error="Su cuenta no se encuentra activa."), 403

    session.clear()
    session.permanent = True
    session["id_cuenta"] = cuenta["id"]
    session["sid"] = generar_id_sesion()
    csrf_token = asegurar_csrf_token()

    return jsonify(usuario=serializar_cuenta(cuenta), csrf_token=csrf_token)


@bp.post("/salir")
def salir():
    sid = session.get("sid")
    id_cuenta = session.get("id_cuenta")
    if sid and id_cuenta:
        revocar_sesion(sid, id_cuenta)
    session.clear()
    return jsonify(mensaje="Sesión cerrada correctamente.")


@bp.get("/yo")
@login_requerido
def yo():
    return jsonify(usuario=serializar_cuenta(usuario_actual()), csrf_token=asegurar_csrf_token())
