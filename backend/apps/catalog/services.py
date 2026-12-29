import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from uuid import uuid4

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db.models import Avg, Count
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from apps.audit.models import AuditLog
from apps.audit.services import catat

from .models import FotoProduk, Varian

BATAS_FOTO_BYTE = 5 * 1024 * 1024
BATAS_FOTO_PRODUK = 10
FORMAT_FOTO = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
SISI_MAKS_FOTO = 1600
PANJANG_SKU = 40
KODE_WARNA_SKU = {"indigo": "IND", "soga": "SGA", "krem": "KRM", "hitam": "HTM"}
KUNCI_VERSI_KATALOG = "katalog:versi"


def normalisasi_sku(nilai: str) -> str:
    """Huruf kapital, tanpa spasi/karakter khusus, pemisah tunggal '-'."""
    bersih = re.sub(r"[^A-Za-z0-9]+", "-", nilai.strip()).strip("-").upper()
    return re.sub(r"-{2,}", "-", bersih)[:PANJANG_SKU]


def buat_sku(produk, warna: str, ukuran: str) -> str:
    """SKU otomatis: inisial nama produk + kode warna + ukuran.

    Cek keunikan di sini mengurangi tabrakan; unique constraint DB tetap penjaga akhir.
    """
    bersih = (
        unicodedata.normalize("NFKD", produk.nama).encode("ascii", "ignore").decode()
    )
    kata = re.findall(r"[A-Za-z0-9]+", bersih)
    inisial = "".join(k[0] for k in kata).upper()[:8] or "PRD"
    kode_warna = KODE_WARNA_SKU.get(warna, warna.upper()[:3])
    dasar = f"{inisial}-{kode_warna}-{ukuran}".upper()[:PANJANG_SKU]

    kandidat, nomor = dasar, 2
    while Varian.objects.filter(sku__iexact=kandidat).exists():
        akhiran = f"-{nomor}"
        kandidat = f"{dasar[: PANJANG_SKU - len(akhiran)]}{akhiran}"
        nomor += 1
    return kandidat


def slug_unik(nama: str, queryset, *, instance=None, max_length: int = 160) -> str:
    """Slug dari nama; tambah akhiran urut bila sudah dipakai (case-insensitive)."""
    dasar = slugify(nama)[:max_length].strip("-") or "produk"
    qs = queryset.all()
    if instance:
        qs = qs.exclude(pk=instance.pk)
    kandidat, nomor = dasar, 2
    while qs.filter(slug__iexact=kandidat).exists():
        akhiran = f"-{nomor}"
        kandidat = f"{dasar[: max_length - len(akhiran)]}{akhiran}"
        nomor += 1
    return kandidat


def versi_katalog() -> int:
    return cache.get(KUNCI_VERSI_KATALOG, 0)


def segarkan_katalog() -> None:
    """Naikkan versi cache; semua respons tamu lama otomatis tidak terpakai."""
    cache.set(KUNCI_VERSI_KATALOG, versi_katalog() + 1, timeout=None)


def catat_perubahan_harga_produk(*, actor, produk, harga_lama, ip=None):
    if produk.harga == harga_lama:
        return
    catat(
        actor=actor,
        action=AuditLog.Action.PRICE_CHANGE,
        entity="produk",
        entity_id=produk.pk,
        before={"harga": harga_lama},
        after={"harga": produk.harga},
        ip=ip,
    )


def catat_perubahan_harga_beli(*, actor, varian, harga_lama, ip=None):
    if varian.harga_beli == harga_lama:
        return
    catat(
        actor=actor,
        action=AuditLog.Action.PRICE_CHANGE,
        entity="varian",
        entity_id=varian.pk,
        before={"harga_beli": harga_lama},
        after={"harga_beli": varian.harga_beli},
        ip=ip,
    )


def sudah_membeli(user, produk) -> bool:
    """PRD F-EC-08: ulasan hanya untuk pembeli dengan pesanan selesai."""
    # Import lokal agar modul katalog tidak bergantung pada orders saat dimuat.
    from apps.orders.models import Pesanan

    return Pesanan.objects.filter(
        user=user,
        status=Pesanan.Status.SELESAI,
        item__varian__produk=produk,
    ).exists()


def perbarui_ringkasan_ulasan(produk):
    agregat = produk.ulasan.filter(tampil=True).aggregate(
        rata=Avg("rating"), jumlah=Count("pk")
    )
    produk.rating = Decimal(agregat["rata"] or 0).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    produk.jumlah_ulasan = agregat["jumlah"]
    produk.save(update_fields=["rating", "jumlah_ulasan"])


def catat_moderasi_ulasan(*, actor, ulasan, before, ip=None):
    catat(
        actor=actor,
        action=AuditLog.Action.REVIEW_MODERATE,
        entity="ulasan",
        entity_id=ulasan.pk,
        before=before,
        after={"tampil": ulasan.tampil},
        ip=ip,
    )


def catat_panduan_ukuran(*, actor, entity_id, before=None, after=None, ip=None):
    catat(
        actor=actor,
        action=AuditLog.Action.SIZE_GUIDE_CHANGE,
        entity="panduan_ukuran",
        entity_id=entity_id,
        before=before,
        after=after,
        ip=ip,
    )


def proses_gambar(berkas, *, sisi_maks, folder, kunci="gambar"):
    """Validasi jenis/ukuran, proses ulang dengan Pillow; kembalikan ContentFile bernama acak."""
    if berkas.size > BATAS_FOTO_BYTE:
        raise ValidationError({kunci: ["Ukuran foto maksimal 5 MB."]})
    try:
        with Image.open(berkas) as gambar:
            format_ = gambar.format
            gambar.verify()
        if format_ not in FORMAT_FOTO:
            raise ValidationError({kunci: ["Format foto harus JPEG, PNG, atau WEBP."]})

        berkas.seek(0)
        with Image.open(berkas) as gambar:
            gambar.load()
            gambar.thumbnail((sisi_maks, sisi_maks))
            if format_ == "JPEG" and gambar.mode != "RGB":
                gambar = gambar.convert("RGB")
            buffer = BytesIO()
            gambar.save(buffer, format=format_)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValidationError({kunci: ["Berkas bukan gambar yang valid."]})

    nama = f"{folder}/{uuid4().hex}{FORMAT_FOTO[format_]}"
    return ContentFile(buffer.getvalue(), name=nama)


def simpan_foto(
    *, produk, berkas, jenis=FotoProduk.Jenis.DEPAN, alt="", urutan=0, kunci="gambar"
):
    gambar = proses_gambar(
        berkas, sisi_maks=SISI_MAKS_FOTO, folder="produk", kunci=kunci
    )
    foto = FotoProduk(produk=produk, jenis=jenis, alt=alt, urutan=urutan, gambar=gambar)
    try:
        foto.save()
    except Exception:
        # File sudah ditulis sebelum INSERT gagal; jangan tinggalkan file yatim.
        foto.gambar.delete(save=False)
        raise
    return foto
