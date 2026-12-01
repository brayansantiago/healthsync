"""Envío de correo seguro contra inyección de cabeceras SMTP (destino: Mailpit)."""
import logging
import smtplib
from email.message import EmailMessage

from flask import current_app

log = logging.getLogger(__name__)


def _sanitizar_cabecera(texto: str) -> str:
    return str(texto).replace("\r", " ").replace("\n", " ").strip()


def enviar(destinatario: str, asunto: str, cuerpo: str) -> bool:
    mensaje = EmailMessage()
    mensaje["From"] = _sanitizar_cabecera(current_app.config["MAIL_FROM"])
    mensaje["To"] = _sanitizar_cabecera(destinatario)
    mensaje["Subject"] = _sanitizar_cabecera(asunto)
    mensaje.set_content(str(cuerpo))
    try:
        with smtplib.SMTP(current_app.config["SMTP_HOST"], current_app.config["SMTP_PORT"], timeout=5) as smtp:
            smtp.send_message(mensaje)
        return True
    except (OSError, smtplib.SMTPException):
        log.exception("No se pudo enviar el correo '%s'", _sanitizar_cabecera(asunto))
        return False
