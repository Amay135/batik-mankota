"""Biteship palsu untuk semua tes orders: tidak pernah menyentuh jaringan sungguhan."""

import pytest

from apps.orders import biteship

TARIF = [
    {
        "courier_code": "jne",
        "courier_name": "JNE",
        "courier_service_code": "reg",
        "courier_service_name": "Reguler",
        "price": 10000,
        "duration": "1 - 2 days",
    },
    {
        "courier_code": "jnt",
        "courier_name": "J&T Express",
        "courier_service_code": "ez",
        "courier_service_name": "EZ",
        "price": 20000,
        "duration": "2 - 3 days",
    },
]


@pytest.fixture(autouse=True)
def _biteship_settings(settings):
    settings.BITESHIP_API_KEY = "biteship_test.kunci"
    settings.BITESHIP_IS_PRODUCTION = False
    settings.BITESHIP_WEBHOOK_SECRET = "rahasia-webhook"
    settings.TOKO_NAMA = "Batik Mankota"
    settings.TOKO_TELEPON = "081234567890"
    settings.TOKO_ALAMAT = "Jl. Kauman No. 1, Surakarta"
    settings.TOKO_KODE_POS = "57148"


@pytest.fixture(autouse=True)
def biteship_palsu(monkeypatch):
    """Mencatat panggilan; `.tarif`, `.tracking`, `.gagal` bisa diatur per tes."""

    class B:
        calls: list = []
        tarif: list = TARIF
        tracking: dict = {"status": "confirmed", "waybill_id": "", "history": []}
        gagal: Exception | None = None

    def request(method, path, payload=None):
        B.calls.append((method, path, payload))
        if B.gagal:
            raise B.gagal
        if path == "/rates/couriers":
            return {"pricing": B.tarif}
        if path == "/orders":
            return {
                "id": "bsid-1",
                "status": "confirmed",
                "courier": {
                    "tracking_id": "trk-1",
                    "waybill_id": "RESI123",
                    "link": "https://biteship.com/trk-1",
                },
            }
        if path.startswith("/trackings/"):
            return B.tracking
        return {}

    B.calls = []
    B.tarif = TARIF
    B.tracking = {"status": "confirmed", "waybill_id": "", "history": []}
    B.gagal = None
    monkeypatch.setattr(biteship, "_request", request)
    return B
