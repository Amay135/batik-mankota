"""Penanganan HTTP nyata klien Biteship: header, 4xx, 5xx, jaringan, respons tidak valid."""

import io
import json
import logging
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from apps.orders import biteship


@pytest.fixture
def biteship_palsu():
    """Timpa fixture conftest: tes ini memakai `_request` asli dengan urlopen palsu."""
    return None


def _http_error(url, code, body: bytes):
    return urllib.error.HTTPError(url, code, "Error", hdrs=None, fp=io.BytesIO(body))


class _Res:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@pytest.mark.parametrize(
    "produksi,key,valid",
    [
        (False, "biteship_test.kunci-uji", True),
        (True, "biteship_live.kunci-produksi", True),
        (True, "biteship_test.kunci-uji", False),
        (False, "biteship_live.kunci-produksi", False),
        (False, "", False),
        (True, "", False),
        (False, "kunci-tidak-dikenal", False),
        (True, "biteship_asing.kunci", False),
    ],
)
def test_kunci_biteship_harus_sesuai_mode_sebelum_request(
    settings, monkeypatch, produksi, key, valid
):
    settings.BITESHIP_IS_PRODUCTION = produksi
    settings.BITESHIP_API_KEY = key
    dipanggil = []

    def urlopen(req, timeout=None):
        dipanggil.append(req.full_url)
        return _Res(b'{"pricing": []}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    if valid:
        assert biteship.cari_tarif("57126", []) == []
        assert dipanggil
    else:
        with pytest.raises(biteship.PengirimanError) as exc:
            biteship.cari_tarif("57126", [])
        assert not dipanggil
        if key:
            assert key not in str(exc.value.detail)


def test_request_mengirim_user_agent_kustom_dan_kunci(monkeypatch):
    ditangkap = {}

    def urlopen(req, timeout=None):
        ditangkap["ua"] = req.get_header("User-agent")
        ditangkap["auth"] = req.get_header("Authorization")
        ditangkap["url"] = req.full_url
        return _Res(b'{"pricing": []}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert biteship.cari_tarif("57126", []) == []
    assert ditangkap["ua"] == "BatikMankota/1.0 (+https://mankota.id)"
    assert ditangkap["auth"] == "biteship_test.kunci"
    assert ditangkap["url"] == "https://api.biteship.com/v1/rates/couriers"


def test_http_4xx_menjadi_pengiriman_ditolak_dengan_pesan_provider(monkeypatch, caplog):
    def urlopen(req, timeout=None):
        raise _http_error(
            req.full_url,
            400,
            json.dumps({"error": "Destination postal code not found"}).encode(),
        )

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level("WARNING"):
        with pytest.raises(biteship.PengirimanDitolak) as exc:
            biteship.cari_tarif("00000", [])
    assert exc.value.status_code == 422
    assert "Destination postal code not found" in str(exc.value.detail)
    assert "Biteship HTTP 400" in caplog.text
    assert "biteship_test.kunci" not in caplog.text


@pytest.mark.parametrize("kode", [401, 403])
def test_http_401_403_dicatat_tanpa_kunci(monkeypatch, caplog, kode):
    def urlopen(req, timeout=None):
        raise _http_error(req.full_url, kode, b'{"error":"Unauthorized"}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level("WARNING"):
        with pytest.raises(biteship.PengirimanDitolak):
            biteship.cari_tarif("57126", [])
    assert f"Biteship HTTP {kode}" in caplog.text
    assert "biteship_test.kunci" not in caplog.text


def test_http_5xx_menjadi_pengiriman_error(monkeypatch, caplog):
    def urlopen(req, timeout=None):
        raise _http_error(req.full_url, 503, b"service unavailable")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level(logging.ERROR):
        with pytest.raises(biteship.PengirimanError) as exc:
            biteship.cari_tarif("57126", [])
    assert exc.value.status_code == 502
    assert "Biteship HTTP 503" in caplog.text
    assert "biteship_test.kunci" not in caplog.text


def test_gangguan_jaringan_timeout_dan_json_rusak_menjadi_pengiriman_error(
    monkeypatch, caplog
):
    batas = []

    for kesalahan in (
        urllib.error.URLError("putus"),
        TimeoutError("habis waktu"),
        json.JSONDecodeError("rusak", "{", 0),
    ):

        def urlopen(req, timeout=None, _e=kesalahan):
            batas.append(timeout)
            raise _e

        monkeypatch.setattr(urllib.request, "urlopen", urlopen)
        with caplog.at_level("WARNING"):
            with pytest.raises(biteship.PengirimanError):
                biteship.ambil_tracking("trk-1")
    assert batas == [biteship.TIMEOUT_DETIK] * 3
    assert "Biteship tidak dapat dihubungi" in caplog.text
    assert "biteship_test.kunci" not in caplog.text


def _pesanan():
    return SimpleNamespace(
        nomor="MK-UJI-1",
        nama_lengkap="Rina",
        whatsapp="0812",
        email="rina@email.com",
        alamat="Jl. A",
        kecamatan="Laweyan",
        kota="Surakarta",
        provinsi="Jawa Tengah",
        kode_pos="57148",
        kurir_kode="jne",
        layanan_kode="reg",
    )


@pytest.mark.parametrize(
    "body",
    [
        {"success": True},
        {"success": True, "id": "", "courier": {"tracking_id": "trk-1"}},
        {"success": False, "id": "bsid-1", "courier": {"tracking_id": "trk-1"}},
        {"success": True, "id": "bsid-1", "courier": "bukan-objek"},
        [{"id": "bsid-1"}],
    ],
)
def test_buat_order_200_ambigu_bukan_sukses(monkeypatch, body):
    def urlopen(req, timeout=None):
        return _Res(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(biteship.PengirimanError):
        biteship.buat_order(_pesanan(), [])


@pytest.mark.parametrize(
    "body",
    [
        {"success": True, "id": "bsid-1", "courier": {}},
        {"success": True, "id": "bsid-1"},
        {"success": True, "id": "bsid-1", "courier": None},
    ],
)
def test_buat_order_200_sukses_tanpa_tracking_diterima(monkeypatch, body):
    """Order sudah dibuat (ada id) tetapi tracking belum tersedia dari kurir."""

    def urlopen(req, timeout=None):
        return _Res(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert biteship.buat_order(_pesanan(), [])["id"] == "bsid-1"


@pytest.mark.parametrize(
    "body",
    [
        {"success": False, "error": "Area tidak dilayani"},
        {"success": False},
        {"success": False, "id": "", "error": "Ditolak"},
    ],
)
def test_buat_order_200_success_false_tanpa_id_adalah_ditolak(monkeypatch, body):
    def urlopen(req, timeout=None):
        return _Res(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(biteship.PengirimanDitolak) as exc:
        biteship.buat_order(_pesanan(), [])
    if body.get("error"):
        assert body["error"] in str(exc.value.detail)


def test_buat_order_200_lengkap_dikembalikan(monkeypatch):
    body = {
        "success": True,
        "id": "bsid-1",
        "courier": {"tracking_id": "trk-1", "waybill_id": "RESI1"},
    }

    def urlopen(req, timeout=None):
        return _Res(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert biteship.buat_order(_pesanan(), [])["id"] == "bsid-1"


def test_buat_order_json_tidak_valid_menjadi_pengiriman_error(monkeypatch):
    def urlopen(req, timeout=None):
        return _Res(b"<html>bukan json</html>")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(biteship.PengirimanError):
        biteship.buat_order(_pesanan(), [])


@pytest.mark.parametrize(
    "body",
    [
        {"success": False, "status": "delivered"},
        {"success": True, "id": "trk-lain", "status": "delivered"},
        {
            "success": True,
            "courier": {"tracking_id": "trk-lain"},
            "status": "delivered",
        },
        ["bukan", "objek"],
    ],
)
def test_ambil_tracking_identitas_atau_bentuk_tidak_valid_ditolak(monkeypatch, body):
    def urlopen(req, timeout=None):
        return _Res(json.dumps(body).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(biteship.PengirimanError):
        biteship.ambil_tracking("trk-1")


def test_ambil_tracking_sah_dikembalikan(monkeypatch):
    def urlopen(req, timeout=None):
        return _Res(
            json.dumps(
                {
                    "success": True,
                    "id": "trk-1",
                    "courier": {"tracking_id": "trk-1"},
                    "status": "delivered",
                }
            ).encode()
        )

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert biteship.ambil_tracking("trk-1")["status"] == "delivered"
