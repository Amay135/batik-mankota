import os

from django.core.exceptions import ImproperlyConfigured

from .base import *
from .base import (
    ALLOWED_HOSTS,
    BITESHIP_API_KEY,
    BITESHIP_IS_PRODUCTION,
    CORS_ALLOWED_ORIGINS,
    CSRF_TRUSTED_ORIGINS,
    DATABASES,
    EMAIL_BACKEND,
    EMAIL_HOST,
    MIDTRANS_CLIENT_KEY,
    MIDTRANS_IS_PRODUCTION,
    MIDTRANS_SERVER_KEY,
    MIDTRANS_SIGNATURE_KEY,
    MIDTRANS_SIGNATURE_KEY_PREVIOUS,
    SITE_URL,
)

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"


def _wajib(nama: str) -> str:
    nilai = os.environ.get(nama, "").strip()
    if not nilai:
        raise ImproperlyConfigured(f"{nama} produksi wajib diisi.")
    return nilai


# Jangan pernah jalan di produksi dengan secret bawaan/placeholder.
if os.environ.get("SECRET_KEY") in (None, "", "ganti-dengan-string-acak-panjang"):
    raise ImproperlyConfigured(
        "SECRET_KEY produksi wajib diisi dengan string acak yang panjang."
    )

# Throttle, lockout 2FA, dan sesi lintas worker bergantung pada Redis.
if not os.environ.get("REDIS_URL"):
    raise ImproperlyConfigured(
        "REDIS_URL produksi wajib diisi agar throttle dan lockout 2FA aktif lintas worker."
    )

_wajib("ALLOWED_HOSTS")
if "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS produksi tidak boleh memuat wildcard '*'."
    )
if not DATABASES["default"].get("NAME") or not os.environ.get(
    "DATABASE_URL", ""
).startswith(("postgres://", "postgresql://")):
    raise ImproperlyConfigured(
        "DATABASE_URL produksi wajib diisi dengan URL PostgreSQL (postgres:// atau postgresql://)."
    )

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS produksi wajib diisi (origin https)."
    )
if any("*" in o or not o.startswith("https://") for o in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS produksi hanya boleh origin https tanpa wildcard."
    )
if any("*" in o or not o.startswith("https://") for o in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured(
        "CORS_ALLOWED_ORIGINS produksi hanya boleh origin https tanpa wildcard (atau kosong)."
    )
if not SITE_URL.startswith("https://") or any(
    host in SITE_URL for host in ("localhost", "127.0.0.1")
):
    raise ImproperlyConfigured("SITE_URL produksi wajib URL publik https.")

# Email produksi: tanpa EMAIL_HOST harus nonaktif (dummy), tidak boleh console backend.
if EMAIL_HOST and EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend":
    raise ImproperlyConfigured(
        "EMAIL_BACKEND produksi harus SMTP bila EMAIL_HOST diisi."
    )
if not EMAIL_HOST and "console" in EMAIL_BACKEND:
    raise ImproperlyConfigured(
        "EMAIL_BACKEND produksi tidak boleh console backend saat EMAIL_HOST kosong."
    )

# Midtrans: kunci server & client harus berpasangan.
if bool(MIDTRANS_SERVER_KEY) != bool(MIDTRANS_CLIENT_KEY):
    raise ImproperlyConfigured(
        "MIDTRANS_SERVER_KEY dan MIDTRANS_CLIENT_KEY produksi harus diisi bersamaan."
    )
# Guard sementara Server Key: SB- = sandbox. Prefix belum kontrak resmi Midtrans yang
# dapat diandalkan tanpa verifikasi runtime sandbox/produksi.
if MIDTRANS_SERVER_KEY and (
    MIDTRANS_SERVER_KEY.startswith("SB-") != (not MIDTRANS_IS_PRODUCTION)
):
    raise ImproperlyConfigured(
        "MIDTRANS_SERVER_KEY tidak sesuai MIDTRANS_IS_PRODUCTION (kunci sandbox berawalan SB-)."
    )
# Client Key tidak harus berawalan SB- di sandbox; prefix bukan bukti environment.
# Hanya Client Key sandbox (SB-) yang ditolak saat produksi.
if MIDTRANS_IS_PRODUCTION and MIDTRANS_CLIENT_KEY.startswith("SB-"):
    raise ImproperlyConfigured(
        "MIDTRANS_CLIENT_KEY sandbox (SB-) tidak sesuai MIDTRANS_IS_PRODUCTION=True."
    )
# Signature Secret Key (baru maupun previous) membutuhkan Server Key.
if (
    MIDTRANS_SIGNATURE_KEY or MIDTRANS_SIGNATURE_KEY_PREVIOUS
) and not MIDTRANS_SERVER_KEY:
    raise ImproperlyConfigured(
        "MIDTRANS_SIGNATURE_KEY membutuhkan MIDTRANS_SERVER_KEY produksi."
    )

# Biteship: prefix kunci resmi (biteship_test. / biteship_live.) harus cocok dengan mode.
if BITESHIP_API_KEY:
    _biteship_uji = BITESHIP_API_KEY.startswith("biteship_test.")
    _biteship_live = BITESHIP_API_KEY.startswith("biteship_live.")
    if not (_biteship_uji or _biteship_live):
        raise ImproperlyConfigured(
            "BITESHIP_API_KEY harus berawalan biteship_test. atau biteship_live."
        )
    if _biteship_uji == BITESHIP_IS_PRODUCTION:
        raise ImproperlyConfigured(
            "BITESHIP_API_KEY tidak sesuai BITESHIP_IS_PRODUCTION."
        )
