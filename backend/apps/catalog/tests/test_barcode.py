import re

import pytest
from django.core.cache import cache
from django.db import IntegrityError, transaction
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as pdfcanvas
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts import totp
from apps.accounts.models import User
from apps.catalog import barcode, models
from apps.catalog.barcode import UNIT_SVG, ZONA_SUNYI, _lebar_modul, _pola
from apps.catalog.models import Kategori, Motif, Produk, Varian

PASSWORD = "rahasia-kuat-1"
POLA_BARCODE = re.compile(r"^\d{10}$")


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    cache.clear()


@pytest.fixture
def admin(db):
    user = User.objects.create_user(
        email="admin@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    client = APIClient()
    assert (
        client.post(
            "/api/v1/auth/masuk/",
            {"email": user.email, "password": PASSWORD},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/2fa/verify/",
            {"code": totp.code_at(user.otp_secret)},
            format="json",
        ).status_code
        == 200
    )
    return client


@pytest.fixture
def produk(db):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    motif = Motif.objects.create(nama="Parang", slug="parang")
    return Produk.objects.create(
        nama="Kemeja Parang Indigo",
        slug="kemeja-parang-indigo",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )


@pytest.fixture
def varian(db, produk):
    return Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="KM-001-ID-L", harga_beli=200_000
    )


def _varian_kedua(produk):
    return Varian.objects.create(
        produk=produk, warna="soga", ukuran="M", sku="KM-001-SG-M"
    )


def test_varian_baru_dapat_barcode_10_digit(varian):
    assert POLA_BARCODE.fullmatch(varian.barcode)
    assert barcode.barcode_valid(varian.barcode)


def test_barcode_unik_antar_varian(produk, varian):
    lain = _varian_kedua(produk)
    assert lain.barcode != varian.barcode
    assert Varian.objects.values("barcode").distinct().count() == 2


def test_barcode_unik_dijaga_database(produk, varian):
    lain = _varian_kedua(produk)
    with pytest.raises(IntegrityError), transaction.atomic():
        Varian.objects.filter(pk=lain.pk).update(barcode=varian.barcode)


def test_barcode_tidak_berubah_saat_produk_dan_varian_diedit(varian, produk):
    lama = varian.barcode
    produk.nama = "Kemeja Parang Soga"
    produk.harga = 400_000
    produk.save()
    varian.sku = "KM-001-SG-L"
    varian.harga_beli = 250_000
    varian.save()
    varian.refresh_from_db()
    assert varian.barcode == lama


def test_generate_barcode_menghindari_nilai_terpakai(varian, monkeypatch):
    Varian.objects.filter(pk=varian.pk).update(barcode="1111111111")
    nilai = iter([1111111111, 2222222222])
    monkeypatch.setattr(models.secrets, "randbelow", lambda _: next(nilai))
    assert models.generate_barcode() == "2222222222"


def test_barcode_svg_menolak_nilai_tidak_valid(varian):
    varian.barcode = "bukan-angka"
    with pytest.raises(ValidationError):
        barcode.barcode_svg(varian)


def test_barcode_svg_dan_izin(admin, varian):
    url = f"/api/v1/katalog/varian/{varian.pk}/barcode/"

    response = admin.get(url)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("image/svg+xml")
    assert response.content.startswith(b"<svg")
    assert response.content.count(b"<rect") > 10

    assert APIClient().get(url).status_code == 401
    for role in (User.Role.KASIR, User.Role.USER):
        client = APIClient()
        client.force_login(
            User.objects.create_user(
                email=f"{role}-barcode@mankota.test",
                password=PASSWORD,
                nama_lengkap=role,
                role=role,
            )
        )
        assert client.get(url).status_code == 403

    admin_tanpa_2fa = User.objects.create_user(
        email="admin-barcode@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
    )
    client = APIClient()
    client.force_login(admin_tanpa_2fa)
    assert client.get(url).status_code == 403


def test_label_menegakkan_izin_dan_2fa(varian):
    url = "/api/v1/katalog/label/"
    body = {"varian": [{"id": varian.pk}]}
    assert APIClient().post(url, body, format="json").status_code == 401

    for role in (User.Role.KASIR, User.Role.USER):
        client = APIClient()
        client.force_login(
            User.objects.create_user(
                email=f"{role}-label@mankota.test",
                password=PASSWORD,
                nama_lengkap=role,
                role=role,
            )
        )
        assert client.post(url, body, format="json").status_code == 403

    admin_tanpa_2fa = User.objects.create_user(
        email="admin-label@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
    )
    client = APIClient()
    client.force_login(admin_tanpa_2fa)
    assert client.post(url, body, format="json").status_code == 403


def _modul_svg(svg: bytes, varian) -> str:
    """Baca kembali batang dari SVG dan susun menjadi deret modul 0/1."""
    pola = _pola(varian.barcode)
    total = _lebar_modul(pola) + 2 * ZONA_SUNYI
    modul = ["0"] * total
    for x, lebar in re.findall(
        r'<rect x="([\d.]+)" y="0" width="([\d.]+)"', svg.decode()
    ):
        mulai = round(float(x) / UNIT_SVG)
        panjang = round(float(lebar) / UNIT_SVG)
        modul[mulai : mulai + panjang] = "1" * panjang
    return "".join(modul)


def test_barcode_svg_utuh_dan_zona_sunyi(varian):
    pola = _pola(varian.barcode)
    harapan = (
        "0" * ZONA_SUNYI
        + "".join(
            ("1" if karakter.isupper() else "0") * (ord(karakter.lower()) - 96)
            for karakter in pola
        )
        + "0" * ZONA_SUNYI
    )
    assert _modul_svg(barcode.barcode_svg(varian), varian) == harapan


def test_barcode_svg_berbeda_per_varian(admin, produk, varian):
    lain = _varian_kedua(produk)
    satu = admin.get(f"/api/v1/katalog/varian/{varian.pk}/barcode/").content
    dua = admin.get(f"/api/v1/katalog/varian/{lain.pk}/barcode/").content
    assert satu != dua


def test_pdf_label_memakai_barcode(admin, varian):
    # Header sama dengan unduhBerkas() di frontend: browser meminta PDF secara eksplisit.
    response = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "40x30", "varian": [{"id": varian.pk, "salinan": 2}]},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF")
    assert varian.barcode.encode() in response.content
    assert b"200.000" not in response.content
    assert len(re.findall(rb"/Type\s*/Page\b", response.content)) == 2


def test_label_produk_tanpa_varian_aktif_ditolak(admin, produk, varian):
    varian.aktif = False
    varian.save(update_fields=["aktif"])
    response = admin.post(
        "/api/v1/katalog/label/",
        {"produk": produk.pk},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert response.status_code == 400
    # Galat tetap JSON walau klien meminta PDF, agar frontend bisa menampilkan pesannya.
    assert response["Content-Type"].startswith("application/json")
    assert response.json()["varian"] == ["Produk tidak punya varian aktif."]


def test_label_produk_tidak_ada_ditolak(admin):
    response = admin.post("/api/v1/katalog/label/", {"produk": 999999}, format="json")
    assert response.status_code == 400
    assert "produk" in response.json()


def test_label_daftar_varian_kosong_ditolak(admin):
    response = admin.post("/api/v1/katalog/label/", {"varian": []}, format="json")
    assert response.status_code == 400


def test_render_label_items_kosong_ditolak():
    with pytest.raises(ValidationError):
        barcode.render_label_pdf(ukuran="40x30", items=[])


def _rekam_teks(monkeypatch):
    """Rekam posisi/lebar setiap teks yang digambar ke canvas PDF."""
    panggilan = []
    asli_string = pdfcanvas.Canvas.drawString
    asli_tengah = pdfcanvas.Canvas.drawCentredString

    def rekam_string(self, x, y, teks, *args, **kwargs):
        panggilan.append(("kiri", x, teks, self._fontname, self._fontsize))
        return asli_string(self, x, y, teks, *args, **kwargs)

    def rekam_tengah(self, x, y, teks, *args, **kwargs):
        panggilan.append(("tengah", x, teks, self._fontname, self._fontsize))
        return asli_tengah(self, x, y, teks, *args, **kwargs)

    monkeypatch.setattr(pdfcanvas.Canvas, "drawString", rekam_string)
    monkeypatch.setattr(pdfcanvas.Canvas, "drawCentredString", rekam_tengah)
    return panggilan


def _pastikan_di_dalam_label(panggilan, ukuran):
    w, _ = barcode.UKURAN_LABEL[ukuran]
    pad = 2 * mm
    for posisi, x, teks, font, ukuran_font in panggilan:
        lebar = stringWidth(teks, font, ukuran_font)
        if posisi == "kiri":
            assert x >= pad - 0.5, (teks, x)
            assert x + lebar <= w - pad + 0.5, (teks, x, lebar)
        else:
            assert x - lebar / 2 >= pad - 0.5, (teks, x, lebar)
            assert x + lebar / 2 <= w - pad + 0.5, (teks, x, lebar)


@pytest.mark.parametrize("ukuran", ["40x30", "58x40"])
def test_label_teks_panjang_tidak_keluar_batas(ukuran, varian, monkeypatch):
    varian.produk.nama = "B" * 40
    varian.sku = "S" * 40
    varian.ukuran = "XXL"
    panggilan = _rekam_teks(monkeypatch)

    pdf = barcode.render_label_pdf(ukuran=ukuran, items=[(varian, 1)])

    assert pdf.startswith(b"%PDF")
    assert panggilan
    _pastikan_di_dalam_label(panggilan, ukuran)
    teks = [teks for _, _, teks, _, _ in panggilan]
    assert any(t.startswith("B") and "…" in t for t in teks)
    assert any(t.startswith("S") and "…" in t and "Ukuran XXL" in t for t in teks)
    pola = _pola(varian.barcode)
    assert len(re.findall(rb"[\d.]+ [\d.]+ [\d.]+ [\d.]+ re", pdf)) == sum(
        1 for karakter in pola if karakter.isupper()
    )


def test_label_teks_normal_tidak_dipotong(varian, monkeypatch):
    panggilan = _rekam_teks(monkeypatch)
    barcode.render_label_pdf(ukuran="40x30", items=[(varian, 1)])
    assert "KM-001-ID-L · Ukuran L" in [teks for _, _, teks, _, _ in panggilan]


def test_pdf_label_semua_batang_barcode_tergambar(admin, varian):
    response = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "58x40", "varian": [{"id": varian.pk}]},
        format="json",
    )
    assert response.status_code == 200
    pola = _pola(varian.barcode)
    jumlah_batang = sum(1 for karakter in pola if karakter.isupper())
    # pageCompression=0: setiap batang muncul sebagai satu operator "re".
    assert (
        len(re.findall(rb"[\d.]+ [\d.]+ [\d.]+ [\d.]+ re", response.content))
        == jumlah_batang
    )


def test_pdf_label_ukuran_besar(admin, varian):
    response = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "58x40", "varian": [{"id": varian.pk}]},
        format="json",
    )
    assert response.status_code == 200
    assert varian.barcode.encode() in response.content
