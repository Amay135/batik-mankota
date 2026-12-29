"""Health check ringan: 200 saat DB + cache sehat, 503 tanpa membocorkan detail."""

from datetime import datetime

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from tests.test_cache_redis_mati import CACHES_REDIS_MATI


def _periksa_bentuk(respons, status, database, redis):
    data = respons.json()
    assert set(data) == {"status", "timestamp", "checks"}
    assert data["status"] == status
    assert data["checks"] == {"database": database, "redis": redis}
    datetime.fromisoformat(data["timestamp"])  # ISO-8601 valid


@pytest.mark.django_db
def test_health_ok():
    r = APIClient().get("/api/v1/health/")
    assert r.status_code == 200
    _periksa_bentuk(r, "ok", "ok", "ok")


@pytest.mark.django_db
def test_health_503_saat_redis_mati():
    with override_settings(CACHES=CACHES_REDIS_MATI):
        r = APIClient().get("/api/v1/health/")
    assert r.status_code == 503
    _periksa_bentuk(r, "unavailable", "ok", "gagal")


@pytest.mark.django_db
def test_health_503_saat_db_gagal_tanpa_detail(monkeypatch):
    monkeypatch.setattr("config.views._db_ok", lambda: False)
    r = APIClient().get("/api/v1/health/")
    assert r.status_code == 503
    _periksa_bentuk(r, "unavailable", "gagal", "ok")
    assert "error" not in r.json() and "detail" not in r.json()


def test_health_hanya_get():
    assert APIClient().post("/api/v1/health/").status_code == 405


@pytest.mark.django_db
def test_liveness_tidak_memeriksa_dependency(monkeypatch):
    monkeypatch.setattr("config.views._db_ok", lambda: False)
    r = APIClient().get("/api/v1/health/live/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.django_db
def test_readiness_memeriksa_db_dan_redis(monkeypatch):
    r = APIClient().get("/api/v1/health/ready/")
    assert r.status_code == 200
    _periksa_bentuk(r, "ok", "ok", "ok")
    monkeypatch.setattr("config.views._db_ok", lambda: False)
    r = APIClient().get("/api/v1/health/ready/")
    assert r.status_code == 503
    _periksa_bentuk(r, "unavailable", "gagal", "ok")


def test_health_live_dan_ready_hanya_get():
    assert APIClient().post("/api/v1/health/live/").status_code == 405
    assert APIClient().post("/api/v1/health/ready/").status_code == 405
