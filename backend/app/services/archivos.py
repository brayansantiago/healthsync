"""Manejo seguro de imágenes de tarjeta profesional (validación por magic bytes y UUID)."""
import re
import struct
import uuid
import zlib
from pathlib import Path

from flask import current_app

MAX_BYTES_TARJETA = 5 * 1024 * 1024
PATRON_NOMBRE_SEGURO = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp)$")


def detectar_imagen_valida(contenido: bytes) -> tuple[str, str] | None:
    """Valida tipo real por firma mágica. Solo permite PNG, JPEG o WebP."""
    if not contenido or len(contenido) < 12 or len(contenido) > MAX_BYTES_TARJETA:
        return None
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("png", "image/png")
    if contenido.startswith(b"\xff\xd8\xff"):
        return ("jpg", "image/jpeg")
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return ("webp", "image/webp")
    return None


def directorio_tarjetas(upload_dir: Path | None = None) -> Path:
    base = (upload_dir or current_app.config["UPLOAD_DIR"]) / "tarjetas"
    base.mkdir(parents=True, exist_ok=True)
    return base


def guardar_tarjeta_bytes(contenido: bytes, upload_dir: Path | None = None) -> tuple[str, str]:
    detectado = detectar_imagen_valida(contenido)
    if detectado is None:
        raise ValueError("La tarjeta profesional debe ser una imagen válida PNG, JPG o WebP (máx. 5 MB).")
    extension, mime = detectado
    nombre_archivo = f"{uuid.uuid4().hex}.{extension}"
    destino = directorio_tarjetas(upload_dir) / nombre_archivo
    destino.write_bytes(contenido)
    return nombre_archivo, mime


def guardar_tarjeta_upload(archivo_storage) -> tuple[str, str]:
    contenido = archivo_storage.read(MAX_BYTES_TARJETA + 1)
    if len(contenido) > MAX_BYTES_TARJETA:
        raise ValueError("El archivo supera el tamaño máximo permitido de 5 MB.")
    return guardar_tarjeta_bytes(contenido)


def ruta_tarjeta_segura(nombre_archivo: str | None, upload_dir: Path | None = None) -> Path | None:
    if not nombre_archivo or not PATRON_NOMBRE_SEGURO.fullmatch(nombre_archivo):
        return None
    base = directorio_tarjetas(upload_dir).resolve()
    candidato = (base / nombre_archivo).resolve()
    if candidato.parent != base or not candidato.is_file():
        return None
    return candidato


def generar_png_ejemplo() -> bytes:
    """Genera un PNG válido ficticio (240x140 azul médico con franja blanca) sin dependencias externas."""
    ancho, alto = 240, 140
    filas = []
    for y in range(alto):
        if 20 <= y <= 45:
            color = b"\xff\xff\xff"
        elif 65 <= y <= 80:
            color = b"\xd9\xed\xf7"
        else:
            color = b"\x0d\x6e\xfd"
        filas.append(b"\x00" + color * ancho)
    datos_crudos = b"".join(filas)

    def bloque(tipo: bytes, datos: bytes) -> bytes:
        crc = zlib.crc32(tipo + datos) & 0xFFFFFFFF
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    idat = zlib.compress(datos_crudos, level=6)
    return b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", ihdr) + bloque(b"IDAT", idat) + bloque(b"IEND", b"")
