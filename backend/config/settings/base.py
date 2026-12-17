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
]

MIDDLEWARE = [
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

REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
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

# Frontend memanggil API lewat proxy Next.js (same-origin), jadi cookie sesi
# dan CSRF berlaku normal. CORS tetap disiapkan untuk akses langsung.
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = True
# Terpisah dari CORS: produksi wajib mengisi origin https lewat env, tanpa wildcard.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
CSRF_COOKIE_HTTPONLY = False  # dibaca JS untuk header X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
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
    "DEFAULT_THROTTLE_RATES": {"auth": "10/min", "2fa": "5/min"},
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
MIDTRANS_IS_PRODUCTION = os.environ.get("MIDTRANS_IS_PRODUCTION", "False").lower() in ("1", "true", "yes")

# Biteship (tarif + order pengiriman kurir JNE/J&T/dll). Kunci hanya dari env, jangan di repo.
BITESHIP_API_KEY = os.environ.get("BITESHIP_API_KEY", "")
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
