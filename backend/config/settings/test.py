from .dev import *

# Khusus test: hash cepat agar suite tidak menghabiskan waktu di PBKDF2.
# Produksi tetap memakai hasher bawaan (PBKDF2; Argon2 bila dependensi dipasang).
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
