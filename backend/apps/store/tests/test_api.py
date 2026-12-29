import time
from io import BytesIO

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.inventory.models import StockMovement
from apps.orders.models import Pesanan
from apps.store import services
from apps.store.models import StoreSettings

PASSWORD = "rahasia-kuat-1"
URL = "/api/v1/pengaturan/"


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    cache.clear()


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
    )


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pelanggan",
    )


def _client_2fa(user):
    client = APIClient()
    client.force_login(user)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = user.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


@pytest.fixture
def admin_client(admin):
    return _client_2fa(admin)


def _png(nama="logo.png"):
    buffer = BytesIO()
    Image.new("RGB", (12, 12), "red").save(buffer, format="PNG")
    return SimpleUploadedFile(nama, buffer.getvalue(), content_type="image/png")


def test_get_membuat_default_saat_tabel_kosong(admin_client):
    assert not StoreSettings.objects.exists()

    response = admin_client.get(URL)

    assert response.status_code == 200
    assert response.json()["nama_toko"] == "Batik Mankota"
    assert StoreSettings.objects.count() == 1


def test_update_dan_persisten_setelah_reload(admin_client):
    payload = {
        "nama_toko": "Batik Mankota Jogja",
        "deskripsi": "Batik tulis dan cap.",
        "alamat": "Jl. Malioboro 1",
        "kota": "Yogyakarta",
        "provinsi": "DI Yogyakarta",
        "kode_pos": "55271",
        "telepon": "0812-3456-7890",
        "email": "toko@mankota.test",
        "jam_buka": "08:00",
        "jam_tutup": "20:00",
        "hari_operasional": ["senin", "selasa", "rabu"],
        "pengumuman": "Tutup saat libur nasional.",
    }

    response = admin_client.patch(URL, payload, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["telepon"] == "081234567890"
    assert response.json()["jam_tutup"] == "20:00:00"

    instance = StoreSettings.objects.get(pk=1)
    assert instance.nama_toko == "Batik Mankota Jogja"
    assert instance.hari_operasional == ["senin", "selasa", "rabu"]

    lagi = admin_client.get(URL).json()
    assert lagi["nama_toko"] == "Batik Mankota Jogja"
    assert lagi["email"] == "toko@mankota.test"


def test_patch_parsial_tidak_mengubah_field_lain(admin_client):
    admin_client.patch(URL, {"nama_toko": "Toko A", "kota": "Solo"}, format="json")

    response = admin_client.patch(URL, {"kota": "Klaten"}, format="json")

    assert response.status_code == 200
    assert response.json()["nama_toko"] == "Toko A"
    assert response.json()["kota"] == "Klaten"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"nama_toko": "   "}, "nama_toko"),
        ({"email": "bukan-email"}, "email"),
        ({"telepon": "12ab"}, "telepon"),
        ({"telepon": "abc"}, "telepon"),
        ({"hari_operasional": ["senin", "senin"]}, "hari_operasional"),
        ({"hari_operasional": ["hari-libur"]}, "hari_operasional"),
        ({"jam_buka": "08:00"}, "jam_buka"),
        ({"jam_buka": "20:00", "jam_tutup": "08:00"}, "jam_tutup"),
    ],
)
def test_validasi_input(admin_client, payload, field):
    response = admin_client.patch(URL, payload, format="json")

    assert response.status_code == 400
    assert field in response.json()


def test_upload_ganti_dan_hapus_logo(admin_client):
    response = admin_client.patch(URL, {"logo": _png()}, format="multipart")

    assert response.status_code == 200, response.content
    url = response.json()["logo_url"]
    assert url.startswith("http://testserver/media/toko/")
    assert StoreSettings.objects.get(pk=1).logo

    admin_client.patch(URL, {"logo": _png("logo-baru.png")}, format="multipart")
    assert StoreSettings.objects.get(pk=1).logo

    response = admin_client.delete("/api/v1/pengaturan/logo/")

    assert response.status_code == 204
    assert admin_client.get(URL).json()["logo_url"] is None


def test_upload_logo_bukan_gambar_ditolak(admin_client):
    berkas = SimpleUploadedFile("logo.png", b"bukan gambar", content_type="image/png")

    response = admin_client.patch(URL, {"logo": berkas}, format="multipart")

    assert response.status_code == 400
    assert "logo" in response.json()


def test_upload_invalid_tidak_mengganti_logo_lama(admin_client):
    admin_client.patch(URL, {"logo": _png("lama.png")}, format="multipart")
    nama_lama = StoreSettings.objects.get(pk=1).logo.name

    berkas = SimpleUploadedFile("rusak.png", b"bukan gambar", content_type="image/png")
    response = admin_client.patch(URL, {"logo": berkas}, format="multipart")

    assert response.status_code == 400
    assert StoreSettings.objects.get(pk=1).logo.name == nama_lama


def test_simpan_logo_gagal_tidak_menghapus_logo_lama(
    admin_client, monkeypatch, tmp_path
):
    admin_client.patch(URL, {"logo": _png("lama.png")}, format="multipart")
    instance = StoreSettings.objects.get(pk=1)
    nama_lama = instance.logo.name

    def gagal(*args, **kwargs):
        raise RuntimeError("db gagal")

    monkeypatch.setattr(instance, "save", gagal)
    with pytest.raises(RuntimeError):
        services.simpan_logo(instance, _png("baru.png"))

    assert (tmp_path / nama_lama).exists()
    assert StoreSettings.objects.get(pk=1).logo.name == nama_lama


def test_berkas_logo_konsisten_setelah_commit(
    admin_client, django_capture_on_commit_callbacks, tmp_path
):
    admin_client.patch(URL, {"logo": _png("lama.png")}, format="multipart")
    nama_lama = StoreSettings.objects.get(pk=1).logo.name

    with django_capture_on_commit_callbacks(execute=True):
        admin_client.patch(URL, {"logo": _png("baru.png")}, format="multipart")
    nama_baru = StoreSettings.objects.get(pk=1).logo.name

    assert nama_baru != nama_lama
    assert (tmp_path / nama_baru).exists()
    assert not (tmp_path / nama_lama).exists()

    with django_capture_on_commit_callbacks(execute=True):
        assert admin_client.delete("/api/v1/pengaturan/logo/").status_code == 204
    assert not (tmp_path / nama_baru).exists()


def test_singleton_tidak_bisa_duplikat(db):
    pertama = StoreSettings.objects.create(nama_toko="Toko A")

    assert pertama.pk == 1
    with pytest.raises(IntegrityError), transaction.atomic():
        StoreSettings.objects.create(nama_toko="Toko B")
    assert StoreSettings.objects.count() == 1


def test_upload_logo_lebih_5mb_ditolak():
    from types import SimpleNamespace

    from rest_framework.exceptions import ValidationError

    from apps.catalog.services import proses_gambar

    with pytest.raises(ValidationError):
        proses_gambar(
            SimpleNamespace(size=5 * 1024 * 1024 + 1),
            sisi_maks=800,
            folder="toko",
            kunci="logo",
        )


def test_tidak_mengekspos_secret(admin_client):
    with override_settings(MIDTRANS_SERVER_KEY="jangan-bocor"):
        body = admin_client.get(URL).content.decode()

    assert "jangan-bocor" not in body
    assert "server_key" not in body.lower()
    assert "client_key" not in body.lower()


def test_tidak_mengubah_pesanan_atau_stok(admin_client):
    sebelum = (Pesanan.objects.count(), StockMovement.objects.count())

    admin_client.patch(URL, {"nama_toko": "Toko Baru"}, format="json")

    assert (Pesanan.objects.count(), StockMovement.objects.count()) == sebelum


def test_menampilkan_info_pengiriman_dan_pembayaran_read_only(admin_client):
    data = admin_client.get(URL).json()

    assert data["zona_waktu"] == "Asia/Jakarta"
    assert data["pengiriman"]["penyedia"] == "Biteship"
    assert "JNE" in data["pengiriman"]["kurir"]
    assert data["pengiriman"]["gratis_ongkir_min"] == 750000
    assert {metode["kode"] for metode in data["pembayaran"]} == {
        "transfer_bank",
        "qris",
        "dompet_digital",
    }


def test_akses_admin_kasir_user_dan_guest(admin, kasir, user):
    tanpa_2fa = APIClient()
    tanpa_2fa.force_login(admin)
    kasir_client = APIClient()
    kasir_client.force_login(kasir)
    user_client = APIClient()
    user_client.force_login(user)

    assert tanpa_2fa.get(URL).status_code == 403
    assert tanpa_2fa.patch(URL, {}, format="json").status_code == 403
    assert kasir_client.get(URL).status_code == 403
    assert user_client.get(URL).status_code == 403
    assert APIClient().get(URL).status_code == 401


def test_method_yang_tidak_didukung_ditolak(admin_client):
    assert admin_client.post(URL, {}, format="json").status_code == 405
    assert admin_client.put(URL, {}, format="json").status_code == 405
    assert admin_client.delete(URL).status_code == 405
    assert admin_client.get("/api/v1/pengaturan/logo/").status_code == 405


def test_public_endpoint_hanya_data_profil(admin_client):
    admin_client.patch(
        URL,
        {
            "nama_toko": "Batik Mankota",
            "alamat": "Jl. Malioboro 1",
            "telepon": "081234567890",
        },
        format="json",
    )

    client = APIClient()
    response = client.get("/api/v1/pengaturan/publik/")

    assert response.status_code == 200
    # Set eksplisit: field baru tidak boleh bocor ke publik tanpa sengaja.
    assert set(response.json()) == {
        "nama_toko",
        "logo_url",
        "deskripsi",
        "alamat",
        "kota",
        "provinsi",
        "kode_pos",
        "telepon",
        "email",
        "jam_buka",
        "jam_tutup",
        "hari_operasional",
        "pengumuman",
    }
    assert response.json()["nama_toko"] == "Batik Mankota"
    assert response.json()["alamat"] == "Jl. Malioboro 1"
    assert (
        client.post("/api/v1/pengaturan/publik/", {}, format="json").status_code == 405
    )


def test_public_default_tanpa_login_saat_tabel_kosong(db):
    response = APIClient().get("/api/v1/pengaturan/publik/")

    assert response.status_code == 200
    data = response.json()
    assert data["nama_toko"] == "Batik Mankota"
    assert data["logo_url"] is None
    assert data["hari_operasional"] == []


def test_public_mencerminkan_perubahan_admin_dan_tidak_mengekspos_internal(
    admin_client,
):
    client = APIClient()
    assert client.get("/api/v1/pengaturan/publik/").json()["nama_toko"] == (
        "Batik Mankota"
    )

    admin_client.patch(
        URL,
        {
            "nama_toko": "Batik Mankota Baru",
            "deskripsi": "Batik pilihan.",
            "alamat": "Jl. Baru 2",
            "kota": "Klaten",
            "provinsi": "Jawa Tengah",
            "kode_pos": "57411",
            "telepon": "081234567890",
            "email": "baru@mankota.test",
            "jam_buka": "09:00",
            "jam_tutup": "17:00",
            "hari_operasional": ["senin", "rabu"],
            "pengumuman": "Tutup hari Minggu.",
        },
        format="json",
    )

    response = client.get("/api/v1/pengaturan/publik/")
    data = response.json()
    assert data["nama_toko"] == "Batik Mankota Baru"
    assert data["deskripsi"] == "Batik pilihan."
    assert data["kota"] == "Klaten"
    assert data["telepon"] == "081234567890"
    assert data["email"] == "baru@mankota.test"
    assert data["jam_buka"] == "09:00:00"
    assert data["hari_operasional"] == ["senin", "rabu"]
    assert data["pengumuman"] == "Tutup hari Minggu."
    # Konfigurasi internal/kredensial tidak ikut keluar.
    for terlarang in ("pengiriman", "pembayaran", "zona_waktu", "diperbarui"):
        assert terlarang not in data


def test_public_logo_dan_invalidasi_cache(admin_client):
    admin_client.patch(URL, {"logo": _png()}, format="multipart")
    client = APIClient()
    url_logo = client.get("/api/v1/pengaturan/publik/").json()["logo_url"]
    assert url_logo.startswith("http://testserver/media/toko/")

    admin_client.delete("/api/v1/pengaturan/logo/")
    assert client.get("/api/v1/pengaturan/publik/").json()["logo_url"] is None
