"""Klien tipis Midtrans (Snap + status API). Hanya stdlib agar tidak menambah dependensi.

Semua panggilan jaringan lewat `_request`, sehingga test cukup mengganti satu fungsi.
"""

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework.exceptions import APIException

TIMEOUT_DETIK = 15


class GatewayError(APIException):
    status_code = 502
    default_detail = "Layanan pembayaran sedang bermasalah. Coba lagi sebentar."
    default_code = "gateway_error"


def _server_key() -> str:
    key = getattr(settings, "MIDTRANS_SERVER_KEY", "")
    if not key:
        raise GatewayError(detail="Kunci Midtrans belum dikonfigurasi.")
    return key


def produksi() -> bool:
    return bool(getattr(settings, "MIDTRANS_IS_PRODUCTION", False))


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
        # Midtrans mengirim alasan dalam JSON; jangan bocorkan ke pelanggan.
        raise GatewayError() from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise GatewayError() from exc


def signature_valid(notif: dict) -> bool:
    """SHA512(order_id + status_code + gross_amount + server_key), dibandingkan konstan-waktu."""
    try:
        raw = (
            str(notif["order_id"])
            + str(notif["status_code"])
            + str(notif["gross_amount"])
            + _server_key()
        )
        diberikan = str(notif["signature_key"])
    except KeyError:
        return False
    harapan = hashlib.sha512(raw.encode()).hexdigest()
    return hmac.compare_digest(harapan, diberikan)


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
