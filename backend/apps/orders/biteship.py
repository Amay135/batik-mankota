"""Klien tipis Biteship (tarif kurir, order pengiriman, tracking). Hanya stdlib, tanpa dependensi baru.

Semua panggilan jaringan lewat `_request`, sehingga test cukup mengganti satu fungsi.
Dokumentasi: https://biteship.com/docs/api
"""

import hmac
import json
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework.exceptions import APIException

TIMEOUT_DETIK = 15


class PengirimanError(APIException):
    """Biteship tidak terjangkau / error server."""

    status_code = 502
    default_detail = "Layanan pengiriman sedang bermasalah. Coba lagi sebentar."
    default_code = "shipping_unavailable"


class PengirimanDitolak(APIException):
    """Biteship menolak permintaan (data tidak valid, mis. kode pos tidak dikenal)."""

    status_code = 422
    default_detail = "Permintaan pengiriman ditolak."
    default_code = "shipping_rejected"


def _api_key() -> str:
    key = getattr(settings, "BITESHIP_API_KEY", "")
    if not key:
        raise PengirimanError(detail="Kunci Biteship belum dikonfigurasi.")
    return key


def _request(method: str, path: str, payload: dict | None = None) -> dict:
    """Satu-satunya titik jaringan. Kunci tidak pernah ditulis ke log."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        settings.BITESHIP_BASE_URL.rstrip("/") + path,
        data=data,
        method=method,
        headers={
            "Authorization": _api_key(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_DETIK) as res:
            return json.loads(res.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read() or b"{}")
        except ValueError:
            body = {}
        if 400 <= exc.code < 500:
            pesan = body.get("error") if isinstance(body, dict) else None
            raise PengirimanDitolak(
                detail=pesan or PengirimanDitolak.default_detail
            ) from exc
        raise PengirimanError() from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PengirimanError() from exc


def daftar_kurir() -> str:
    return ",".join(
        k.strip() for k in settings.BITESHIP_COURIERS.split(",") if k.strip()
    )


def cari_tarif(kode_pos: str, item_paket: list[dict]) -> list[dict]:
    """Opsi kurir + layanan untuk tujuan `kode_pos`. `item_paket`: name, value, quantity, weight (gram)."""
    hasil = _request(
        "POST",
        "/rates/couriers",
        {
            "origin_postal_code": int(settings.TOKO_KODE_POS),
            "destination_postal_code": int(kode_pos),
            "couriers": daftar_kurir(),
            "items": item_paket,
        },
    )
    opsi = []
    for p in hasil.get("pricing") or []:
        harga = p.get("price")
        if not isinstance(harga, int) or harga <= 0:
            continue
        opsi.append(
            {
                "kurir_kode": p.get("courier_code") or p.get("company", ""),
                "kurir_nama": p.get("courier_name", ""),
                "layanan_kode": p.get("courier_service_code") or p.get("type", ""),
                "layanan_nama": p.get("courier_service_name", ""),
                "harga": harga,
                "estimasi": p.get("duration", ""),
            }
        )
    return opsi


def buat_order(pesanan, item_paket: list[dict]) -> dict:
    """Buat order pengiriman (resi) untuk pesanan. Mengembalikan respons Biteship."""
    if not (settings.TOKO_TELEPON and settings.TOKO_ALAMAT):
        raise PengirimanError(detail="Kontak dan alamat toko belum dikonfigurasi.")
    return _request(
        "POST",
        "/orders",
        {
            "shipper_contact_name": settings.TOKO_NAMA,
            "shipper_contact_phone": settings.TOKO_TELEPON,
            "origin_contact_name": settings.TOKO_NAMA,
            "origin_contact_phone": settings.TOKO_TELEPON,
            "origin_address": settings.TOKO_ALAMAT,
            "origin_postal_code": int(settings.TOKO_KODE_POS),
            "destination_contact_name": pesanan.nama_lengkap,
            "destination_contact_phone": pesanan.whatsapp,
            "destination_contact_email": pesanan.email,
            "destination_address": (
                f"{pesanan.alamat}, {pesanan.kecamatan}, {pesanan.kota}, {pesanan.provinsi}"
            ),
            "destination_postal_code": int(pesanan.kode_pos),
            "courier_company": pesanan.kurir_kode,
            "courier_type": pesanan.layanan_kode,
            "delivery_type": "now",
            "reference_id": pesanan.nomor,
            "order_note": f"Pesanan {pesanan.nomor}",
            "items": item_paket,
        },
    )


def ambil_tracking(tracking_id: str) -> dict:
    return _request("GET", f"/trackings/{tracking_id}")


def webhook_valid(headers) -> bool:
    """Webhook Biteship hanya membawa secret di header kustom; tanpa secret terkonfigurasi = tolak semua."""
    secret = getattr(settings, "BITESHIP_WEBHOOK_SECRET", "")
    if not secret:
        return False
    terkirim = headers.get(settings.BITESHIP_WEBHOOK_HEADER, "")
    return hmac.compare_digest(str(terkirim), secret)
