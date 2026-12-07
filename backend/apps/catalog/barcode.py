"""Barcode Code 128 varian dan label cetak: satu sumber nilai untuk gambar dan PDF."""

import re
from io import BytesIO

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from rest_framework.exceptions import ValidationError

from .models import BARCODE_RE

UKURAN_LABEL = {
    "40x30": (40 * mm, 30 * mm),
    "58x40": (58 * mm, 40 * mm),
}
# Cukup untuk satu produk (maks. 6 varian) kali 100 salinan, tetap membatasi PDF raksasa.
BATAS_HALAMAN = 500

GAYA = {
    "40x30": {"nama": 5, "kecil": 4.2, "harga": 6.2, "barcode": 10 * mm, "teks": 4.2},
    "58x40": {"nama": 7, "kecil": 5.5, "harga": 8.5, "barcode": 14 * mm, "teks": 5.5},
}

# Zona sunyi Code 128 minimal 10 modul di tiap sisi.
ZONA_SUNYI = 10
UNIT_SVG = 0.33 * mm
TINGGI_SVG = 14 * mm


def barcode_valid(nilai: str) -> bool:
    return isinstance(nilai, str) and bool(re.fullmatch(BARCODE_RE, nilai))


def _pola(nilai: str) -> str:
    """Pola Code 128: huruf besar = batang, huruf kecil = spasi, A-D = lebar 1-4."""
    if not barcode_valid(nilai):
        raise ValidationError({"barcode": ["Barcode varian tidak valid."]})
    barcode = Code128(nilai, barWidth=1, barHeight=1, humanReadable=False, quiet=True)
    barcode.validate()
    barcode.encode()
    return barcode.decompose()


def _lebar_modul(pola: str) -> int:
    return sum(ord(c.lower()) - 96 for c in pola)


def barcode_svg(varian) -> bytes:
    pola = _pola(varian.barcode)
    unit = UNIT_SVG
    lebar = (_lebar_modul(pola) + 2 * ZONA_SUNYI) * unit
    x = ZONA_SUNYI * unit
    batang = []
    for karakter in pola:
        lebar_batang = (ord(karakter.lower()) - 96) * unit
        if karakter.isupper():
            batang.append(
                f'<rect x="{x:.3f}" y="0" width="{lebar_batang:.3f}" '
                f'height="{TINGGI_SVG:.3f}"/>'
            )
        x += lebar_batang
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{lebar:.3f}" '
        f'height="{TINGGI_SVG:.3f}" viewBox="0 0 {lebar:.3f} {TINGGI_SVG:.3f}" '
        'shape-rendering="crispEdges">'
        f'<rect width="{lebar:.3f}" height="{TINGGI_SVG:.3f}" fill="#fff"/>'
        f'<g fill="#000">{"".join(batang)}</g></svg>'
    )
    return svg.encode()


def _gambar_barcode(
    c: canvas.Canvas, nilai: str, x: float, y: float, lebar: float, tinggi: float
):
    pola = _pola(nilai)
    unit = lebar / (_lebar_modul(pola) + 2 * ZONA_SUNYI)
    pos = x + ZONA_SUNYI * unit
    c.setFillColorRGB(0, 0, 0)
    for karakter in pola:
        lebar_batang = (ord(karakter.lower()) - 96) * unit
        if karakter.isupper():
            c.rect(pos, y, lebar_batang, tinggi, stroke=0, fill=1)
        pos += lebar_batang


def _rupiah(nilai: int) -> str:
    return f"Rp{nilai:,}".replace(",", ".")


def _baris(teks: str, font: str, ukuran: float, lebar: float) -> list[str]:
    hasil, sekarang = [], ""
    for kata in teks.split():
        coba = f"{sekarang} {kata}".strip()
        if not sekarang or stringWidth(coba, font, ukuran) <= lebar:
            sekarang = coba
        else:
            hasil.append(sekarang)
            sekarang = kata
    if sekarang:
        hasil.append(sekarang)
    return hasil


def _potong(teks: str, font: str, ukuran: float, lebar: float) -> str:
    """Potong dengan elipsis agar teks tidak melewati lebar label."""
    if stringWidth(teks, font, ukuran) <= lebar:
        return teks
    hasil = teks
    while hasil and stringWidth(f"{hasil}…", font, ukuran) > lebar:
        hasil = hasil[:-1]
    return f"{hasil}…" if hasil else "…"


def _halaman(c: canvas.Canvas, varian, ukuran: str):
    w, h = UKURAN_LABEL[ukuran]
    gaya = GAYA[ukuran]
    pad = 2 * mm
    lebar = w - 2 * pad

    c.setFont("Helvetica", gaya["teks"])
    c.drawCentredString(w / 2, pad, varian.barcode)
    y_barcode = pad + gaya["teks"] + 1.2 * mm
    _gambar_barcode(c, varian.barcode, pad, y_barcode, lebar, gaya["barcode"])

    x = pad
    y = h - pad - gaya["nama"]
    nama = _baris(varian.produk.nama, "Helvetica-Bold", gaya["nama"], lebar)
    if len(nama) > 2:
        nama = nama[:2]
        nama[1] = nama[1][:-1] + "…"
    nama = [_potong(baris, "Helvetica-Bold", gaya["nama"], lebar) for baris in nama]
    c.setFont("Helvetica-Bold", gaya["nama"])
    for baris in nama:
        c.drawString(x, y, baris)
        y -= gaya["nama"] * 1.25

    c.setFont("Helvetica", gaya["kecil"])
    label_ukuran = f"Ukuran {varian.get_ukuran_display()}"
    lebar_ukuran = stringWidth(f" · {label_ukuran}", "Helvetica", gaya["kecil"])
    sku = _potong(varian.sku, "Helvetica", gaya["kecil"], max(lebar - lebar_ukuran, 0))
    c.drawString(x, y, f"{sku} · {label_ukuran}")
    y -= gaya["kecil"] * 1.35

    c.setFont("Helvetica-Bold", gaya["harga"])
    c.drawString(x, y, _rupiah(varian.produk.harga))


def render_label_pdf(*, ukuran: str, items) -> bytes:
    """items: iterable (varian, salinan); satu salinan = satu halaman."""
    if ukuran not in UKURAN_LABEL:
        raise ValidationError({"ukuran": ["Ukuran label tidak dikenal."]})
    items = list(items)
    total = sum(salinan for _, salinan in items)
    if total < 1:
        raise ValidationError({"varian": ["Tidak ada varian yang dapat dicetak."]})
    if total > BATAS_HALAMAN:
        raise ValidationError(
            {"varian": [f"Maksimal {BATAS_HALAMAN} label per cetak."]}
        )

    buffer = BytesIO()
    # Tanpa kompresi: label kecil, dan teks bisa diperiksa langsung (mis. harga beli tidak bocor).
    c = canvas.Canvas(buffer, pagesize=UKURAN_LABEL[ukuran], pageCompression=0)
    for varian, salinan in items:
        for _ in range(salinan):
            _halaman(c, varian, ukuran)
            c.showPage()
    c.save()
    return buffer.getvalue()
