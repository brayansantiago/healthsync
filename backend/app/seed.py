"""Datos semilla idempotentes para HealthSync (cuentas, wearables, métricas, consultas, alertas y créditos)."""
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import mysql.connector

from .services.archivos import generar_png_ejemplo, guardar_tarjeta_bytes
from .config import cargar_caso, parametros_db
from .services.seguridad import hash_password
from .utils.utilidades import generar_codigo_referido


def conectar(intentos: int = 30):
    for intento in range(1, intentos + 1):
        try:
            return mysql.connector.connect(**parametros_db(), autocommit=False)
        except mysql.connector.Error as error:
            print(f"[seed] Base de datos no disponible (intento {intento}): {error}", flush=True)
            time.sleep(2)
    raise SystemExit("[seed] No fue posible conectarse a la base de datos.")


def asegurar_cuenta(
    cursor,
    upload_dir: Path,
    nombre: str,
    email: str,
    password: str,
    rol: str,
    estado: str = "activo",
    fecha_nacimiento: str | None = None,
    especialidad: str | None = None,
    tarifa_consulta: float = 50.0,
    saldo_creditos: float = 0.0,
    codigo_referido: str | None = None,
    puntos_referido: int = 0,
    generar_tarjeta: bool = False,
) -> tuple[int, bool]:
    email_norm = email.strip().lower()
    cursor.execute("SELECT id FROM cuentas WHERE email = %s", (email_norm,))
    fila = cursor.fetchone()
    if fila:
        return fila[0], False

    archivo_tarjeta = None
    mime_tarjeta = None
    if generar_tarjeta:
        archivo_tarjeta, mime_tarjeta = guardar_tarjeta_bytes(generar_png_ejemplo(), upload_dir)

    codigo = codigo_referido or generar_codigo_referido()
    cursor.execute(
        """
        INSERT INTO cuentas (
            nombre, email, password_hash, rol, estado,
            fecha_nacimiento, especialidad, tarifa_consulta,
            tarjeta_profesional_archivo, tarjeta_profesional_mime,
            saldo_creditos, codigo_referido, puntos_referido
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            nombre,
            email_norm,
            hash_password(password),
            rol,
            estado,
            fecha_nacimiento,
            especialidad,
            Decimal(str(tarifa_consulta)).quantize(Decimal("0.01")),
            archivo_tarjeta,
            mime_tarjeta,
            Decimal(str(saldo_creditos)).quantize(Decimal("0.01")),
            codigo,
            int(puntos_referido),
        ),
    )
    nuevo_id = cursor.lastrowid
    if saldo_creditos > 0:
        cursor.execute(
            """
            INSERT INTO transferencias_credito (origen_id, destino_id, monto, tipo, concepto)
            VALUES (NULL, %s, %s, 'inicial', 'Saldo inicial de prueba')
            """,
            (nuevo_id, Decimal(str(saldo_creditos)).quantize(Decimal("0.01"))),
        )
    return nuevo_id, True


def sembrar_modulos_healthsync(cursor, ids_por_email: dict[str, int]) -> None:
    pac1 = ids_por_email.get("paciente1@healthsync.test")
    pac2 = ids_por_email.get("paciente2@healthsync.test")
    prof1 = ids_por_email.get("profesional1@healthsync.test")
    prof2 = ids_por_email.get("profesional2@healthsync.test")
    if not (pac1 and pac2 and prof1 and prof2):
        return

    cursor.execute(
        "UPDATE cuentas SET referido_por_id = %s WHERE id = %s AND referido_por_id IS NULL",
        (pac1, pac2),
    )
    cursor.execute(
        "INSERT IGNORE INTO referidos_recompensados (referidor_id, referido_id, puntos_otorgados) VALUES (%s, %s, 100)",
        (pac1, pac2),
    )

    cursor.execute(
        """
        INSERT IGNORE INTO dispositivos_wearable (paciente_id, nombre_dispositivo, fabricante, identificador_externo, activo)
        VALUES (%s, 'VitalSync Watch Pro', 'HealthWear', 'HW-PAC1-001', 1),
               (%s, 'PulseFit Band 4', 'BioTrack', 'BT-PAC2-001', 1)
        """,
        (pac1, pac2),
    )
    cursor.execute("SELECT id FROM dispositivos_wearable WHERE paciente_id = %s AND identificador_externo = 'HW-PAC1-001'", (pac1,))
    disp1_row = cursor.fetchone()
    disp1 = disp1_row[0] if disp1_row else None

    ahora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    metricas_demo = [
        (pac1, disp1, "heart-rate", Decimal("132.00"), "beats/min", ahora - timedelta(hours=3), "seed-hr-01"),
        (pac1, disp1, "heart-rate", Decimal("76.00"), "beats/min", ahora - timedelta(hours=1), "seed-hr-02"),
        (pac1, disp1, "step-count", Decimal("6840.00"), "steps", ahora - timedelta(hours=2), "seed-sc-01"),
        (pac1, disp1, "oxygen-saturation", Decimal("98.00"), "%", ahora - timedelta(hours=1), "seed-ox-01"),
        (pac1, disp1, "sleep-duration", Decimal("7.50"), "h", ahora - timedelta(hours=6), "seed-sl-01"),
    ]
    for fila in metricas_demo:
        cursor.execute(
            """
            INSERT IGNORE INTO metricas_wearable
                (paciente_id, dispositivo_id, esquema, valor, unidad, medido_en, external_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            fila,
        )

    cursor.execute("SELECT COUNT(*) FROM consultas WHERE paciente_id = %s", (pac1,))
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            """
            INSERT INTO consultas (
                paciente_id, profesional_id, fecha_hora, motivo, estado,
                costo_creditos, consentimiento_wearable, diagnostico_resumido, notas_clinicas
            )
            VALUES
                (%s, %s, %s, 'Control cardiovascular preventivo', 'completada',
                 60.00, 1, 'Frecuencia cardíaca en rango normal en reposo',
                 'Se revisaron métricas de wearable. Mantener actividad aeróbica moderada y seguimiento en 30 días.'),
                (%s, %s, %s, 'Revisión general de sueño y oxigenación', 'agendada',
                 45.00, 1, NULL, NULL)
            """,
            (
                pac1,
                prof1,
                ahora - timedelta(days=5),
                pac1,
                prof2,
                ahora + timedelta(days=2),
            ),
        )

    cursor.execute("SELECT COUNT(*) FROM alertas_configuradas WHERE paciente_id = %s", (pac1,))
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            """
            INSERT INTO alertas_configuradas (
                paciente_id, esquema, operador, umbral, activa, notificar_profesional, profesional_id
            )
            VALUES (%s, 'heart-rate', 'mayor_que', 120.00, 1, 1, %s)
            """,
            (pac1, prof1),
        )


def _obtener_secreto_obligatorio(nombre_var: str) -> str:
    """Exige una credencial externa no vacía y robusta (sin contraseñas fijas en código)."""
    valor = os.environ.get(nombre_var, "").strip()
    if len(valor) < 12 or valor.lower().startswith(("cambiar", "placeholder")):
        raise SystemExit(
            f"[seed] Variable de entorno {nombre_var} ausente o insegura "
            "(debe definirse externamente con al menos 12 caracteres y sin valores de ejemplo)."
        )
    return valor


def main() -> int:
    entorno = os.environ.get("APP_ENV", "production").strip().lower()
    permitir_seed = os.environ.get("ALLOW_SEED", "false").strip().lower() == "true"
    if entorno == "production" and not permitir_seed:
        raise SystemExit(
            "[seed] Ejecución automática de datos semilla deshabilitada en producción "
            "(defina APP_ENV=development en entorno local o ALLOW_SEED=true de forma explícita)."
        )

    caso = cargar_caso()
    seed_password = _obtener_secreto_obligatorio("SEED_PASSWORD")
    admin_password = _obtener_secreto_obligatorio("ADMIN_PASSWORD")
    upload_dir = Path(os.environ.get("UPLOAD_DIR", "/var/lib/healthsync/uploads")).resolve()

    conn = conectar()
    cursor = conn.cursor()
    try:
        creadas = 0
        ids_por_email: dict[str, int] = {}

        admin_email = os.environ.get("ADMIN_EMAIL", "admin@healthsync.test")
        admin_id, nueva = asegurar_cuenta(
            cursor,
            upload_dir,
            nombre="Administrador HealthSync",
            email=admin_email,
            password=admin_password,
            rol="admin",
            estado="activo",
            codigo_referido="HS-ADMIN001",
        )
        ids_por_email[admin_email.lower()] = admin_id
        creadas += int(nueva)

        for cuenta in caso.get("cuentas_prueba", []):
            cid, nueva = asegurar_cuenta(
                cursor,
                upload_dir,
                nombre=cuenta["nombre"],
                email=cuenta["email"],
                password=seed_password,
                rol=cuenta["rol"],
                estado=cuenta.get("estado", "activo"),
                fecha_nacimiento=cuenta.get("fecha_nacimiento"),
                especialidad=cuenta.get("especialidad"),
                tarifa_consulta=float(cuenta.get("tarifa_consulta", 50.0)),
                saldo_creditos=float(cuenta.get("saldo_creditos", 0.0)),
                codigo_referido=cuenta.get("codigo_referido"),
                puntos_referido=int(cuenta.get("puntos_referido", 0)),
                generar_tarjeta=bool(cuenta.get("generar_tarjeta", False)),
            )
            ids_por_email[cuenta["email"].lower()] = cid
            creadas += int(nueva)

        if caso["clave"] == "healthsync":
            sembrar_modulos_healthsync(cursor, ids_por_email)

        conn.commit()
        print(f"[seed] Caso '{caso['clave']}': {creadas} cuenta(s) nueva(s) y datos semilla listos.", flush=True)
        return 0
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
