"""Cliente HTTP endurecido contra SSRF para consumir únicamente la API externa configurada."""
from urllib.parse import urlparse

import requests
from flask import current_app


class ErrorApiExterna(RuntimeError):
    pass


def _encabezados() -> dict:
    encabezados = {"Accept": "application/json"}
    llave = current_app.config["EXTERNAL_API_KEY"]
    if llave:
        encabezados["Authorization"] = f"Bearer {llave}"
    return encabezados


def url_segura(ruta_relativa: str) -> str:
    """Construye una URL únicamente bajo EXTERNAL_API_BASE_URL (previene SSRF)."""
    ruta = (ruta_relativa or "").strip()
    if not ruta or "://" in ruta or ruta.startswith("//") or ".." in ruta:
        raise ErrorApiExterna("Ruta de API externa no permitida.")
    base = current_app.config["EXTERNAL_API_BASE_URL"]
    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ErrorApiExterna("Configuración inválida de EXTERNAL_API_BASE_URL.")
    return f"{base}/{ruta.lstrip('/')}"


def get_ruta(ruta_relativa: str, params: dict | None = None) -> requests.Response:
    direccion = url_segura(ruta_relativa)
    try:
        return requests.get(
            direccion,
            params=params,
            headers=_encabezados(),
            timeout=15,
            allow_redirects=False,
        )
    except requests.RequestException as error:
        raise ErrorApiExterna("No fue posible comunicarse con la API externa.") from error


def post_ruta(ruta_relativa: str, cuerpo: dict) -> requests.Response:
    direccion = url_segura(ruta_relativa)
    try:
        return requests.post(
            direccion,
            json=cuerpo,
            headers=_encabezados(),
            timeout=15,
            allow_redirects=False,
        )
    except requests.RequestException as error:
        raise ErrorApiExterna("No fue posible comunicarse con la API externa.") from error
