"""Simulador local de la API de Open mHealth para HealthSync.

- /openmhealth/v1/dataPoints entrega datos de wearables con una estructura inspirada
  en los esquemas de Open mHealth (heart-rate, step-count, oxygen-saturation, sleep-duration).

Los datos son deterministas por usuario y métrica. Cerca del 5 % de las lecturas salen
deliberadamente fuera de rango para probar el sistema de alertas programadas.
"""
import hashlib
import hmac
import os
import random
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request

if os.environ.get("APP_ENV", "development").strip().lower() == "production":
    raise RuntimeError("mock-api no debe ejecutarse en entornos de producción.")

app = Flask(__name__)

METRICAS = {
    "heart-rate": ("heart_rate", "beats/min", 58, 105, 138),
    "step-count": ("step_count", "steps", 2000, 11000, 0),
    "oxygen-saturation": ("oxygen_saturation", "%", 94, 99, 86),
    "sleep-duration": ("sleep_duration", "h", 5, 9, 2),
}


def error(codigo: int, mensaje: str):
    return jsonify(error={"code": codigo, "message": mensaje}), codigo


@app.before_request
def exigir_llave():
    if os.environ.get("APP_ENV", "development").strip().lower() == "production":
        return error(403, "Simulador deshabilitado en producción.")
    if request.path == "/salud":
        return None
    esperado = os.environ.get("EXTERNAL_API_KEY", "").strip()
    encabezado = request.headers.get("Authorization", "")
    if not esperado or not encabezado.startswith("Bearer "):
        return error(401, "Encabezado Authorization: Bearer <llave> inválido o ausente.")
    recibido = encabezado[len("Bearer "):]
    if not recibido or not hmac.compare_digest(esperado, recibido):
        return error(401, "Token Bearer inválido.")
    return None


@app.get("/salud")
def salud():
    return jsonify(estado="ok")


@app.get("/openmhealth/v1/dataPoints")
def puntos_de_datos():
    esquema = request.args.get("schema", "")
    usuario = request.args.get("usuario", "")
    try:
        dias = min(max(int(request.args.get("dias", "1")), 1), 30)
    except ValueError:
        return error(400, "'dias' debe ser un entero entre 1 y 30.")
    if esquema not in METRICAS:
        return error(400, f"Esquema no soportado. Use uno de: {', '.join(METRICAS)}.")
    if not usuario or len(usuario) > 64:
        return error(400, "Parámetro 'usuario' obligatorio.")

    campo, unidad, minimo, maximo, atipico = METRICAS[esquema]
    semilla = int(hashlib.sha256(f"{usuario}:{esquema}".encode()).hexdigest()[:16], 16)
    azar = random.Random(semilla)
    por_dia = 24 if esquema in ("heart-rate", "oxygen-saturation") else 1
    ahora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    puntos = []
    for i in range(dias * por_dia):
        momento = ahora - timedelta(hours=i) if por_dia == 24 else ahora - timedelta(days=i)
        valor = atipico if azar.random() < 0.05 else azar.randint(minimo, maximo)
        puntos.append(
            {
                "header": {
                    "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{usuario}:{esquema}:{momento.isoformat()}")),
                    "creation_date_time": momento.isoformat(),
                    "schema_id": {"namespace": "omh", "name": esquema, "version": "simulado"},
                },
                "body": {
                    campo: {"value": valor, "unit": unidad},
                    "effective_time_frame": {"date_time": momento.isoformat()},
                },
            }
        )
    return jsonify(puntos)
