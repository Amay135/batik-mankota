"""Request ID di header/log dan pencatatan webhook yang ditolak."""

import logging
import re

import pytest
from django.test import Client, override_settings
from rest_framework.test import APIClient


def test_request_id_dibuat_otomatis_dan_valid_dipakai_ulang():
    klien = APIClient()
    respons = klien.get("/api/v1/auth/csrf/")
    assert re.fullmatch(r"[0-9a-f]{32}", respons["X-Request-ID"])

    respons = klien.get("/api/v1/auth/csrf/", HTTP_X_REQUEST_ID="uji-abc_123")
    assert respons["X-Request-ID"] == "uji-abc_123"


def test_request_id_tidak_aman_diganti_dan_tetap_dikembalikan():
    respons = APIClient().get(
        "/api/v1/auth/csrf/", HTTP_X_REQUEST_ID="id dengan spasi!"
    )
    assert respons["X-Request-ID"] != "id dengan spasi!"
    assert re.fullmatch(r"[0-9a-f]{32}", respons["X-Request-ID"])


@override_settings(MIDTRANS_SERVER_KEY="kunci-uji-log")
def test_webhook_ditolak_dicatat_dengan_request_id(caplog):
    with caplog.at_level(logging.WARNING):
        respons = APIClient().post(
            "/api/v1/pembayaran/webhook/",
            {},
            format="json",
            HTTP_X_REQUEST_ID="trx-uji-1",
        )
    assert respons.status_code == 403
    rekaman = [r for r in caplog.records if "Webhook Midtrans ditolak" in r.message]
    assert rekaman
    assert rekaman[0].request_id == "trx-uji-1"


def test_webhook_biteship_ditolak_dicatat_dengan_request_id(caplog):
    with caplog.at_level(logging.WARNING):
        respons = APIClient().post(
            "/api/v1/pengiriman/webhook/",
            {"order_id": "bsid-1"},
            format="json",
            HTTP_X_REQUEST_ID="trx-uji-2",
            HTTP_X_MANKOTA_WEBHOOK="salah",
        )
    assert respons.status_code == 403
    rekaman = [r for r in caplog.records if "Webhook Biteship ditolak" in r.message]
    assert rekaman
    assert rekaman[0].request_id == "trx-uji-2"
    assert "rahasia-webhook" not in caplog.text


@pytest.mark.django_db
def test_exception_aplikasi_dicatat_sebagai_error_dengan_request_id(
    monkeypatch, caplog
):
    def meledak():
        raise RuntimeError("uji galat")

    monkeypatch.setattr("config.views.cache_tersedia", meledak)
    with caplog.at_level(logging.ERROR, logger="django.request"):
        respons = Client(raise_request_exception=False).get(
            "/api/v1/health/ready/", HTTP_X_REQUEST_ID="galat-uji-1"
        )
    assert respons.status_code == 500
    rekaman = [
        r
        for r in caplog.records
        if r.name == "django.request" and "Internal Server Error" in r.message
    ]
    assert rekaman
    assert rekaman[0].request_id == "galat-uji-1"
    assert rekaman[0].exc_info is not None
