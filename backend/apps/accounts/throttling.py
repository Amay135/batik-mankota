from config.cache import cache_tersedia
from rest_framework.exceptions import APIException
from rest_framework.throttling import ScopedRateThrottle


class RateLimited(APIException):
    status_code = 429
    default_detail = {
        "code": "RATE_LIMITED",
        "message": "Terlalu banyak percobaan. Coba lagi beberapa saat.",
    }
    default_code = "rate_limited"


class CacheKeamananTidakTersedia(APIException):
    """Fail-closed: tanpa cache, throttle dan lockout tidak bisa ditegakkan."""

    status_code = 503
    default_detail = {
        "code": "CACHE_KEAMANAN_TIDAK_TERSEDIA",
        "message": "Layanan keamanan sedang tidak tersedia. Coba lagi beberapa saat.",
    }
    default_code = "cache_keamanan_tidak_tersedia"


def wajib_cache() -> None:
    if not cache_tersedia():
        raise CacheKeamananTidakTersedia()


class IpScopedRateThrottle(ScopedRateThrottle):
    """Batas per IP; ScopedRateThrottle bawaan memakai pk akun untuk request login."""

    cache_format = "throttle_ip_%(scope)s_%(ident)s"

    def get_cache_key(self, request, view):
        if self.scope is None:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }

    def allow_request(self, request, view):
        wajib_cache()
        return super().allow_request(request, view)


class AuthRateThrottle(IpScopedRateThrottle):
    """Scope auth per IP, termasuk endpoint terautentikasi seperti reset password.

    DRF memanggil throttled() milik view, bukan throttle, jadi 429 Indonesia
    dilempar dari sini.
    """

    def allow_request(self, request, view):
        if super().allow_request(request, view):
            return True
        raise RateLimited()


class CacheWajibScopedRateThrottle(ScopedRateThrottle):
    """Batas per pengguna (IP untuk tamu) untuk endpoint yang memanggil provider eksternal.

    Fail-closed saat cache mati agar perlindungan tidak hilang diam-diam.
    """

    def allow_request(self, request, view):
        wajib_cache()
        if super().allow_request(request, view):
            return True
        raise RateLimited()
