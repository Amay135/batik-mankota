import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-ganti-di-produksi"
DEBUG = os.environ.get("DEBUG", "False").lower() in ("1", "true", "yes")
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    "apps.accounts",
    "apps.audit",
    "apps.catalog",
    "apps.crm",
    "apps.orders",
    "apps.pos",
    "apps.inventory",
    "apps.reports",
    "apps.store",
    "apps.procurement",
    "apps.finance",
    "apps.notifications",
]

MIDDLEWARE = [
    "config.middleware.RequestIDMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}
# Cek koneksi sebelum dipakai ulang agar koneksi persisten yang putus pulih otomatis.
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
# Batasi waktu koneksi PostgreSQL agar health check tidak menggantung saat DB tak terjangkau.
if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 2)

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
if LOG_LEVEL not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
    LOG_LEVEL = "INFO"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "config.middleware.RequestIDFilter"}},
    "formatters": {
        "ringkas": {
            "format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "ringkas",
            "filters": ["request_id"],
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
}

REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "config.cache.RedisCacheAman",
            "LOCATION": REDIS_URL,
            "OPTIONS": {
                "socket_connect_timeout": 1,
                "socket_timeout": 1,
            },
        }
    }

AUTH_USER_MODEL = "accounts.User"
# Argon2 lebih dulu; hash lama (PBKDF2) tetap bisa login dan otomatis di-upgrade saat login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Origin publik frontend; dipakai untuk isi QR (/q/<qr_token>).
SITE_URL = os.environ.get("SITE_URL", "http://localhost:3000")

# Email notifikasi. Tanpa EMAIL_HOST, email tidak dikirim (notifikasi internal tetap jalan).
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT") or "587")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
# Batas waktu koneksi/operasi SMTP (detik) agar SMTP menggantung tidak menahan request.
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT") or "10")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@mankota.id")
# Tanpa EMAIL_HOST email nonaktif (dummy): jangan memakai console backend agar isi email
# (alamat penerima, kode) tidak bocor ke log/stdout.
# shortcut: email dikirim sinkron di on_commit (dibatasi EMAIL_TIMEOUT); pindah ke antrean
# (Celery/RQ) bila volume notifikasi email naik atau banyak admin memakai SMTP lambat.
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.dummy.EmailBackend"
)

# Frontend memanggil API lewat proxy Next.js (same-origin), jadi cookie sesi
# dan CSRF berlaku normal. CORS tetap disiapkan untuk akses langsung.
# Di belakang reverse proxy, aktifkan agar X-Forwarded-For dipakai untuk throttle & audit IP.
TRUST_PROXY_HEADERS = os.environ.get("TRUST_PROXY_HEADERS", "False").lower() in (
    "1",
    "true",
    "yes",
)
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = True
# Terpisah dari CORS: produksi wajib mengisi origin https lewat env, tanpa wildcard.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
CSRF_COOKIE_HTTPONLY = False  # dibaca JS untuk header X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
if os.environ.get("COOKIE_DOMAIN"):
    SESSION_COOKIE_DOMAIN = os.environ["COOKIE_DOMAIN"]
    CSRF_COOKIE_DOMAIN = os.environ["COOKIE_DOMAIN"]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Seluruh marketplace wajib login; endpoint publik harus eksplisit AllowAny.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # `?format=` dipakai ekspor laporan (csv/xlsx/pdf); jangan direbut format override DRF.
    "URL_FORMAT_OVERRIDE": None,
    "DEFAULT_THROTTLE_RATES": {
        "auth": "10/min",
        "2fa": "5/min",
        # Endpoint yang memanggil provider eksternal (Biteship/Midtrans).
        "ongkir": "20/min",
        "keranjang": "60/min",
        "checkout": "10/min",
        "snap": "10/min",
        "sinkron": "10/min",
        "pembatalan": "10/min",
        "lacak": "30/min",
        "pengiriman": "10/min",
    },
    "EXCEPTION_HANDLER": "rest_framework.views.exception_handler",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Batik Mankota API",
    "VERSION": "1.0.0",
    # Nama enum stabil agar nama tipe hasil generate tidak berubah tiap regenerasi.
    # Label harus sama dengan User.Role (model tidak bisa diimpor di settings).
    "ENUM_NAME_OVERRIDES": {
        "RoleEnum": [
            ("admin", "Admin"),
            ("kasir", "Kasir"),
            ("user", "Pelanggan"),
        ],
        "StaffRoleEnum": [("admin", "admin"), ("kasir", "kasir")],
        # Tahap 7: nama enum stabil untuk tipe hasil generate.
        "PurchaseOrderStatusEnum": [
            ("draft", "Draf"),
            ("diajukan", "Diajukan"),
            ("diterima_sebagian", "Diterima sebagian"),
            ("ditutup", "Ditutup (sisa dibatalkan)"),
            ("selesai", "Selesai"),
            ("dibatalkan", "Dibatalkan"),
        ],
        "ExpenseStatusEnum": [("draft", "Draf"), ("dikonfirmasi", "Dikonfirmasi")],
        "ExpenseKategoriEnum": [
            ("perlengkapan", "Pembelian perlengkapan"),
            ("operasional", "Operasional toko"),
            ("transportasi", "Transportasi"),
            ("pengemasan", "Pengemasan"),
            ("listrik_air", "Listrik dan air"),
            ("internet", "Internet"),
            ("pemeliharaan", "Pemeliharaan"),
            ("lainnya", "Lainnya"),
        ],
        "ExpenseMetodeEnum": [
            ("tunai", "Tunai"),
            ("transfer", "Transfer bank"),
            ("qris", "QRIS"),
            ("lainnya", "Lainnya"),
        ],
    },
}

# Aturan bisnis marketplace
GRATIS_ONGKIR_MIN = 750000
BATAS_BAYAR_JAM = 24
BATAS_RESERVASI_MENIT = 60

# Midtrans (Snap). Kunci hanya dari env: jangan pernah di repo atau NEXT_PUBLIC_*.
# Client key memang publik (dipakai snap.js) tetapi tetap disajikan lewat API, bukan env frontend.
MIDTRANS_SERVER_KEY = os.environ.get("MIDTRANS_SERVER_KEY", "")
MIDTRANS_CLIENT_KEY = os.environ.get("MIDTRANS_CLIENT_KEY", "")
# Signature Secret Key untuk verifikasi webhook. Kosong = pakai MIDTRANS_SERVER_KEY (legacy).
MIDTRANS_SIGNATURE_KEY = os.environ.get("MIDTRANS_SIGNATURE_KEY", "")
# Opsional sementara saat rotasi; hapus setelah semua retry notifikasi kunci lama selesai.
MIDTRANS_SIGNATURE_KEY_PREVIOUS = os.environ.get("MIDTRANS_SIGNATURE_KEY_PREVIOUS", "")
MIDTRANS_IS_PRODUCTION = os.environ.get("MIDTRANS_IS_PRODUCTION", "False").lower() in (
    "1",
    "true",
    "yes",
)

# Biteship (tarif + order pengiriman kurir JNE/J&T/dll). Kunci hanya dari env, jangan di repo.
# Prefix kunci resmi: `biteship_test.` (uji) dan `biteship_live.` (produksi).
BITESHIP_API_KEY = os.environ.get("BITESHIP_API_KEY", "")
BITESHIP_IS_PRODUCTION = os.environ.get("BITESHIP_IS_PRODUCTION", "False").lower() in (
    "1",
    "true",
    "yes",
)
BITESHIP_BASE_URL = os.environ.get("BITESHIP_BASE_URL", "https://api.biteship.com/v1")
BITESHIP_COURIERS = os.environ.get("BITESHIP_COURIERS", "jne,jnt,sicepat,anteraja")
# Webhook Biteship: isi "signature key/secret" di dashboard Biteship sama persis dengan dua nilai ini.
BITESHIP_WEBHOOK_HEADER = os.environ.get("BITESHIP_WEBHOOK_HEADER", "X-Mankota-Webhook")
BITESHIP_WEBHOOK_SECRET = os.environ.get("BITESHIP_WEBHOOK_SECRET", "")
# Titik jemput paket (alamat toko).
TOKO_NAMA = os.environ.get("TOKO_NAMA", "Batik Mankota")
TOKO_TELEPON = os.environ.get("TOKO_TELEPON", "")
TOKO_ALAMAT = os.environ.get("TOKO_ALAMAT", "Laweyan, Surakarta")
TOKO_KODE_POS = os.environ.get("TOKO_KODE_POS", "57148")
