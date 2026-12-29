import importlib
import sys

import dotenv
import pytest
from django.core.exceptions import ImproperlyConfigured

_MODULES = ("config.settings.base", "config.settings.dev", "config.settings.prod")


RAHASIA_UJI = "rahasia-produksi-uji-yang-panjang-1234567890"
_DEFAULT = {
    "SECRET_KEY": RAHASIA_UJI,
    "REDIS_URL": "redis://localhost:6379/0",
    "DATABASE_URL": "postgres://mankota:uji@127.0.0.1:5432/mankota",
    "ALLOWED_HOSTS": "mankota.id,api.mankota.id",
    "CSRF_TRUSTED_ORIGINS": "https://mankota.id",
    "CORS_ALLOWED_ORIGINS": "https://mankota.id",
    "SITE_URL": "https://mankota.id",
    "MIDTRANS_SIGNATURE_KEY": "",
    "MIDTRANS_SIGNATURE_KEY_PREVIOUS": "",
}


def _import_fresh(name, monkeypatch, **overrides):
    """Impor ulang settings tanpa pengaruh .env lokal.

    load_dotenv dinonaktifkan agar hasilnya hanya ditentukan env dari test.
    Nilai `None` berarti variabel dihapus dari environment.
    """
    env = {**_DEFAULT, **overrides}
    for kunci, nilai in env.items():
        if nilai is None:
            monkeypatch.delenv(kunci, raising=False)
        else:
            monkeypatch.setenv(kunci, nilai)
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: None)
    for module in _MODULES:
        sys.modules.pop(module, None)
    try:
        return importlib.import_module(name)
    finally:
        for module in _MODULES:
            sys.modules.pop(module, None)


def test_dev_trusts_both_local_frontend_origins(monkeypatch):
    dev = _import_fresh("config.settings.dev", monkeypatch, CSRF_TRUSTED_ORIGINS=None)
    assert {"http://localhost:3000", "http://127.0.0.1:3000"} <= set(
        dev.CSRF_TRUSTED_ORIGINS
    )


def test_prod_wajib_csrf_trusted_origins_https_tanpa_wildcard(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _import_fresh("config.settings.prod", monkeypatch, CSRF_TRUSTED_ORIGINS=None)
    for salah in ("http://mankota.id", "https://*.mankota.id"):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh(
                "config.settings.prod", monkeypatch, CSRF_TRUSTED_ORIGINS=salah
            )

    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://mankota.id"]


def test_prod_menolak_secret_key_kosong_atau_placeholder(monkeypatch):
    for secret in (None, "ganti-dengan-string-acak-panjang"):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh("config.settings.prod", monkeypatch, SECRET_KEY=secret)


def test_prod_wajib_redis_dan_memakai_backend_redis_aman(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _import_fresh("config.settings.prod", monkeypatch, REDIS_URL=None)

    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.CACHES["default"]["BACKEND"] == "config.cache.RedisCacheAman"


def test_prod_wajib_database_postgresql_bukan_sqlite(monkeypatch):
    for url in (None, "", "sqlite:///db.sqlite3"):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh("config.settings.prod", monkeypatch, DATABASE_URL=url)

    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql"
    assert prod.DATABASES["default"]["CONN_HEALTH_CHECKS"] is True


def test_prod_wajib_allowed_hosts_tanpa_wildcard(monkeypatch):
    for hosts in (None, "", "*", "mankota.id,*"):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh("config.settings.prod", monkeypatch, ALLOWED_HOSTS=hosts)

    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.ALLOWED_HOSTS == ["mankota.id", "api.mankota.id"]


def test_prod_cors_hanya_https_tanpa_wildcard_atau_kosong(monkeypatch):
    for salah in ("http://localhost:3000", "https://*.mankota.id"):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh(
                "config.settings.prod", monkeypatch, CORS_ALLOWED_ORIGINS=salah
            )
    assert (
        _import_fresh(
            "config.settings.prod", monkeypatch, CORS_ALLOWED_ORIGINS=""
        ).CORS_ALLOWED_ORIGINS
        == []
    )


def test_prod_site_url_wajib_https_publik(monkeypatch):
    for url in (
        "http://mankota.id",
        "https://localhost:3000",
        "http://127.0.0.1:3000",
    ):
        with pytest.raises(ImproperlyConfigured):
            _import_fresh("config.settings.prod", monkeypatch, SITE_URL=url)

    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.SITE_URL == "https://mankota.id"


def test_email_timeout_default_dan_configurable(monkeypatch):
    assert _import_fresh("config.settings.base", monkeypatch).EMAIL_TIMEOUT == 10
    assert (
        _import_fresh(
            "config.settings.base", monkeypatch, EMAIL_TIMEOUT="7"
        ).EMAIL_TIMEOUT
        == 7
    )


def test_base_connect_timeout_postgresql_agar_health_tidak_menggantung(monkeypatch):
    base = _import_fresh("config.settings.base", monkeypatch)
    assert base.DATABASES["default"]["OPTIONS"]["connect_timeout"] == 2
    sqlite = _import_fresh(
        "config.settings.base", monkeypatch, DATABASE_URL="sqlite:///:memory:"
    )
    assert "connect_timeout" not in (sqlite.DATABASES["default"].get("OPTIONS") or {})


def test_prod_flag_keamanan_dan_logging_aktif(monkeypatch):
    prod = _import_fresh("config.settings.prod", monkeypatch)
    assert prod.DEBUG is False
    assert prod.SESSION_COOKIE_SECURE and prod.CSRF_COOKIE_SECURE
    assert prod.SESSION_COOKIE_HTTPONLY is True
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SECURE_HSTS_SECONDS == 31536000
    assert prod.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
    assert prod.SECURE_HSTS_PRELOAD is True
    assert prod.LOGGING["root"]["level"] == "INFO"
    assert "request_id" in prod.LOGGING["formatters"]["ringkas"]["format"]


def test_prod_email_tanpa_host_memakai_dummy_bukan_console(monkeypatch):
    prod = _import_fresh("config.settings.prod", monkeypatch, EMAIL_HOST="")
    assert prod.EMAIL_BACKEND == "django.core.mail.backends.dummy.EmailBackend"
    assert "console" not in prod.EMAIL_BACKEND


def test_prod_email_dengan_host_memakai_smtp(monkeypatch):
    prod = _import_fresh(
        "config.settings.prod", monkeypatch, EMAIL_HOST="smtp.contoh.test"
    )
    assert prod.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"


def test_prod_midtrans_kunci_harus_berpasangan_dan_sesuai_mode(monkeypatch):
    prod = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        MIDTRANS_IS_PRODUCTION="False",
        MIDTRANS_SERVER_KEY="SB-Mid-server-uji",
        MIDTRANS_CLIENT_KEY="SB-Mid-client-uji",
    )
    assert prod.MIDTRANS_IS_PRODUCTION is False
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            MIDTRANS_IS_PRODUCTION="False",
            MIDTRANS_SERVER_KEY="SB-Mid-server-uji",
            MIDTRANS_CLIENT_KEY="",
        )
    # Client Key non-SB (mis. Mid-client-) diterima di sandbox.
    prod_sandbox = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        MIDTRANS_IS_PRODUCTION="False",
        MIDTRANS_SERVER_KEY="SB-Mid-server-uji",
        MIDTRANS_CLIENT_KEY="Mid-client-baru",
    )
    assert prod_sandbox.MIDTRANS_CLIENT_KEY == "Mid-client-baru"
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            MIDTRANS_IS_PRODUCTION="True",
            MIDTRANS_SERVER_KEY="SB-Mid-server-uji",
            MIDTRANS_CLIENT_KEY="SB-Mid-client-uji",
        )
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            MIDTRANS_IS_PRODUCTION="True",
            MIDTRANS_SERVER_KEY="Mid-server-produksi",
            MIDTRANS_CLIENT_KEY="SB-Mid-client-uji",
        )
    prod_live = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        MIDTRANS_IS_PRODUCTION="True",
        MIDTRANS_SERVER_KEY="Mid-server-produksi",
        MIDTRANS_CLIENT_KEY="Mid-client-produksi",
    )
    assert prod_live.MIDTRANS_IS_PRODUCTION is True


def _midtrans_env(produksi: str, server: str, client: str) -> dict:
    return {
        "MIDTRANS_IS_PRODUCTION": produksi,
        "MIDTRANS_SERVER_KEY": server,
        "MIDTRANS_CLIENT_KEY": client,
    }


@pytest.mark.parametrize(
    "produksi,server,client",
    [
        ("False", "SB-Mid-server-uji", "SB-Mid-client-uji"),
        ("False", "SB-Mid-server-uji", "Mid-client-baru"),
        ("True", "Mid-server-produksi", "Mid-client-produksi"),
    ],
)
def test_prod_midtrans_pasangan_sesuai_mode_diterima(
    monkeypatch, produksi, server, client
):
    prod = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        **_midtrans_env(produksi, server, client),
    )
    assert prod.MIDTRANS_IS_PRODUCTION is (produksi == "True")
    assert prod.MIDTRANS_SERVER_KEY == server
    assert prod.MIDTRANS_CLIENT_KEY == client


@pytest.mark.parametrize("produksi", ["False", "True"])
def test_prod_midtrans_kosong_diterima_pembayaran_nonaktif(monkeypatch, produksi):
    prod = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        **_midtrans_env(produksi, "", ""),
    )
    assert prod.MIDTRANS_SERVER_KEY == "" and prod.MIDTRANS_CLIENT_KEY == ""


@pytest.mark.parametrize(
    "produksi,server,client",
    [
        ("False", "SB-Mid-server-uji", ""),
        ("False", "", "SB-Mid-client-uji"),
        ("True", "Mid-server-produksi", ""),
        ("True", "", "Mid-client-produksi"),
        ("True", "Mid-server-produksi", "SB-Mid-client-uji"),
        ("True", "SB-Mid-server-uji", "Mid-client-produksi"),
        ("False", "Mid-server-produksi", "Mid-client-produksi"),
    ],
)
def test_prod_midtrans_menolak_pasangan_tidak_lengkap_atau_tercampur(
    monkeypatch, produksi, server, client
):
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            **_midtrans_env(produksi, server, client),
        )


def test_prod_signature_key_membutuhkan_server_key(monkeypatch):
    prod = _import_fresh(
        "config.settings.prod",
        monkeypatch,
        **_midtrans_env("False", "SB-Mid-server-uji", "SB-Mid-client-uji"),
        MIDTRANS_SIGNATURE_KEY="sig-baru-uji",
        MIDTRANS_SIGNATURE_KEY_PREVIOUS="sig-lama-uji",
    )
    assert prod.MIDTRANS_SIGNATURE_KEY == "sig-baru-uji"
    assert prod.MIDTRANS_SIGNATURE_KEY_PREVIOUS == "sig-lama-uji"
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            **_midtrans_env("False", "", ""),
            MIDTRANS_SIGNATURE_KEY="sig-baru-uji",
        )
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod",
            monkeypatch,
            **_midtrans_env("False", "", ""),
            MIDTRANS_SIGNATURE_KEY_PREVIOUS="sig-lama-uji",
        )


def test_base_signature_key_dari_env(monkeypatch):
    base = _import_fresh(
        "config.settings.base",
        monkeypatch,
        MIDTRANS_SIGNATURE_KEY="sig-baru-uji",
        MIDTRANS_SIGNATURE_KEY_PREVIOUS="sig-lama-uji",
    )
    assert base.MIDTRANS_SIGNATURE_KEY == "sig-baru-uji"
    assert base.MIDTRANS_SIGNATURE_KEY_PREVIOUS == "sig-lama-uji"


def test_biteship_is_production_default_false(monkeypatch):
    base = _import_fresh(
        "config.settings.base",
        monkeypatch,
        BITESHIP_API_KEY="",
        BITESHIP_IS_PRODUCTION=None,
    )
    assert base.BITESHIP_IS_PRODUCTION is False


def _biteship_env(produksi: str, key: str) -> dict:
    return {"BITESHIP_API_KEY": key, "BITESHIP_IS_PRODUCTION": produksi}


@pytest.mark.parametrize(
    "produksi,key",
    [
        ("False", "biteship_test.kunci-uji"),
        ("True", "biteship_live.kunci-produksi"),
        ("False", ""),
        ("True", ""),
    ],
)
def test_prod_biteship_kunci_sesuai_mode_atau_kosong_diterima(
    monkeypatch, produksi, key
):
    prod = _import_fresh(
        "config.settings.prod", monkeypatch, **_biteship_env(produksi, key)
    )
    assert prod.BITESHIP_API_KEY == key
    assert prod.BITESHIP_IS_PRODUCTION is (produksi == "True")


@pytest.mark.parametrize(
    "produksi,key",
    [
        ("True", "biteship_test.kunci-uji"),
        ("False", "biteship_live.kunci-produksi"),
        ("False", "kunci-tidak-dikenal"),
        ("True", "biteship_asing.kunci"),
    ],
)
def test_prod_biteship_menolak_kunci_tidak_sesuai_mode_atau_tidak_dikenal(
    monkeypatch, produksi, key
):
    with pytest.raises(ImproperlyConfigured):
        _import_fresh(
            "config.settings.prod", monkeypatch, **_biteship_env(produksi, key)
        )
