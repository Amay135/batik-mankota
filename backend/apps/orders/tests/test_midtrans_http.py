"""Penanganan respons HTTP Midtrans (404 transaksi belum ada, 5xx, jaringan)."""

import hashlib
import io
import json
import urllib.error
import urllib.request

import pytest

from apps.orders import midtrans


def _http_error(url, code, body: bytes):
    return urllib.error.HTTPError(url, code, "Error", hdrs=None, fp=io.BytesIO(body))


def _notif(order_id="MK-1", status_code="200", gross_amount="1.00", kunci=""):
    n = {
        "order_id": order_id,
        "status_code": status_code,
        "gross_amount": gross_amount,
    }
    raw = order_id + status_code + gross_amount + kunci
    n["signature_key"] = hashlib.sha512(raw.encode()).hexdigest()
    return n


@pytest.fixture(autouse=True)
def _kunci(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_SIGNATURE_KEY = ""
    settings.MIDTRANS_SIGNATURE_KEY_PREVIOUS = ""
    settings.MIDTRANS_IS_PRODUCTION = False


def test_status_transaksi_mengembalikan_none_untuk_http_404_belum_ada(monkeypatch):
    def urlopen(req, timeout=None):
        raise _http_error(
            req.full_url, 404, json.dumps({"status_code": "404"}).encode()
        )

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert midtrans.status_transaksi("MK-261226-00001") is None


def test_status_transaksi_http_404_tanpa_status_code_tetap_gateway_error(monkeypatch):
    def urlopen(req, timeout=None):
        raise _http_error(req.full_url, 404, b"not found")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(midtrans.GatewayError):
        midtrans.status_transaksi("MK-261226-00001")


def test_http_500_menjadi_gateway_error_dan_dicatat_tanpa_kunci(monkeypatch, caplog):
    def urlopen(req, timeout=None):
        raise _http_error(req.full_url, 500, b'{"status_message":"error"}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level("WARNING"):
        with pytest.raises(midtrans.GatewayError):
            midtrans.status_transaksi("MK-261226-00001")
    teks = caplog.text
    assert "Midtrans HTTP 500" in teks
    assert "SB-Mid-server-uji" not in teks


@pytest.mark.parametrize("kode", [401, 403])
def test_http_401_403_menjadi_gateway_error_dan_dicatat_tanpa_kunci(
    monkeypatch, caplog, kode
):
    def urlopen(req, timeout=None):
        raise _http_error(req.full_url, kode, b'{"error":"Access denied"}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level("WARNING"):
        with pytest.raises(midtrans.GatewayError):
            midtrans.status_transaksi("MK-261226-00001")
    assert f"Midtrans HTTP {kode}" in caplog.text
    assert "SB-Mid-server-uji" not in caplog.text


def test_gangguan_jaringan_menjadi_gateway_error(monkeypatch):
    def urlopen(req, timeout=None):
        raise urllib.error.URLError("putus")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(midtrans.GatewayError):
        midtrans.status_transaksi("MK-261226-00001")


def test_timeout_midtrans_dicatat_dan_memakai_batas_waktu(monkeypatch, caplog):
    batas = []

    def urlopen(req, timeout=None):
        batas.append(timeout)
        raise TimeoutError("habis waktu")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with caplog.at_level("WARNING"):
        with pytest.raises(midtrans.GatewayError):
            midtrans.status_transaksi("MK-261226-00001")
    assert batas == [midtrans.TIMEOUT_DETIK]
    assert "Midtrans tidak dapat dihubungi (TimeoutError)" in caplog.text
    assert "SB-Mid-server-uji" not in caplog.text


def test_signature_valid_tanpa_server_key_atau_mode_salah_false(settings):
    notif = {
        "order_id": "MK-1",
        "status_code": "200",
        "gross_amount": "1.00",
        "signature_key": "x",
    }
    settings.MIDTRANS_SERVER_KEY = ""
    assert midtrans.signature_valid(notif) is False
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_IS_PRODUCTION = True
    assert midtrans.signature_valid(notif) is False
    settings.MIDTRANS_SERVER_KEY = "Mid-server-produksi"
    settings.MIDTRANS_IS_PRODUCTION = False
    assert midtrans.signature_valid(notif) is False


def test_kunci_server_dan_client_tidak_sesuai_mode_ditolak(settings):
    settings.MIDTRANS_IS_PRODUCTION = True
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    with pytest.raises(midtrans.GatewayError):
        midtrans.status_transaksi("MK-1")
    settings.MIDTRANS_IS_PRODUCTION = False
    settings.MIDTRANS_SERVER_KEY = "Mid-server-produksi"
    with pytest.raises(midtrans.GatewayError):
        midtrans.status_transaksi("MK-1")
    settings.MIDTRANS_IS_PRODUCTION = True
    settings.MIDTRANS_SERVER_KEY = "Mid-server-produksi"
    settings.MIDTRANS_CLIENT_KEY = "SB-Mid-client-uji"
    with pytest.raises(midtrans.GatewayError):
        midtrans.client_key()


def test_client_key_non_sb_diterima_di_sandbox(settings):
    settings.MIDTRANS_IS_PRODUCTION = False
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_CLIENT_KEY = "Mid-client-baru"
    assert midtrans._server_key() == "SB-Mid-server-uji"
    assert midtrans.client_key() == "Mid-client-baru"


def test_client_key_kosong_ditolak_saat_server_key_terisi(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_CLIENT_KEY = ""
    with pytest.raises(midtrans.GatewayError) as exc:
        midtrans.client_key()
    assert "belum dikonfigurasi" in str(exc.value.detail)
    assert "SB-Mid-server-uji" not in str(exc.value.detail)


def test_kunci_kosong_ditolak_dengan_pesan_jelas(settings):
    settings.MIDTRANS_SERVER_KEY = ""
    settings.MIDTRANS_CLIENT_KEY = ""
    with pytest.raises(midtrans.GatewayError) as server:
        midtrans._server_key()
    assert "belum dikonfigurasi" in str(server.value.detail)
    with pytest.raises(midtrans.GatewayError) as client:
        midtrans.client_key()
    assert "belum dikonfigurasi" in str(client.value.detail)


@pytest.mark.parametrize(
    "produksi,server,client",
    [
        (False, "SB-Mid-server-uji", "SB-Mid-client-uji"),
        (False, "SB-Mid-server-uji", "Mid-client-baru"),
        (True, "Mid-server-produksi", "Mid-client-produksi"),
    ],
)
def test_pasangan_kunci_sesuai_mode_diterima(settings, produksi, server, client):
    settings.MIDTRANS_IS_PRODUCTION = produksi
    settings.MIDTRANS_SERVER_KEY = server
    settings.MIDTRANS_CLIENT_KEY = client
    assert midtrans._server_key() == server
    assert midtrans.client_key() == client


@pytest.mark.parametrize(
    "produksi,server,client",
    [
        (False, "SB-Mid-server-uji", ""),
        (False, "", "SB-Mid-client-uji"),
        (True, "Mid-server-produksi", ""),
        (True, "", "Mid-client-produksi"),
        (True, "Mid-server-produksi", "SB-Mid-client-uji"),
    ],
)
def test_konfigurasi_tidak_lengkap_atau_tercampur_ditolak(
    settings, produksi, server, client
):
    settings.MIDTRANS_IS_PRODUCTION = produksi
    settings.MIDTRANS_SERVER_KEY = server
    settings.MIDTRANS_CLIENT_KEY = client
    galat = []
    for fungsi in (midtrans._server_key, midtrans.client_key):
        try:
            fungsi()
        except midtrans.GatewayError as exc:
            galat.append(exc)
    assert galat
    for exc in galat:
        if server:
            assert server not in str(exc.detail)
        if client:
            assert client not in str(exc.detail)


# ---------- Signature Secret Key ----------


def test_signature_valid_dengan_signature_key_terpisah(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    assert midtrans.signature_valid(_notif(kunci="sig-baru-rahasia")) is True
    # Server Key tidak lagi otomatis menjadi fallback saat Signature Key terisi.
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-server-uji")) is False


def test_signature_valid_dengan_previous_key_selama_rotasi(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    settings.MIDTRANS_SIGNATURE_KEY_PREVIOUS = "sig-lama-rahasia"
    assert midtrans.signature_valid(_notif(kunci="sig-baru-rahasia")) is True
    assert midtrans.signature_valid(_notif(kunci="sig-lama-rahasia")) is True
    assert midtrans.signature_valid(_notif(kunci="sig-lain")) is False
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-server-uji")) is False


def test_signature_invalid_dan_client_key_ditolak(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_CLIENT_KEY = "SB-Mid-client-uji"
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    assert midtrans.signature_valid(_notif(kunci="salah")) is False
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-client-uji")) is False
    settings.MIDTRANS_SIGNATURE_KEY = ""
    # Mode legacy tetap memakai Server Key, bukan Client Key.
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-client-uji")) is False
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-server-uji")) is True


def test_signature_valid_legacy_tanpa_signature_key_memakai_server_key(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    assert midtrans.signature_valid(_notif(kunci="SB-Mid-server-uji")) is True
    assert midtrans.signature_valid(_notif(kunci="lain")) is False


def test_signature_key_tanpa_server_key_atau_mode_salah_ditolak(settings):
    settings.MIDTRANS_SERVER_KEY = ""
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    assert midtrans.signature_valid(_notif(kunci="sig-baru-rahasia")) is False
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-uji"
    settings.MIDTRANS_IS_PRODUCTION = True
    assert midtrans.signature_valid(_notif(kunci="sig-baru-rahasia")) is False
