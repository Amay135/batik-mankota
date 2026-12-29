"""Klien tipis Biteship (tarif kurir, order pengiriman, tracking). Hanya stdlib, tanpa dependensi baru.

Semua panggilan jaringan lewat `_request`, sehingga test cukup mengganti satu fungsi.
Dokumentasi: https://biteship.com/docs/api
"""

import hmac
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)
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


PREFIX_UJI = "biteship_test."
PREFIX_PRODUKSI = "biteship_live."


def _mode_cocok(key: str) -> bool:
    """Prefix resmi Biteship menentukan mode: `biteship_test.` vs `biteship_live.`."""
    if key.startswith(PREFIX_UJI):
        return not bool(getattr(settings, "BITESHIP_IS_PRODUCTION", False))
    if key.startswith(PREFIX_PRODUKSI):
        return bool(getattr(settings, "BITESHIP_IS_PRODUCTION", False))
    return False


def _api_key() -> str:
    key = getattr(settings, "BITESHIP_API_KEY", "").strip()
    if not key:
        raise PengirimanError(detail="Kunci Biteship belum dikonfigurasi.")
    if not key.startswith((PREFIX_UJI, PREFIX_PRODUKSI)):
        raise PengirimanError(
            detail="Format kunci Biteship tidak dikenali (harus kunci uji atau produksi)."
        )
    if not _mode_cocok(key):
        raise PengirimanError(
            detail="Konfigurasi Biteship tidak sesuai mode pengujian/produksi."
        )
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
            # Cloudflare Biteship memblokir User-Agent bawaan Python-urllib (HTTP 403 Error 1010).
            "User-Agent": "BatikMankota/1.0 (+https://mankota.id)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_DETIK) as res:
            hasil = json.loads(res.read() or b"{}")
            if not isinstance(hasil, dict):
                raise ValueError("respons Biteship bukan objek JSON")
            return hasil
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read() or b"{}")
        except ValueError:
            body = {}
        if 400 <= exc.code < 500:
            logger.warning("Biteship HTTP %s untuk %s", exc.code, path)
            pesan = body.get("error") if isinstance(body, dict) else None
            raise PengirimanDitolak(
                detail=pesan or PengirimanDitolak.default_detail
            ) from exc
        logger.error("Biteship HTTP %s untuk %s", exc.code, path)
        raise PengirimanError() from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.warning("Biteship tidak dapat dihubungi (%s)", type(exc).__name__)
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
    """Buat order pengiriman (resi) untuk pesanan. Mengembalikan respons Biteship.

    Respons sukses = objek JSON dengan `id` order. `courier.tracking_id` boleh belum ada
    (order sudah dibuat, tracking menyusul lewat webhook); `success:false` tanpa id = ditolak
    (aman dicoba lagi); tanpa id / struktur rusak = ambigu (`PengirimanError`, penanda tetap).
    """
    if not (settings.TOKO_TELEPON and settings.TOKO_ALAMAT):
        raise PengirimanError(detail="Kontak dan alamat toko belum dikonfigurasi.")
    hasil = _request(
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
    if not isinstance(hasil, dict):
        logger.error(
            "Respons Biteship bukan objek JSON untuk pesanan %s", pesanan.nomor
        )
        raise PengirimanError()
    id_order = str(hasil.get("id") or "").strip()
    if hasil.get("success") is False:
        if id_order:
            logger.error(
                "Respons Biteship sukses:false namun berisi id untuk pesanan %s",
                pesanan.nomor,
            )
            raise PengirimanError()
        pesan = hasil.get("error")
        raise PengirimanDitolak(
            detail=(
                pesan
                if isinstance(pesan, str) and pesan
                else PengirimanDitolak.default_detail
            )
        )
    if not id_order:
        logger.error(
            "Respons pembuatan pengiriman Biteship untuk pesanan %s tanpa id order",
            pesanan.nomor,
        )
        raise PengirimanError()
    kurir = hasil.get("courier")
    if kurir is not None and not isinstance(kurir, dict):
        logger.error(
            "Respons pembuatan pengiriman Biteship untuk pesanan %s: courier tidak valid",
            pesanan.nomor,
        )
        raise PengirimanError()
    return hasil


def ambil_tracking(tracking_id: str) -> dict:
    """Ambil tracking resmi Biteship; respons rusak/tidak cocok dianggap galat, bukan bukti."""
    data = _request("GET", f"/trackings/{tracking_id}")
    if not isinstance(data, dict) or data.get("success") is False:
        logger.error("Respons tracking Biteship tidak valid untuk %s", tracking_id)
        raise PengirimanError()
    id_respons = str(data.get("id") or "").strip()
    if id_respons and id_respons != tracking_id:
        logger.error("Identitas tracking Biteship tidak cocok dengan yang diminta")
        raise PengirimanError()
    kurir = data.get("courier")
    if isinstance(kurir, dict):
        tid = str(kurir.get("tracking_id") or "").strip()
        if tid and tid != tracking_id:
            logger.error("Identitas tracking Biteship tidak cocok dengan yang diminta")
            raise PengirimanError()
    return data


def webhook_valid(headers) -> bool:
    """Webhook Biteship hanya membawa secret di header kustom; tanpa secret terkonfigurasi = tolak semua."""
    secret = getattr(settings, "BITESHIP_WEBHOOK_SECRET", "")
    if not secret:
        return False
    terkirim = headers.get(settings.BITESHIP_WEBHOOK_HEADER, "")
    return hmac.compare_digest(str(terkirim), secret)
