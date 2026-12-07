"""QR lama varian: tetap dilayani selama masa transisi ke barcode Code 128."""

from io import BytesIO

import qrcode
import qrcode.image.svg
from django.conf import settings
from django.core.cache import cache


def qr_content(varian) -> str:
    return f"{settings.SITE_URL.rstrip('/')}/q/{varian.qr_token}"


def _qr_bytes(varian, gambar_format: str) -> bytes:
    isi = qr_content(varian)
    # Key memuat isi QR, jadi ganti SITE_URL otomatis tidak memakai cache lama.
    key = f"qr:{gambar_format}:{isi}"
    data = cache.get(key)
    if data is None:
        if gambar_format == "svg":
            gambar = qrcode.make(isi, image_factory=qrcode.image.svg.SvgPathImage)
        else:
            gambar = qrcode.make(isi)
        buffer = BytesIO()
        gambar.save(buffer)
        data = buffer.getvalue()
        cache.set(key, data, timeout=None)
    return data


def qr_svg(varian) -> bytes:
    return _qr_bytes(varian, "svg")


def qr_png(varian) -> bytes:
    return _qr_bytes(varian, "png")
