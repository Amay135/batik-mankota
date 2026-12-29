import logging
import time

from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.redis import RedisCache
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

_JEDA_LOG_DETIK = 60
_terakhir_log = 0.0


def _catat_gagal(exc: Exception) -> None:
    global _terakhir_log
    sekarang = time.monotonic()
    if sekarang - _terakhir_log >= _JEDA_LOG_DETIK:
        _terakhir_log = sekarang
        logger.warning("Cache Redis tidak tersedia; operasi cache dilewati: %s", exc)


class RedisCacheAman(RedisCache):
    """RedisCache yang tidak menggagalkan request saat Redis mati (fail-open untuk cache publik).

    Throttle, login, dan lockout 2FA memeriksa `cache_tersedia()` lebih dulu sehingga
    gagal-closed saat Redis mati; cache katalog/pengaturan tetap jalan tanpa Redis.
    """

    def tersedia(self) -> bool:
        """Cek koneksi Redis dengan operasi baca nyata (bukan sekadar cek konfigurasi)."""
        try:
            super().get("_mankota_cache_cek", None)
            return True
        except (RedisError, OSError):
            return False

    def get(self, key, default=None, version=None):
        try:
            return super().get(key, default, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return default

    def add(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return super().add(key, value, timeout, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return False

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return super().set(key, value, timeout, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return None

    def touch(self, key, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return super().touch(key, timeout, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return False

    def delete(self, key, version=None):
        try:
            return super().delete(key, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return False

    def get_many(self, keys, version=None):
        try:
            return super().get_many(keys, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return {}

    def set_many(self, data, timeout=DEFAULT_TIMEOUT, version=None):
        try:
            return super().set_many(data, timeout, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return []

    def delete_many(self, keys, version=None):
        try:
            return super().delete_many(keys, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return 0

    def has_key(self, key, version=None):
        try:
            return super().has_key(key, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return False

    def incr(self, key, delta=1, version=None):
        try:
            return super().incr(key, delta, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return None

    def decr(self, key, delta=1, version=None):
        try:
            return super().decr(key, delta, version)
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return None

    def clear(self):
        try:
            return super().clear()
        except (RedisError, OSError) as exc:
            _catat_gagal(exc)
            return False


def cache_tersedia() -> bool:
    """True bila backend cache dapat dipakai. Dipakai throttle/auth untuk fail-closed."""
    from django.core.cache import cache

    cek = getattr(cache, "tersedia", None)
    if cek is not None:
        return cek()
    try:
        cache.set("_mankota_cache_cek", 1, 5)
        return cache.get("_mankota_cache_cek") == 1
    except Exception:
        return False
