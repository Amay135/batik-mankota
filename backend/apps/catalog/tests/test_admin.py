import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from django.core.cache import cache
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts import totp
from apps.accounts.admin_scope import ADMIN_CAPABILITIES
from apps.accounts.models import User
from apps.accounts.permissions import (
    ADMIN_2FA_AT_SESSION_KEY,
    ADMIN_2FA_SESSION_KEY,
)
from apps.audit.models import AuditLog
from apps.catalog import services
from apps.catalog.models import (
    AtributProduk,
    FotoProduk,
    Kategori,
    Motif,
    Produk,
    Varian,
)
from apps.catalog.serializers import ProdukAdminSerializer, VarianAdminSerializer
from apps.inventory.services import add_stock, reserve
from apps.orders.models import ItemKeranjang, ItemPesanan, Keranjang, Pesanan

PASSWORD = "rahasia-kuat-1"


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    cache.clear()


def _masuk(user):
    client = APIClient()
    response = client.post(
        "/api/v1/auth/masuk/",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert response.status_code == 200, response.content
    return client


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
    client = _masuk(user)
    response = client.post(
        "/api/v1/auth/2fa/verify/",
        {"code": totp.code_at(user.otp_secret)},
        format="json",
    )
    assert response.status_code == 200, response.content
    return client


@pytest.fixture
def kategori(db):
    return Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )


@pytest.fixture
def motif(db):
    return Motif.objects.create(nama="Parang", slug="parang")


@pytest.fixture
def produk(db, kategori, motif):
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


def _png(width=4, height=4):
    buffer = BytesIO()
    Image.new("RGB", (width, height), "red").save(buffer, format="PNG")
    return buffer.getvalue()


def test_qr_token_tetap_saat_harga_dan_nama_diubah(admin, produk, varian):
    token = varian.qr_token
    assert token

    response = admin.patch(
        f"/api/v1/katalog/kelola/varian/{varian.pk}/",
        {"harga_beli": 250_000},
        format="json",
    )
    assert response.status_code == 200, response.content

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": "Kemeja Parang Baru", "harga": 400_000},
        format="json",
    )
    assert response.status_code == 200, response.content

    varian.refresh_from_db()
    assert varian.qr_token == token


KATALOG_ADMIN = [
    entry
    for entry in ADMIN_CAPABILITIES
    if entry["path"].startswith("/api/v1/katalog/kelola/")
]


def _call(client, entry):
    path = entry["path"].replace("<int:pk>", "1")
    return getattr(client, entry["method"].lower())(path, {}, format="json")


def test_kasir_user_dan_tamu_ditolak_di_semua_endpoint_kelola(db):
    assert KATALOG_ADMIN
    kasir = User.objects.create_user(
        email="kasir@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )
    pelanggan = User.objects.create_user(
        email="user@mankota.test", password=PASSWORD, nama_lengkap="Pelanggan"
    )
    kasir_client, user_client = _masuk(kasir), _masuk(pelanggan)
    guest = APIClient()

    for entry in KATALOG_ADMIN:
        for client in (kasir_client, user_client):
            assert _call(client, entry).status_code == 403, entry
        assert _call(guest, entry).status_code == 401, entry


def test_unggah_bukan_gambar_ditolak(admin, produk):
    berkas = SimpleUploadedFile(
        "catatan.txt", b"bukan gambar", content_type="text/plain"
    )
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/foto/",
        {"gambar": berkas},
        format="multipart",
    )
    assert response.status_code == 400
    assert "gambar" in response.json()


def test_unggah_gambar_diproses_dengan_nama_acak(admin, produk, tmp_path, monkeypatch):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    berkas = SimpleUploadedFile(
        "foto-asli.png", _png(2000, 100), content_type="image/png"
    )
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/foto/",
        {"gambar": berkas, "alt": "Motif parang"},
        format="multipart",
    )
    assert response.status_code == 201, response.content

    foto = FotoProduk.objects.get(pk=response.json()["id"])
    assert foto.gambar.name.startswith("produk/")
    assert "foto-asli" not in foto.gambar.name
    assert foto.alt == "Motif parang"
    assert (tmp_path / foto.gambar.name).exists()
    # Dibuktikan bahwa Pillow memperkecil gambar, bukan menyimpan berkas asli.
    with Image.open(tmp_path / foto.gambar.name) as hasil:
        assert hasil.size == (1600, 80)


def test_perubahan_harga_produk_tercatat_di_audit(admin, produk):
    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/", {"harga": 400_000}, format="json"
    )
    assert response.status_code == 200, response.content

    log = AuditLog.objects.get(
        action=AuditLog.Action.PRICE_CHANGE, entity="produk", entity_id=str(produk.pk)
    )
    assert log.before == {"harga": 365_000}
    assert log.after == {"harga": 400_000}
    assert log.actor.email == "admin@mankota.test"


def test_stok_katalog_dibaca_dari_inventory(admin, produk, varian):
    add_stock(varian.pk, 10)
    reserve([(varian.pk, 6)], order_ref="TES-1")

    data = admin.get(f"/api/v1/katalog/produk/{produk.slug}/").json()
    v = next(item for item in data["varian"] if item["id"] == varian.pk)
    assert v["stok"] == 4
    assert "status_stok" not in v

    pelanggan = User.objects.create_user(
        email="pembeli-stok@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pembeli",
    )
    body = _masuk(pelanggan).get(f"/api/v1/katalog/produk/{produk.slug}/").json()
    v = next(item for item in body["varian"] if item["id"] == varian.pk)
    assert v["status_stok"] == "Tinggal sedikit"
    assert "stok" not in v


def test_harga_beli_hanya_bocor_di_serializer_admin(admin, produk, varian):
    admin_body = admin.get(f"/api/v1/katalog/kelola/produk/{produk.pk}/").content
    assert b"harga_beli" in admin_body

    pelanggan = User.objects.create_user(
        email="pembeli@mankota.test", password=PASSWORD, nama_lengkap="Pembeli"
    )
    public_body = (
        _masuk(pelanggan).get(f"/api/v1/katalog/produk/{produk.slug}/").content
    )
    assert b"harga_beli" not in public_body


def test_harga_beli_tidak_bocor_ke_keranjang_dan_pesanan(produk, varian):
    pelanggan = User.objects.create_user(
        email="pembeli2@mankota.test", password=PASSWORD, nama_lengkap="Pembeli"
    )
    client = _masuk(pelanggan)

    keranjang = Keranjang.objects.create(user=pelanggan)
    ItemKeranjang.objects.create(keranjang=keranjang, varian=varian, jumlah=1)
    assert b"harga_beli" not in client.get("/api/v1/keranjang/").content

    pesanan = Pesanan.objects.create(
        nomor="MK-UJI-1",
        user=pelanggan,
        nama_lengkap="Pembeli",
        whatsapp="081234567890",
        email=pelanggan.email,
        alamat="Jl. Uji 1",
        provinsi="Jawa Tengah",
        kota="Surakarta",
        kecamatan="Laweyan",
        kode_pos="57148",
        subtotal=365_000,
        ongkir=0,
        total=365_000,
        metode_bayar=Pesanan.Metode.TRANSFER,
        bank="bca",
        batas_bayar=timezone.now(),
    )
    ItemPesanan.objects.create(
        pesanan=pesanan,
        varian=varian,
        nama=produk.nama,
        slug=produk.slug,
        motif=produk.motif.slug,
        bentuk=produk.bentuk,
        warna=varian.warna,
        ukuran=varian.ukuran,
        sku=varian.sku,
        harga=produk.harga,
        jumlah=1,
    )
    body = client.get(f"/api/v1/pesanan/{pesanan.nomor}/").content
    assert b"harga_beli" not in body


def test_sku_unik_dan_harga_negatif_ditolak(admin, produk, varian):
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {"warna": "soga", "ukuran": "M", "sku": varian.sku, "harga_beli": 1_000},
        format="json",
    )
    assert response.status_code == 400
    assert "sku" in response.json()

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/", {"harga": -1}, format="json"
    )
    assert response.status_code == 400


def test_hapus_produk_menonaktifkan(admin, produk):
    response = admin.delete(f"/api/v1/katalog/kelola/produk/{produk.pk}/")
    assert response.status_code == 204
    assert Produk.objects.filter(pk=produk.pk).exists()
    produk.refresh_from_db()
    assert produk.aktif is False

    pelanggan = User.objects.create_user(
        email="pembeli3@mankota.test", password=PASSWORD, nama_lengkap="Pembeli"
    )
    client = _masuk(pelanggan)
    assert client.get(f"/api/v1/katalog/produk/{produk.slug}/").status_code == 404
    slugs = [p["slug"] for p in client.get("/api/v1/katalog/produk/").json()["hasil"]]
    assert produk.slug not in slugs


def test_hapus_varian_menonaktifkan(admin, varian):
    response = admin.delete(f"/api/v1/katalog/kelola/varian/{varian.pk}/")
    assert response.status_code == 204
    assert Varian.objects.filter(pk=varian.pk).exists()
    varian.refresh_from_db()
    assert varian.aktif is False


def test_hapus_kategori_dan_motif_dipakai_ditolak(admin, produk):
    response = admin.delete(f"/api/v1/katalog/kelola/kategori/{produk.kategori_id}/")
    assert response.status_code == 409
    assert response.json()["code"] == "MASIH_DIPAKAI"

    response = admin.delete(f"/api/v1/katalog/kelola/motif/{produk.motif_id}/")
    assert response.status_code == 409

    assert Kategori.objects.filter(pk=produk.kategori_id).exists()
    assert Motif.objects.filter(pk=produk.motif_id).exists()


# --- SKU otomatis, validasi duplikat, dan multi foto produk ---


def _payload_produk(kategori, motif, **ubah):
    data = {
        "nama": "Kemeja Batik Jawa",
        "slug": "kemeja-batik-jawa",
        "kategori": kategori.pk,
        "teknik": "cap",
        "motif": motif.slug,
        "bentuk": "kemeja",
        "warna_utama": "indigo",
        "harga": 250_000,
    }
    data.update(ubah)
    return data


def test_produk_non_batik_boleh_tanpa_motif_dan_teknik(admin, kategori):
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        {
            "nama": "Kemeja Polos Katun",
            "slug": "kemeja-polos-katun",
            "kategori": kategori.pk,
            "jenis": "non-batik",
            "bentuk": "kemeja",
            "warna_utama": "hitam",
            "harga": 175_000,
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["jenis"] == "non-batik"
    assert body["motif"] is None
    assert body["teknik"] == ""


def test_produk_batik_tetap_wajib_motif(admin, kategori):
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        {
            "nama": "Kemeja Batik Tanpa Motif",
            "slug": "kemeja-batik-tanpa-motif",
            "kategori": kategori.pk,
            "jenis": "batik",
            "bentuk": "kemeja",
            "warna_utama": "indigo",
            "harga": 250_000,
        },
        format="json",
    )
    assert response.status_code == 400
    assert "motif" in response.json()


def test_ubah_batik_menjadi_non_batik_menghapus_motif_dan_teknik(admin, produk):
    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"jenis": "non-batik"},
        format="json",
    )
    assert response.status_code == 200, response.content
    produk.refresh_from_db()
    assert produk.jenis == Produk.Jenis.NON_BATIK
    assert produk.motif is None
    assert produk.teknik == ""


def test_sku_otomatis_saat_varian_dibuat(admin, produk):
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {"warna": "soga", "ukuran": "M", "sku": "", "harga_beli": 100_000},
        format="json",
    )
    assert response.status_code == 201, response.content
    assert response.json()["sku"] == "KPI-SGA-M"


def test_sku_manual_dipertahankan_dan_barcode_tidak_berubah(admin, produk, varian):
    barcode = varian.barcode
    response = admin.patch(
        f"/api/v1/katalog/kelola/varian/{varian.pk}/",
        {"sku": " manual - 1 "},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert response.json()["sku"] == "MANUAL-1"

    varian.refresh_from_db()
    assert varian.sku == "MANUAL-1"
    assert varian.barcode == barcode

    # Mengubah produk/warna/ukuran tidak boleh menimpa SKU tersimpan.
    admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": "Kemeja Parang Baru"},
        format="json",
    )
    admin.patch(
        f"/api/v1/katalog/kelola/varian/{varian.pk}/",
        {"warna": "hitam", "ukuran": "XXL"},
        format="json",
    )
    varian.refresh_from_db()
    assert varian.sku == "MANUAL-1"
    assert varian.barcode == barcode


def test_sku_duplikat_case_insensitive_ditolak(admin, produk, varian):
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {"warna": "soga", "ukuran": "M", "sku": varian.sku.lower()},
        format="json",
    )
    assert response.status_code == 400
    assert "sku" in response.json()
    assert "sudah digunakan" in response.json()["sku"][0]


def test_sku_bentrok_mendapat_akhiran_urut(admin, kategori, motif, produk):
    # Produk lain dengan inisial sama (KPI) memaksa generator memakai akhiran.
    produk2 = Produk.objects.create(
        nama="Kemeja Parang Istimewa",
        slug="kemeja-parang-istimewa",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=100_000,
    )
    Varian.objects.create(
        produk=produk, warna="indigo", ukuran="M", sku="KPI-IND-M", harga_beli=0
    )

    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk2.pk}/varian/",
        {"warna": "indigo", "ukuran": "M", "sku": ""},
        format="json",
    )
    assert response.status_code == 201, response.content
    assert response.json()["sku"] == "KPI-IND-M-2"


def _klien_admin_terverifikasi(user):
    """Sesi admin lolos 2FA untuk request HTTP di thread terpisah."""
    client = APIClient()
    client.force_login(user)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = user.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = time.time()
    session.save()
    return client


@pytest.mark.django_db(transaction=True)
def test_dua_request_create_produk_nama_sama_bersamaan(kategori, motif):
    from django.db import connections

    admin_user = User.objects.create_user(
        email="admin-race-produk@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin Race",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    klien = [_klien_admin_terverifikasi(admin_user) for _ in range(2)]
    barrier = threading.Barrier(2)
    hasil = {}

    def buat(i):
        connections.close_all()
        barrier.wait()
        body = _payload_produk(
            kategori, motif, nama="Batik Nama Sama", slug=f"batik-nama-sama-{i}"
        )
        response = klien[i].post("/api/v1/katalog/kelola/produk/", body, format="json")
        hasil[i] = (response.status_code, response.json())
        connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(buat, i) for i in range(2)]
        for future in futures:
            future.result()

    status = sorted(kode for kode, _ in hasil.values())
    assert status == [201, 400]
    gagal = next(data for kode, data in hasil.values() if kode == 400)
    assert "nama" in gagal
    assert Produk.objects.filter(nama__iexact="Batik Nama Sama").count() == 1


@pytest.mark.django_db(transaction=True)
def test_dua_request_create_varian_bersamaan_tidak_duplikat_sku(kategori, motif):
    from django.db import connections

    admin_user = User.objects.create_user(
        email="admin-race-sku@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin Race SKU",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    produk_a = Produk.objects.create(
        nama="Kemeja Parang Indigo",
        slug="kemeja-parang-indigo-race-a",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=100_000,
    )
    produk_b = Produk.objects.create(
        nama="Kemeja Parang Istimewa",
        slug="kemeja-parang-indigo-race-b",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=100_000,
    )
    klien = [_klien_admin_terverifikasi(admin_user) for _ in range(2)]
    barrier = threading.Barrier(2)
    hasil = {}

    def buat(i, produk):
        connections.close_all()
        barrier.wait()
        response = klien[i].post(
            f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
            {"warna": "indigo", "ukuran": "M", "sku": "", "harga_beli": 0},
            format="json",
        )
        hasil[i] = (response.status_code, response.json())
        connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(buat, 0, produk_a),
            pool.submit(buat, 1, produk_b),
        ]
        for future in futures:
            future.result()

    assert all(kode == 201 for kode, _ in hasil.values()), hasil
    sku = sorted(data["sku"] for _, data in hasil.values())
    assert sku == ["KPI-IND-M", "KPI-IND-M-2"]
    assert Varian.objects.filter(sku__iexact="KPI-IND-M").count() == 1


def test_kombinasi_varian_duplikat_ditolak(admin, produk, varian):
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {"warna": varian.warna, "ukuran": varian.ukuran, "sku": ""},
        format="json",
    )
    assert response.status_code == 400
    assert "ukuran" in response.json()
    assert "sudah ada" in response.json()["ukuran"][0]


def test_nama_produk_duplikat_case_insensitive_dan_spasi_ditolak(
    admin, kategori, motif, produk
):
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        _payload_produk(kategori, motif, nama="  kemeja   parang   indigo  "),
        format="json",
    )
    assert response.status_code == 400
    assert "nama" in response.json()
    assert "sudah ada" in response.json()["nama"][0]
    assert Produk.objects.count() == 1


def test_slug_duplikat_case_insensitive_ditolak(admin, kategori, motif, produk):
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        _payload_produk(kategori, motif, slug="KEMEJA-PARANG-INDIGO", nama="Nama Lain"),
        format="json",
    )
    assert response.status_code == 400
    assert "slug" in response.json()


def test_update_produk_sendiri_tidak_dianggap_duplikat(admin, produk):
    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": produk.nama.lower(), "slug": produk.slug.upper()},
        format="json",
    )
    assert response.status_code == 200, response.content
    produk.refresh_from_db()
    assert produk.slug == "kemeja-parang-indigo"


def test_constraint_db_case_insensitive_nama_slug_dan_sku(
    kategori, motif, produk, varian
):
    wajib = {
        "kategori": kategori,
        "teknik": "cap",
        "motif": motif,
        "bentuk": "kemeja",
        "warna_utama": "indigo",
        "harga": 100_000,
    }
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Produk.objects.create(
                nama=produk.nama.lower(), slug="nama-bentrok", **wajib
            )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Produk.objects.create(nama="Nama Beda", slug=produk.slug.upper(), **wajib)

    produk_lain = Produk.objects.create(
        nama="Produk SKU Beda", slug="produk-sku-beda", **wajib
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Varian.objects.create(
                produk=produk_lain,
                warna="indigo",
                ukuran="M",
                sku=varian.sku.lower(),
            )


def test_integrity_nama_duplikat_dipetakan_ke_field_nama(
    admin, kategori, motif, produk, monkeypatch
):
    monkeypatch.setattr(
        ProdukAdminSerializer, "validate_nama", lambda self, value: value
    )
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        _payload_produk(
            kategori,
            motif,
            nama=produk.nama.lower(),
            slug="produk-nama-duplikat-baru",
        ),
        format="json",
    )
    assert response.status_code == 400, response.content
    assert "nama" in response.json()
    assert "slug" not in response.json()


def test_integrity_slug_mengandung_nama_tetap_di_field_slug(
    admin, kategori, motif, monkeypatch
):
    Produk.objects.create(
        nama="Produk Slug Nama",
        slug="produk-nama-uji",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=100_000,
    )
    # Lewati validator agar error datang dari constraint DB, bukan pre-check.
    monkeypatch.setattr(
        ProdukAdminSerializer, "validate_slug", lambda self, value: value
    )
    response = admin.post(
        "/api/v1/katalog/kelola/produk/",
        _payload_produk(
            kategori,
            motif,
            nama="Nama Produk Beda",
            slug="PRODUK-NAMA-UJI",
        ),
        format="json",
    )
    assert response.status_code == 400, response.content
    assert "slug" in response.json()
    assert "nama" not in response.json()


def test_integrity_sku_duplikat_dipetakan_ke_field_sku(
    admin, produk, varian, monkeypatch
):
    monkeypatch.setattr(VarianAdminSerializer, "validate", lambda self, attrs: attrs)
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {
            "warna": "soga",
            "ukuran": "S",
            "sku": varian.sku.lower(),
            "harga_beli": 0,
        },
        format="json",
    )
    assert response.status_code == 400, response.content
    assert "sku" in response.json()
    assert "ukuran" not in response.json()


def test_integrity_kombinasi_varian_dipetakan_ke_field_ukuran(
    admin, produk, varian, monkeypatch
):
    monkeypatch.setattr(VarianAdminSerializer, "validate", lambda self, attrs: attrs)
    response = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/varian/",
        {
            "warna": varian.warna,
            "ukuran": varian.ukuran,
            "sku": "SKU-BARU-BEDA",
            "harga_beli": 0,
        },
        format="json",
    )
    assert response.status_code == 400, response.content
    assert "ukuran" in response.json()
    assert "sku" not in response.json()


def test_integrity_error_tidak_dikenal_dilempar_ulang(kategori, motif, monkeypatch):
    serializer = ProdukAdminSerializer(
        data=_payload_produk(
            kategori, motif, nama="Produk Error Lain", slug="produk-error-lain"
        )
    )
    assert serializer.is_valid(), serializer.errors

    def gagal(**kwargs):
        raise IntegrityError(
            'duplicate key value violates unique constraint "constraint_lain"'
        )

    monkeypatch.setattr(Produk.objects, "create", gagal)
    with pytest.raises(IntegrityError):
        serializer.save()


def test_error_generator_sku_tidak_dikenal_tidak_di_retry(produk, monkeypatch):
    panggilan = {"jumlah": 0}

    def gagal(**kwargs):
        panggilan["jumlah"] += 1
        raise IntegrityError(
            'duplicate key value violates unique constraint "constraint_lain"'
        )

    monkeypatch.setattr(Varian.objects, "create", gagal)
    serializer = VarianAdminSerializer(
        data={"warna": "soga", "ukuran": "S", "sku": "", "harga_beli": 0},
        context={"produk": produk},
    )
    assert serializer.is_valid(), serializer.errors

    with pytest.raises(IntegrityError):
        serializer.save(produk=produk)
    assert panggilan["jumlah"] == 1


def test_generator_sku_retry_pada_bentrok_sku(produk, monkeypatch):
    Varian.objects.create(
        produk=produk, warna="soga", ukuran="S", sku="RETRY-SKU", harga_beli=0
    )
    kandidat = iter(["RETRY-SKU", "RETRY-SKU-2"])
    monkeypatch.setattr(services, "buat_sku", lambda *args, **kwargs: next(kandidat))

    serializer = VarianAdminSerializer(
        data={"warna": "krem", "ukuran": "M", "sku": "", "harga_beli": 0},
        context={"produk": produk},
    )
    assert serializer.is_valid(), serializer.errors
    varian = serializer.save(produk=produk)
    assert varian.sku == "RETRY-SKU-2"


def test_create_produk_multipart_dengan_varian_dan_banyak_foto(
    admin, kategori, motif, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    body = _payload_produk(kategori, motif)
    body["varian"] = json.dumps(
        [
            {"warna": "indigo", "ukuran": "M", "sku": "", "harga_beli": 90_000},
            {"warna": "soga", "ukuran": "L", "sku": "", "harga_beli": 95_000},
        ]
    )
    body["foto"] = [
        SimpleUploadedFile("depan.png", _png(), content_type="image/png"),
        SimpleUploadedFile("belakang.png", _png(), content_type="image/png"),
    ]

    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="multipart")
    assert response.status_code == 201, response.content
    data = response.json()
    assert [v["sku"] for v in data["varian"]] == ["KBJ-IND-M", "KBJ-SGA-L"]
    assert len(data["foto"]) == 2
    assert data["foto"][0]["urutan"] == 0
    assert all(f["url"].startswith("/media/produk/") for f in data["foto"])

    produk = Produk.objects.get(pk=data["id"])
    assert produk.varian.count() == 2
    assert produk.foto.count() == 2
    for foto in produk.foto.all():
        assert (tmp_path / foto.gambar.name).exists()


def test_produk_baru_dengan_varian_aktif_bisa_dicetak_label_40x30(
    admin, kategori, motif
):
    body = _payload_produk(
        kategori, motif, nama="Batik Parang Baru", slug="batik-parang-baru"
    )
    body["varian"] = json.dumps(
        [
            {
                "warna": "indigo",
                "ukuran": "M",
                "sku": "",
                "harga_beli": 80_000,
                "aktif": True,
            }
        ]
    )
    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="multipart")
    assert response.status_code == 201, response.content
    data = response.json()
    assert len(data["varian"]) == 1

    varian = Varian.objects.get(pk=data["varian"][0]["id"])
    assert varian.produk_id == data["id"]
    assert varian.aktif is True
    assert varian.barcode and varian.qr_token

    label = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "40x30", "produk": data["id"], "salinan": 1},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert label.status_code == 200, label.content
    assert label["Content-Type"].startswith("application/pdf")
    assert label.content.startswith(b"%PDF")
    assert varian.barcode.encode() in label.content


def test_produk_baru_tanpa_varian_ditolak_saat_cetak_label(admin, kategori, motif):
    body = _payload_produk(
        kategori, motif, nama="Batik Tanpa Varian", slug="batik-tanpa-varian"
    )
    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="json")
    assert response.status_code == 201, response.content
    produk_id = response.json()["id"]

    label = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "40x30", "produk": produk_id, "salinan": 1},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert label.status_code == 400
    assert label.json()["varian"] == ["Produk tidak punya varian aktif."]


def test_varian_nonaktif_tidak_dianggap_varian_aktif(admin, kategori, motif):
    body = _payload_produk(
        kategori, motif, nama="Batik Varian Nonaktif", slug="batik-varian-nonaktif"
    )
    body["varian"] = json.dumps(
        [
            {
                "warna": "indigo",
                "ukuran": "M",
                "sku": "",
                "harga_beli": 80_000,
                "aktif": False,
            }
        ]
    )
    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="multipart")
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["varian"][0]["aktif"] is False

    label = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "40x30", "produk": data["id"], "salinan": 1},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert label.status_code == 400
    assert label.json()["varian"] == ["Produk tidak punya varian aktif."]


def test_edit_produk_tidak_merusak_varian_yang_ada(admin, produk, varian):
    barcode, qr_token = varian.barcode, varian.qr_token

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": "Kemeja Parang Baru", "harga": 400_000},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert [v["id"] for v in response.json()["varian"]] == [varian.pk]

    varian.refresh_from_db()
    assert varian.produk_id == produk.pk
    assert varian.aktif is True
    assert varian.sku == "KM-001-ID-L"
    assert varian.barcode == barcode
    assert varian.qr_token == qr_token

    label = admin.post(
        "/api/v1/katalog/label/",
        {"ukuran": "40x30", "produk": produk.pk, "salinan": 1},
        format="json",
        HTTP_ACCEPT="application/pdf",
    )
    assert label.status_code == 200
    assert label.content.startswith(b"%PDF")


def test_create_produk_gagal_tidak_meninggalkan_data_atau_file(
    admin, kategori, motif, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    body = _payload_produk(kategori, motif, slug="produk-gagal", nama="Produk Gagal")
    body["foto"] = [
        SimpleUploadedFile("baik.png", _png(), content_type="image/png"),
        SimpleUploadedFile("jahat.txt", b"bukan gambar", content_type="text/plain"),
    ]

    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="multipart")
    assert response.status_code == 400
    assert "foto" in response.json()
    assert not Produk.objects.filter(slug="produk-gagal").exists()
    assert not FotoProduk.objects.exists()
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_foto_utama_dan_file_terhapus_dari_storage(
    admin, produk, tmp_path, monkeypatch, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    pertama = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/foto/",
        {"gambar": SimpleUploadedFile("a.png", _png(), content_type="image/png")},
        format="multipart",
    ).json()
    kedua = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/foto/",
        {"gambar": SimpleUploadedFile("b.png", _png(), content_type="image/png")},
        format="multipart",
    ).json()

    response = admin.patch(
        f"/api/v1/katalog/kelola/foto/{kedua['id']}/",
        {"utama": True, "alt": "Tampak depan"},
        format="json",
    )
    assert response.status_code == 200, response.content

    data = admin.get(f"/api/v1/katalog/kelola/produk/{produk.pk}/").json()
    assert data["foto"][0]["id"] == kedua["id"]

    foto = FotoProduk.objects.get(pk=kedua["id"])
    lokasi = tmp_path / foto.gambar.name
    assert lokasi.exists()
    with django_capture_on_commit_callbacks(execute=True):
        assert (
            admin.delete(f"/api/v1/katalog/kelola/foto/{kedua['id']}/").status_code
            == 204
        )
    assert not lokasi.exists()

    data = admin.get(f"/api/v1/katalog/kelola/produk/{produk.pk}/").json()
    assert data["foto"][0]["id"] == pertama["id"]


def test_hapus_foto_yang_dibatalkan_tidak_menghapus_file(produk, tmp_path, monkeypatch):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    foto = FotoProduk.objects.create(
        produk=produk,
        gambar=SimpleUploadedFile("a.png", _png(), content_type="image/png"),
    )
    lokasi = tmp_path / foto.gambar.name
    foto_id = foto.pk
    assert lokasi.exists()

    with pytest.raises(RuntimeError):
        with transaction.atomic():
            foto.delete()
            raise RuntimeError("batalkan transaksi")

    assert FotoProduk.objects.filter(pk=foto_id).exists()
    assert lokasi.exists()


# --- Master data langsung dari form & slug otomatis ---


def test_kategori_baru_dari_form_idempoten_per_nama(admin):
    pertama = admin.post(
        "/api/v1/katalog/kelola/kategori/",
        {"nama": "  Batik Wanita  ", "slug": "batik-wanita", "label_pendek": "Wanita"},
        format="json",
    )
    assert pertama.status_code == 201, pertama.content
    assert pertama.json()["nama"] == "Batik Wanita"

    kedua = admin.post(
        "/api/v1/katalog/kelola/kategori/",
        {"nama": "batik wanita", "slug": "batik-wanita-lagi", "label_pendek": "Wanita"},
        format="json",
    )
    assert kedua.status_code == 200, kedua.content
    assert kedua.json()["id"] == pertama.json()["id"]
    assert Kategori.objects.filter(nama__iexact="batik wanita").count() == 1


def test_motif_baru_dari_form_idempoten_per_nama(admin):
    pertama = admin.post(
        "/api/v1/katalog/kelola/motif/",
        {"nama": "Sekar Jagad", "slug": "sekar-jagad"},
        format="json",
    )
    assert pertama.status_code == 201, pertama.content

    kedua = admin.post(
        "/api/v1/katalog/kelola/motif/",
        {"nama": "SEKAR JAGAD", "slug": "sekar-jagad-lagi"},
        format="json",
    )
    assert kedua.status_code == 200, kedua.content
    assert kedua.json()["id"] == pertama.json()["id"]


def test_atribut_baru_master_slug_otomatis_dan_unik_per_jenis(admin):
    teknik = admin.post(
        "/api/v1/katalog/kelola/atribut/",
        {"jenis": "teknik", "nama": "Batik Printing"},
        format="json",
    )
    assert teknik.status_code == 201, teknik.content
    assert teknik.json()["slug"] == "batik-printing"

    # Nama sama (beda kapital) dalam jenis yang sama mengembalikan baris lama.
    ulang = admin.post(
        "/api/v1/katalog/kelola/atribut/",
        {"jenis": "teknik", "nama": "batik printing"},
        format="json",
    )
    assert ulang.status_code == 200, ulang.content
    assert ulang.json()["id"] == teknik.json()["id"]
    assert (
        AtributProduk.objects.filter(
            jenis="teknik", nama__iexact="batik printing"
        ).count()
        == 1
    )

    # Slug sama boleh dipakai jenis lain.
    bentuk = admin.post(
        "/api/v1/katalog/kelola/atribut/",
        {"jenis": "bentuk", "nama": "Batik Printing"},
        format="json",
    )
    assert bentuk.status_code == 201, bentuk.content
    assert bentuk.json()["slug"] == "batik-printing"

    daftar = admin.get("/api/v1/katalog/kelola/atribut/?jenis=bentuk").json()
    assert {baris["jenis"] for baris in daftar} == {"bentuk"}


def test_alur_input_teks_master_sampai_produk(admin, motif):
    """Simulasi form: teks baru dibuat jadi master, lalu dipakai produk berikutnya."""
    kategori = admin.post(
        "/api/v1/katalog/kelola/kategori/",
        {"nama": "  Sarung ", "slug": "sarung", "label_pendek": "Sarung"},
        format="json",
    )
    assert kategori.status_code == 201, kategori.content
    bentuk = admin.post(
        "/api/v1/katalog/kelola/atribut/",
        {"jenis": "bentuk", "nama": "Sarung"},
        format="json",
    )
    assert bentuk.status_code == 201, bentuk.content

    def buat(nama, kategori_id):
        return admin.post(
            "/api/v1/katalog/kelola/produk/",
            {
                "nama": nama,
                "slug": "",
                "kategori": kategori_id,
                "jenis": "batik",
                "teknik": "cap",
                "motif": motif.slug,
                "bentuk": bentuk.json()["slug"],
                "warna_utama": "indigo",
                "harga": 150_000,
            },
            format="json",
        )

    pertama = buat("Sarung Batik Satu", kategori.json()["id"])
    assert pertama.status_code == 201, pertama.content
    assert pertama.json()["kategori"] == kategori.json()["id"]

    # Input berikutnya beda kapital/spasi harus memakai master yang sama.
    lagi = admin.post(
        "/api/v1/katalog/kelola/kategori/",
        {"nama": "sarung", "slug": "sarung-lagi", "label_pendek": "Sarung"},
        format="json",
    )
    assert lagi.status_code == 200, lagi.content
    assert lagi.json()["id"] == kategori.json()["id"]

    kedua = buat("Sarung Batik Dua", lagi.json()["id"])
    assert kedua.status_code == 201, kedua.content
    assert Kategori.objects.filter(nama__iexact="sarung").count() == 1


def test_slug_produk_otomatis_dan_unik(admin, kategori, motif):
    def buat(nama):
        body = _payload_produk(kategori, motif, nama=nama)
        body.pop("slug")
        return admin.post("/api/v1/katalog/kelola/produk/", body, format="json")

    pertama = buat("Kemeja Batik Parang")
    assert pertama.status_code == 201, pertama.content
    assert pertama.json()["slug"] == "kemeja-batik-parang"

    # Nama berbeda yang menghasilkan slug sama mendapat akhiran urut.
    kedua = buat("Kemeja-Batik-Parang")
    assert kedua.status_code == 201, kedua.content
    assert kedua.json()["slug"] == "kemeja-batik-parang-2"


def test_slug_lama_tetap_saat_form_edit_mengosongkan_slug(admin, produk):
    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"slug": "", "harga": 400_000},
        format="json",
    )
    assert response.status_code == 200, response.content
    produk.refresh_from_db()
    assert produk.slug == "kemeja-parang-indigo"


def test_teknik_dan_warna_dari_master_diterima_produk(admin, kategori, motif):
    body = _payload_produk(
        kategori,
        motif,
        nama="Kemeja Printing Maroon",
        teknik="batik-printing",
        warna_utama="maroon",
    )
    response = admin.post("/api/v1/katalog/kelola/produk/", body, format="json")
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["teknik"] == "batik-printing"
    assert data["warna_utama"] == "maroon"


def test_edit_produk_tidak_menghapus_foto_lama(admin, produk, tmp_path, monkeypatch):
    monkeypatch.setattr(
        FotoProduk._meta.get_field("gambar"),
        "storage",
        FileSystemStorage(location=tmp_path),
    )
    foto = admin.post(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/foto/",
        {"gambar": SimpleUploadedFile("a.png", _png(), content_type="image/png")},
        format="multipart",
    ).json()

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": "Kemeja Parang Baru"},
        format="json",
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert [f["id"] for f in data["foto"]] == [foto["id"]]
    assert FotoProduk.objects.filter(pk=foto["id"]).exists()


def test_edit_admin_tercermin_di_katalog_publik(admin, produk, varian):
    tamu = APIClient()
    url = f"/api/v1/katalog/produk/{produk.slug}/"
    assert tamu.get(url).json()["nama"] == "Kemeja Parang Indigo"

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"nama": "Kemeja Parang Baru", "harga": 400_000},
        format="json",
    )
    assert response.status_code == 200, response.content
    detail = tamu.get(url).json()
    assert detail["nama"] == "Kemeja Parang Baru"
    assert detail["harga"] == 400_000
    nama_daftar = [
        p["nama"] for p in tamu.get("/api/v1/katalog/produk/").json()["hasil"]
    ]
    assert "Kemeja Parang Baru" in nama_daftar

    response = admin.patch(
        f"/api/v1/katalog/kelola/produk/{produk.pk}/",
        {"aktif": False},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert tamu.get(url).status_code == 404
    assert tamu.get("/api/v1/katalog/produk/").json()["jumlah"] == 0


def test_edit_kategori_dan_motif_admin_tercermin_di_publik(
    admin, produk, kategori, motif
):
    tamu = APIClient()
    url = f"/api/v1/katalog/produk/{produk.slug}/"
    assert tamu.get(url).json()["kategori"]["nama"] == "Batik Pria"

    response = admin.patch(
        f"/api/v1/katalog/kelola/kategori/{kategori.pk}/",
        {"nama": "Pria Dewasa", "slug": "batik-pria", "label_pendek": "Pria"},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert tamu.get(url).json()["kategori"]["nama"] == "Pria Dewasa"

    response = admin.patch(
        f"/api/v1/katalog/kelola/motif/{motif.pk}/",
        {"nama": "Parang Baru", "slug": "parang-baru", "deskripsi": ""},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert tamu.get(url).json()["motif"] == "parang-baru"
