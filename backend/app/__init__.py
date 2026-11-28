"""Fábrica de la aplicación Flask endurecida para HealthSync."""
import logging

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from . import (
    db,
    rutas_admin,
    rutas_alertas,
    rutas_auth,
    rutas_consultas,
    rutas_creditos,
    rutas_generales,
    rutas_internas,
    rutas_referidos,
    rutas_wearables,
)
from .config import cargar_configuracion
from .seguridad import validar_csrf_peticion


def create_app() -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.update(cargar_configuracion())

    for modulo in (
        rutas_generales,
        rutas_auth,
        rutas_admin,
        rutas_referidos,
        rutas_wearables,
        rutas_consultas,
        rutas_alertas,
        rutas_creditos,
        rutas_internas,
    ):
        app.register_blueprint(modulo.bp)

    app.teardown_appcontext(db.cerrar)

    @app.before_request
    def proteger_csrf():
        validar_csrf_peticion()

    @app.after_request
    def cabeceras_seguridad(respuesta):
        respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
        respuesta.headers.setdefault("X-Frame-Options", "DENY")
        respuesta.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.path.startswith("/api/"):
            respuesta.headers.setdefault("Cache-Control", "no-store")

        origen = request.headers.get("Origin")
        permitidos = app.config.get("CORS_ALLOWED_ORIGINS", set())
        if origen and origen in permitidos:
            respuesta.headers["Access-Control-Allow-Origin"] = origen
            respuesta.headers["Vary"] = "Origin"
            respuesta.headers["Access-Control-Allow-Credentials"] = "true"
            respuesta.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRF-Token"
            respuesta.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        return respuesta

    @app.errorhandler(HTTPException)
    def error_http(error):
        return jsonify(error=error.description or error.name), error.code

    @app.errorhandler(Exception)
    def error_inesperado(_error):
        app.logger.exception("Error interno no controlado")
        return jsonify(error="Error interno del servidor."), 500

    return app
