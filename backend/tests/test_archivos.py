"""Pruebas unitarias de app.services.archivos (validación por magic bytes y rutas seguras)."""
from pathlib import Path

import pytest
from flask import Flask

from app.services import archivos


@pytest.fixture()
def upload_dir(tmp_path):
    return tmp_path / "uploads"


@pytest.fixture()
def contexto_app(upload_dir):
    app = Flask(__name__)
    app.config.update(UPLOAD_DIR=upload_dir)
    with app.app_context():
        yield app


class TestDetectarImagenValida:
    def test_png_valido(self):
        contenido = b"\x89PNG\r\n\x1a\n" + b"x" * 20
        assert archivos.detectar_imagen_valida(contenido) == ("png", "image/png")

    def test_jpeg_valido(self):
        contenido = b"\xff\xd8\xff" + b"x" * 12
        assert archivos.detectar_imagen_valida(contenido) == ("jpg", "image/jpeg")

    def test_webp_valido(self):
        contenido = b"RIFF" + b"\x00" * 4 + b"WEBP" + b"x" * 8
        assert archivos.detectar_imagen_valida(contenido) == ("webp", "image/webp")

    def test_texto_plano_rechazado(self):
        assert archivos.detectar_imagen_valida(b"<script>alert(1)</script>") is None

    def test_vacio_rechazado(self):
        assert archivos.detectar_imagen_valida(b"") is None

    def test_demasiado_pequeno_rechazado(self):
        assert archivos.detectar_imagen_valida(b"PNG") is None

    def test_demasiado_grande_rechazado(self):
        assert archivos.detectar_imagen_valida(b"\x89PNG\r\n\x1a\n" + b"x" * (archivos.MAX_BYTES_TARJETA + 1)) is None


class TestGuardarTarjetaBytes:
    def test_guarda_png_y_devuelve_nombre_y_mime(self, upload_dir):
        png = archivos.generar_png_ejemplo()
        nombre, mime = archivos.guardar_tarjeta_bytes(png, upload_dir)
        assert nombre.endswith(".png")
        assert mime == "image/png"
        assert (upload_dir / "tarjetas" / nombre).read_bytes() == png

    def test_contenido_no_imagen_rechazado(self, upload_dir):
        with pytest.raises(ValueError):
            archivos.guardar_tarjeta_bytes(b"<script>malware</script>", upload_dir)


class TestGuardarTarjetaUpload:
    def test_archivo_grande_rechazado(self):
        class ArchivoFalso:
            def read(self, n):
                return b"\x89PNG\r\n\x1a\n" + b"x" * (archivos.MAX_BYTES_TARJETA + 1)

        with pytest.raises(ValueError, match="tamaño máximo"):
            archivos.guardar_tarjeta_upload(ArchivoFalso())


class TestRutaTarjetaSegura:
    def test_nombre_valido_existente_devuelve_ruta(self, upload_dir):
        png = archivos.generar_png_ejemplo()
        nombre, _ = archivos.guardar_tarjeta_bytes(png, upload_dir)
        ruta = archivos.ruta_tarjeta_segura(nombre, upload_dir)
        assert ruta is not None
        assert ruta.is_file()

    def test_nombre_con_patron_invalido_devuelve_none(self, upload_dir):
        assert archivos.ruta_tarjeta_segura("../../etc/passwd", upload_dir) is None
        assert archivos.ruta_tarjeta_segura("x.png", upload_dir) is None
        assert archivos.ruta_tarjeta_segura(None, upload_dir) is None

    def test_nombre_valido_pero_inexistente_devuelve_none(self, upload_dir):
        assert archivos.ruta_tarjeta_segura("a" * 32 + ".png", upload_dir) is None


class TestGenerarPngEjemplo:
    def test_genera_png_con_firma_valida(self):
        png = archivos.generar_png_ejemplo()
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(png) > 100

    def test_png_generado_pasa_la_validacion(self):
        assert archivos.detectar_imagen_valida(archivos.generar_png_ejemplo()) == ("png", "image/png")
