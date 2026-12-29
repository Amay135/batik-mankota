"""Klien tipis Midtrans (Snap + status API). Hanya stdlib agar tidak menambah dependensi.

Semua panggilan jaringan lewat `_request`, sehingga test cukup mengganti satu fungsi.
"""

import base64
import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)
TIMEOUT_DETIK = 15


class GatewayError(APIException):
    status_code = 502
    default_detail = "Layanan pembayaran sedang bermasalah. Coba lagi sebentar."
    default_code = "gateway_error"


def produksi() -> bool:
    return bool(getattr(settings, "MIDTRANS_IS_PRODUCTION", False))


def _mode_cocok(key: str) -> bool:
    """Guard sementara Server Key: `SB-` = sandbox. Prefix bukan kontrak resmi Midtrans
    (bisa berubah), jadi verifikasi runtime sandbox/produksi tetap wajib dilakukan."""
    return key.startswith("SB-") == (not produksi())


def _server_key() -> str:
    key = getattr(settings, "MIDTRANS_SERVER_KEY", "")
    if not key:
        raise GatewayError(detail="Kunci Midtrans belum dikonfigurasi.")
    if not _mode_cocok(key):
        raise GatewayError(
            detail="Konfigurasi Midtrans tidak sesuai mode sandbox/produksi."
        )
    return key


def client_key() -> str:
    key = getattr(settings, "MIDTRANS_CLIENT_KEY", "")
    if not key:
        raise GatewayError(detail="Kunci klien Midtrans belum dikonfigurasi.")
    # Client Key tidak selalu berawalan SB- di sandbox; prefix bukan bukti environment.
    # Hanya kunci sandbox yang ditolak saat produksi.
    if produksi() and key.startswith("SB-"):
        raise GatewayError(
            detail="Konfigurasi Midtrans tidak sesuai mode sandbox/produksi."
        )
    return key


def snap_js_url() -> str:
    host = "app.midtrans.com" if produksi() else "app.sandbox.midtrans.com"
    return f"https://{host}/snap/snap.js"


def _snap_url() -> str:
    host = "app.midtrans.com" if produksi() else "app.sandbox.midtrans.com"
    return f"https://{host}/snap/v1/transactions"


def _status_url(order_id: str) -> str:
    host = "api.midtrans.com" if produksi() else "api.sandbox.midtrans.com"
    return f"https://{host}/v2/{order_id}/status"


def _cancel_url(order_id: str) -> str:
    host = "api.midtrans.com" if produksi() else "api.sandbox.midtrans.com"
    return f"https://{host}/v2/{order_id}/cancel"


def _auth_header(server_key: str) -> str:
    return "Basic " + base64.b64encode(f"{server_key}:".encode()).decode()


def _request(method: str, url: str, payload: dict | None = None) -> dict:
    """Satu-satunya titik jaringan. Kunci tidak pernah ditulis ke log."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": _auth_header(_server_key()),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_DETIK) as res:
            return json.loads(res.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        # Midtrans bisa menjawab HTTP 404 dengan status_code "404" untuk transaksi yang
        # belum pernah dibuat; kembalikan body agar pemanggil bisa membedakannya.
        body = {}
        try:
            body = json.loads(exc.read().decode() or "{}")
        except (ValueError, OSError):
            body = {}
        if exc.code == 404 and str(body.get("status_code")) == "404":
            return body
        # Alasan dari Midtrans tidak dibocorkan ke pelanggan; catat status tanpa kunci.
        logger.warning("Midtrans HTTP %s untuk %s", exc.code, url.split("?")[0])
        raise GatewayError() from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("Midtrans tidak dapat dihubungi (%s)", type(exc).__name__)
        raise GatewayError() from exc


def _signature_keys() -> list[str]:
    """Kunci verifikasi berurutan: Signature Secret Key (atau Server Key legacy), lalu previous.

    Server Key tetap wajib ada dan sesuai mode; tanpa itu verifikasi gagal tertutup.
    Client Key tidak pernah dipakai untuk verifikasi signature.
    """
    server_key = getattr(settings, "MIDTRANS_SERVER_KEY", "")
    if not server_key or not _mode_cocok(server_key):
        return []
    signature_key = getattr(settings, "MIDTRANS_SIGNATURE_KEY", "")
    keys = [signature_key] if signature_key else [server_key]
    previous = getattr(settings, "MIDTRANS_SIGNATURE_KEY_PREVIOUS", "")
    if previous:
        keys.append(previous)
    return keys


def signature_valid(notif: dict) -> bool:
    """SHA512(order_id + status_code + gross_amount + signature secret key), konstan-waktu.

    Jika MIDTRANS_SIGNATURE_KEY kosong, Server Key dipakai untuk kompatibilitas integrasi lama.
    Jika terisi, Server Key tidak otomatis dicoba sebagai fallback (hanya PREVIOUS bila diisi).
    """
    keys = _signature_keys()
    if not keys:
        return False
    try:
        raw = (
            str(notif["order_id"])
            + str(notif["status_code"])
            + str(notif["gross_amount"])
        )
        diberikan = str(notif["signature_key"])
    except (KeyError, TypeError):
        return False
    for key in keys:
        harapan = hashlib.sha512((raw + key).encode()).hexdigest()
        if hmac.compare_digest(harapan, diberikan):
            return True
    return False


def _item_details(pesanan) -> list[dict]:
    """Rincian harus berjumlah persis gross_amount; diskon dikirim sebagai harga negatif."""
    rows = [
        {"id": i.sku, "price": i.harga, "quantity": i.jumlah, "name": i.nama[:50]}
        for i in pesanan.item.all()
    ]
    if pesanan.ongkir:
        rows.append(
            {
                "id": "ONGKIR",
                "price": pesanan.ongkir,
                "quantity": 1,
                "name": "Ongkos kirim",
            }
        )
    if pesanan.promo_ongkir:
        rows.append(
            {
                "id": "PROMO-ONGKIR",
                "price": -pesanan.promo_ongkir,
                "quantity": 1,
                "name": "Promo gratis ongkir",
            }
        )
    if pesanan.diskon:
        rows.append(
            {
                "id": "VOUCHER",
                "price": -pesanan.diskon,
                "quantity": 1,
                "name": "Voucher",
            }
        )
    return rows


def buat_snap_token(pesanan) -> str:
    payload = {
        "transaction_details": {
            "order_id": pesanan.nomor,
            "gross_amount": pesanan.total,
        },
        "item_details": _item_details(pesanan),
        "customer_details": {
            "first_name": pesanan.nama_lengkap[:50],
            "email": pesanan.email,
            "phone": pesanan.whatsapp,
        },
        "expiry": {"unit": "hours", "duration": settings.BATAS_BAYAR_JAM},
        "callbacks": {"finish": f"{settings.SITE_URL}/pesanan/{pesanan.nomor}"},
    }
    hasil = _request("POST", _snap_url(), payload)
    token = hasil.get("token")
    if not token:
        raise GatewayError()
    return token


def status_transaksi(order_id: str) -> dict | None:
    """Status resmi dari Midtrans; None bila transaksi belum pernah dibuat (status_code 404)."""
    hasil = _request("GET", _status_url(order_id))
    if str(hasil.get("status_code")) == "404":
        return None
    return hasil


def batalkan_transaksi(order_id: str) -> dict:
    """Minta Midtrans menutup transaksi yang masih pending agar tidak bisa dibayar lagi.

    Hasil akhirnya tetap dibaca lewat `status_transaksi`, bukan dari balasan ini.
    """
    return _request("POST", _cancel_url(order_id), {})
