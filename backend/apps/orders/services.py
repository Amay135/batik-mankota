import hashlib
import json
import logging
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.models import AuditLog
from apps.audit.services import catat
from apps.catalog.models import Ulasan, Varian
from apps.crm.services import pelanggan_dari_kontak
from apps.inventory.exceptions import InsufficientStock
from apps.inventory.models import StockMovement, StockReservation
from apps.inventory.services import (
    add_stock,
    consume_reserved,
    release,
    reserve,
)
from apps.notifications import services as notifications

from . import biteship, midtrans
from .models import (
    ItemKeranjang,
    ItemPesanan,
    Keranjang,
    Pesanan,
    RiwayatStatusPesanan,
)

logger = logging.getLogger(__name__)

STATUS_ONGKIR_BELUM = "belum_dipilih"
STATUS_ONGKIR_OK = "ok"
STATUS_ONGKIR_TIDAK_TERSEDIA = "tidak_tersedia"
CACHE_TARIF_DETIK = 600


def keranjang_user(user):
    k, _ = Keranjang.objects.get_or_create(user=user)
    return k


def pastikan_varian_bisa_dibeli(varian) -> None:
    """Produk dan varian harus sama-sama aktif untuk dijual."""
    if not varian.produk.aktif:
        raise ValidationError({"detail": "Produk tidak tersedia."})
    if not varian.aktif:
        raise ValidationError({"detail": "Varian produk tidak aktif."})


def item_keranjang(keranjang):
    return list(
        keranjang.item.select_related(
            "varian__stock", "varian__produk__kategori"
        ).prefetch_related("varian__produk__foto")
    )


def _item_paket(items) -> list[dict]:
    """Item untuk Biteship; berat per barang dari Produk.berat_gram (gram)."""
    paket = []
    for i in items:
        v, p = i.varian, i.varian.produk
        paket.append(
            {
                "name": f"{p.nama} {v.warna}/{v.ukuran}"[:120],
                "sku": v.sku,
                "value": p.harga,
                "quantity": i.jumlah,
                "weight": p.berat_gram,
            }
        )
    return paket


def opsi_pengiriman(items, kode_pos: str, *, segar: bool = False) -> list[dict]:
    """Opsi kurir untuk keranjang -> `kode_pos`. Di-cache sebentar agar ringkasan keranjang tidak
    memanggil Biteship di setiap aksi; `segar=True` (saat checkout) selalu bertanya ke Biteship."""
    paket = _item_paket(items)
    kunci = (
        "ongkir:"
        + hashlib.sha256(
            json.dumps([kode_pos, paket], sort_keys=True).encode()
        ).hexdigest()
    )
    if not segar:
        tersimpan = cache.get(kunci)
        if tersimpan is not None:
            return tersimpan
    opsi = biteship.cari_tarif(kode_pos, paket)
    cache.set(kunci, opsi, CACHE_TARIF_DETIK)
    return opsi


def _cocok(opsi: list[dict], kurir_kode: str, layanan_kode: str) -> dict | None:
    return next(
        (
            o
            for o in opsi
            if o["kurir_kode"] == kurir_kode and o["layanan_kode"] == layanan_kode
        ),
        None,
    )


def pengiriman_keranjang(keranjang, items) -> tuple[str, dict | None]:
    """(status, opsi terpilih) untuk pratinjau ongkir di ringkasan keranjang."""
    if not items or not keranjang.tujuan_kode_pos or not keranjang.kurir_kode:
        return STATUS_ONGKIR_BELUM, None
    try:
        opsi = opsi_pengiriman(items, keranjang.tujuan_kode_pos)
    except (biteship.PengirimanError, biteship.PengirimanDitolak):
        return STATUS_ONGKIR_TIDAK_TERSEDIA, None
    terpilih = _cocok(opsi, keranjang.kurir_kode, keranjang.layanan_kode)
    if terpilih is None:
        return STATUS_ONGKIR_TIDAK_TERSEDIA, None
    return STATUS_ONGKIR_OK, terpilih


def set_tujuan(keranjang, kode_pos: str, kurir_kode: str = "", layanan_kode: str = ""):
    """Simpan kode pos tujuan + pilihan kurir.

    Ganti kode pos tanpa pilihan kurir baru = pilihan lama dibuang; pilihan kurir baru yang
    dikirim bersama kode pos baru tetap disimpan (alur auto-pilih kurir di checkout).
    """
    if kode_pos != keranjang.tujuan_kode_pos and not (kurir_kode and layanan_kode):
        kurir_kode = layanan_kode = ""
    keranjang.tujuan_kode_pos = kode_pos
    keranjang.kurir_kode = kurir_kode
    keranjang.layanan_kode = layanan_kode
    keranjang.save(update_fields=["tujuan_kode_pos", "kurir_kode", "layanan_kode"])
    return keranjang


def hitung_ringkasan(items, voucher=None, pengiriman=None):
    """Semua angka dihitung di sini (server); frontend hanya menampilkan.

    `pengiriman` = (status, opsi terpilih atau None) dari `pengiriman_keranjang`.
    """
    status_ongkir, opsi = pengiriman or (STATUS_ONGKIR_BELUM, None)
    subtotal = sum(i.varian.produk.harga * i.jumlah for i in items)
    ongkir = opsi["harga"] if opsi and items else 0
    promo = ongkir if subtotal >= settings.GRATIS_ONGKIR_MIN else 0
    diskon, voucher_error = 0, None
    if voucher:
        voucher_error = voucher.cek(subtotal)
        if not voucher_error:
            diskon = voucher.hitung(subtotal)
    total = subtotal + ongkir - promo - diskon
    return {
        "jumlah_produk": len(items),
        "jumlah_barang": sum(i.jumlah for i in items),
        "subtotal": subtotal,
        "ongkir": ongkir,
        "promo_ongkir": promo,
        "diskon_voucher": diskon,
        "kode_voucher": voucher.kode if voucher and not voucher_error else "",
        "voucher_galat": voucher_error,
        "total": total,
        "gratis_ongkir_min": settings.GRATIS_ONGKIR_MIN,
        "status_ongkir": status_ongkir,
        "estimasi_kirim": opsi["estimasi"] if opsi else "",
        "kurir": f"{opsi['kurir_nama']} {opsi['layanan_nama']}".strip() if opsi else "",
    }


def nomor_unik(prefix: str = "MK"):
    while True:
        nomor = f"{prefix}-{timezone.localdate():%y%m%d}-{secrets.randbelow(10**5):05d}"
        if not Pesanan.objects.filter(nomor=nomor).exists():
            return nomor


STATUS_LUNAS = {
    Pesanan.Status.DIBAYAR,
    Pesanan.Status.DIPROSES,
    Pesanan.Status.DIKIRIM,
    Pesanan.Status.SELESAI,
}
# Nilai transaction_status resmi Midtrans yang dikenal; status lain ditolak tanpa mengubah data.
STATUS_GATEWAY_DIKENAL = {
    "capture",
    "settlement",
    "pending",
    "deny",
    "cancel",
    "expire",
    "failure",
    "authorize",
    "refund",
    "partial_refund",
    "chargeback",
    "partial_chargeback",
}
LABEL_STATUS_BAYAR = {
    "menunggu": "Menunggu pembayaran",
    "lunas": "Lunas",
    "batal": "Dibatalkan",
}


def status_bayar(pesanan) -> str:
    """Status pembayaran turunan; tidak ada kolom terpisah untuk itu."""
    if pesanan.status in STATUS_LUNAS or pesanan.dibayar_pada:
        return "lunas"
    if pesanan.status == Pesanan.Status.BATAL:
        return "batal"
    return "menunggu"


def status_pengiriman(pesanan) -> str:
    if pesanan.status_kirim:
        return pesanan.status_kirim
    if pesanan.status == Pesanan.Status.DIKIRIM:
        return "dikirim"
    if pesanan.status == Pesanan.Status.SELESAI:
        return "delivered"
    return ""


def bisa_diproses(pesanan) -> bool:
    return (
        pesanan.channel == Pesanan.Channel.ONLINE
        and pesanan.status == Pesanan.Status.DIBAYAR
    )


def bisa_dikirim(pesanan) -> bool:
    return (
        pesanan.channel == Pesanan.Channel.ONLINE
        and pesanan.status in (Pesanan.Status.DIBAYAR, Pesanan.Status.DIPROSES)
        and not pesanan.biteship_order_id
        and bool(pesanan.kurir_kode and pesanan.layanan_kode)
    )


def catat_riwayat(
    pesanan,
    sebelum: str,
    sesudah: str,
    *,
    sumber,
    aktor=None,
    catatan="",
    status_kirim="",
):
    return RiwayatStatusPesanan.objects.create(
        pesanan=pesanan,
        status_sebelum=sebelum,
        status_sesudah=sesudah,
        status_kirim=status_kirim,
        catatan=catatan[:200],
        sumber=sumber,
        aktor=aktor,
    )


class PesananError(Exception):
    """Galat bisnis pesanan dengan kode stabil untuk frontend (selaras format `code`/`message`)."""

    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


KUNCI_HASH_CHECKOUT = (
    "nama_lengkap",
    "whatsapp",
    "email",
    "alamat",
    "provinsi",
    "kota",
    "kecamatan",
    "kode_pos",
    "kurir_kode",
    "layanan_kode",
)


def _hash_checkout(data) -> str:
    isi = {k: data[k] for k in KUNCI_HASH_CHECKOUT}
    return hashlib.sha256(json.dumps(isi, sort_keys=True).encode()).hexdigest()


def _cari_checkout_idempoten(key: str, hash_: str, user) -> Pesanan | None:
    ada = Pesanan.objects.filter(idempotency_key=key).first()
    if ada is None:
        return None
    if (
        ada.channel != Pesanan.Channel.ONLINE
        or ada.idempotency_hash != hash_
        or ada.user_id != user.pk
    ):
        logger.warning(
            "Idempotency-Key %s konflik untuk checkout (pesanan %s)", key, ada.nomor
        )
        raise PesananError(
            "IDEMPOTENCY_KEY_KONFLIK",
            "Idempotency-Key sudah dipakai untuk checkout yang berbeda.",
            409,
        )
    logger.info("Checkout idempoten: kunci %s memakai pesanan %s", key, ada.nomor)
    return ada


def buat_pesanan(user, data, *, idempotency_key: str) -> tuple[Pesanan, bool]:
    """Buat pesanan dari keranjang; idempoten per Idempotency-Key (unique constraint DB).

    Mengembalikan (pesanan, dibuat). Key sama + payload sama mengembalikan pesanan yang sama
    tanpa reservasi stok baru; payload/user/channel berbeda ditolak 409.
    """
    key = (idempotency_key or "").strip()
    if not key or len(key) > 64:
        raise PesananError(
            "IDEMPOTENCY_KEY_TIDAK_VALID",
            "Header Idempotency-Key wajib diisi (maksimal 64 karakter).",
            400,
        )
    hash_ = _hash_checkout(data)
    ada = _cari_checkout_idempoten(key, hash_, user)
    if ada is not None:
        return ada, False
    try:
        with transaction.atomic():
            # Kunci baris keranjang: request bersamaan dari pembeli yang sama menunggu giliran,
            # lalu mengecek ulang Idempotency-Key sebelum membaca isi keranjang yang sudah dikosongkan.
            keranjang_awal = keranjang_user(user)
            keranjang = Keranjang.objects.select_for_update().get(pk=keranjang_awal.pk)
            ada = _cari_checkout_idempoten(key, hash_, user)
            if ada is not None:
                return ada, False
            pesanan = _buat_pesanan_baru(
                user, data, keranjang=keranjang, key=key, hash_=hash_
            )
            logger.info(
                "Pesanan %s dibuat lewat checkout (kunci %s)", pesanan.nomor, key
            )
            return pesanan, True
    except IntegrityError:
        # Perlindungan utama lintas proses = unique constraint `idempotency_key`: satu menang,
        # yang kalah membaca pesanan tersimpan (transaksinya sudah rollback tanpa reservasi yatim).
        ada = _cari_checkout_idempoten(key, hash_, user)
        if ada is not None:
            return ada, False
        raise


def _buat_pesanan_baru(user, data, *, keranjang, key: str, hash_: str) -> Pesanan:
    items = list(
        ItemKeranjang.objects.filter(keranjang=keranjang).order_by("varian_id")
    )
    if not items:
        raise ValidationError({"detail": "Keranjang masih kosong."})

    # Penguncian dan pengurangan stok ditangani inventory.services (satu sumber stok).
    varian = {
        v.id: v
        for v in Varian.objects.select_related("produk").filter(
            id__in=[i.varian_id for i in items]
        )
    }
    for i in items:
        v = varian[i.varian_id]
        pastikan_varian_bisa_dibeli(v)
        i.varian = v

    # Ongkir dihitung ulang ke Biteship dari kode pos + kurir yang dipilih, bukan angka dari klien.
    # Dilakukan sebelum stok dipotong; gagal di sini = tidak ada yang berubah.
    for i in items:
        i.varian = varian[i.varian_id]
    opsi = _cocok(
        opsi_pengiriman(items, data["kode_pos"], segar=True),
        data["kurir_kode"],
        data["layanan_kode"],
    )
    if opsi is None:
        raise ValidationError(
            {
                "kurir": "Layanan pengiriman ini tidak tersedia untuk kode pos tersebut. Pilih ulang kurir."
            }
        )
    r = hitung_ringkasan(items, keranjang.voucher, (STATUS_ONGKIR_OK, opsi))
    pesanan = Pesanan.objects.create(
        nomor=nomor_unik(),
        user=user,
        pelanggan=pelanggan_dari_kontak(
            data["nama_lengkap"], data["whatsapp"], data["email"]
        ),
        nama_lengkap=data["nama_lengkap"],
        whatsapp=data["whatsapp"],
        email=data["email"],
        alamat=data["alamat"],
        provinsi=data["provinsi"],
        kota=data["kota"],
        kecamatan=data["kecamatan"],
        kode_pos=data["kode_pos"],
        kurir=r["kurir"],
        kurir_kode=opsi["kurir_kode"],
        layanan_kode=opsi["layanan_kode"],
        estimasi_kirim=r["estimasi_kirim"],
        voucher_kode=r["kode_voucher"],
        subtotal=r["subtotal"],
        ongkir=r["ongkir"],
        promo_ongkir=r["promo_ongkir"],
        diskon=r["diskon_voucher"],
        total=r["total"],
        batas_bayar=timezone.now() + timedelta(hours=settings.BATAS_BAYAR_JAM),
        idempotency_key=key,
        idempotency_hash=hash_,
    )

    try:
        # Stok ditahan sebagai reservasi, bukan dikurangi fisik; dikonsumsi saat pembayaran sukses.
        reserve(
            [(i.varian_id, i.jumlah) for i in items],
            order_ref=pesanan.nomor,
            expires_at=pesanan.batas_bayar,
            actor=user,
        )
    except InsufficientStock as exc:
        v = varian[exc.variant_id]
        raise ValidationError(
            {"detail": f"Stok {v.produk.nama} ({v.warna}/{v.ukuran}) tidak mencukupi."}
        ) from exc

    for i in items:
        v, p = i.varian, i.varian.produk
        ItemPesanan.objects.create(
            pesanan=pesanan,
            varian=v,
            nama=p.nama,
            slug=p.slug,
            motif=p.motif.slug if p.motif else "",
            bentuk=p.bentuk,
            warna=v.warna,
            ukuran=v.ukuran,
            sku=v.sku,
            harga=p.harga,
            unit_cost=v.harga_beli,
            jumlah=i.jumlah,
        )

    catat_riwayat(
        pesanan,
        "",
        pesanan.status,
        sumber=RiwayatStatusPesanan.Sumber.PEMBELI,
        aktor=user,
        catatan="Pesanan dibuat",
    )
    notifications.pesanan_baru(pesanan)

    keranjang.item.all().delete()
    keranjang.voucher = None
    keranjang.save(update_fields=["voucher"])
    return pesanan


def bisa_dibayar(pesanan) -> bool:
    return (
        pesanan.status == Pesanan.Status.MENUNGGU
        and pesanan.batas_bayar > timezone.now()
    )


def snap_token(pesanan) -> str:
    """Token Snap untuk pesanan; idempoten: pemanggilan berulang memakai token yang sama.

    Baris pesanan dikunci selama pembuatan token agar dua klik bersamaan tidak membuat dua
    transaksi di Midtrans (sama seperti pola `buat_pengiriman`).
    """
    with transaction.atomic():
        terkunci = Pesanan.objects.select_for_update().get(pk=pesanan.pk)
        if not bisa_dibayar(terkunci):
            raise ValidationError({"detail": "Pesanan ini tidak bisa dibayar lagi."})
        if terkunci.snap_token:
            pesanan.snap_token = terkunci.snap_token
            return terkunci.snap_token
        token = midtrans.buat_snap_token(terkunci)
        terkunci.snap_token = token
        terkunci.save(update_fields=["snap_token"])
        pesanan.snap_token = token
        return token


def _metode(payment_type: str) -> str:
    return {
        "bank_transfer": Pesanan.Metode.TRANSFER,
        "echannel": Pesanan.Metode.TRANSFER,
        "qris": Pesanan.Metode.QRIS,
        "gopay": Pesanan.Metode.DOMPET,
        "shopeepay": Pesanan.Metode.DOMPET,
    }.get(payment_type, payment_type[:20])


def _kembalikan_stok(pesanan) -> None:
    for item in sorted(pesanan.item.all(), key=lambda i: i.varian_id):
        add_stock(
            item.varian_id,
            item.jumlah,
            ref_type="order",
            ref_id=pesanan.nomor,
            note="Pesanan dibatalkan/kedaluwarsa",
            movement_type=StockMovement.Type.RETURN_IN,
        )


def _lepas_stok(pesanan) -> None:
    """Lepas reservasi pesanan; pesanan lama (sebelum reservasi) dikembalikan lewat ledger."""
    release(pesanan.nomor)
    if not StockReservation.objects.filter(order_ref=pesanan.nomor).exists():
        _kembalikan_stok(pesanan)


def _punya_jejak_midtrans(pesanan) -> bool:
    """True bila pesanan pernah membuat Snap token atau menerima data transaksi Midtrans."""
    return bool(pesanan.snap_token or pesanan.id_transaksi or pesanan.status_gateway)


@transaction.atomic
def terapkan_status_gateway(nomor: str, data: dict) -> Pesanan:
    """Terapkan status resmi dari Midtrans ke pesanan. Idempoten: status final tidak diubah lagi.

    `data` harus berasal dari status API Midtrans (bukan payload webhook mentah).
    """
    pesanan = (
        Pesanan.objects.select_for_update().prefetch_related("item").get(nomor=nomor)
    )
    status_awal = pesanan.status
    ts = str(data.get("transaction_status", ""))
    fraud = str(data.get("fraud_status", "accept"))
    if ts not in STATUS_GATEWAY_DIKENAL:
        logger.warning(
            "Status Midtrans tidak dikenal untuk pesanan %s: %r", nomor, ts[:20]
        )
        raise ValidationError({"detail": "Status pembayaran tidak dikenal."})

    if data.get("order_id") and str(data["order_id"]) != nomor:
        logger.error("Identitas Midtrans tidak cocok untuk pesanan %s", nomor)
        raise ValidationError({"detail": "Identitas pembayaran tidak sesuai."})
    try:
        nominal = Decimal(str(data.get("gross_amount", "")))
    except InvalidOperation:
        nominal = None
    if nominal != pesanan.total:
        logger.error("Nominal Midtrans tidak cocok untuk pesanan %s", nomor)
        raise ValidationError({"detail": "Nominal pembayaran tidak sesuai."})

    # Status/field gateway yang sudah final (lunas atau batal) tidak boleh turun karena respons
    # Midtrans yang terlambat/terbalik urutan. Pesanan lunas hanya boleh menerima konfirmasi lunas.
    boleh_ubah_gateway = pesanan.status == Pesanan.Status.MENUNGGU or (
        pesanan.status in STATUS_LUNAS and ts in ("settlement", "capture")
    )
    if boleh_ubah_gateway:
        pesanan.status_gateway = ts[:20]
        pesanan.id_transaksi = str(data.get("transaction_id", pesanan.id_transaksi))[
            :64
        ]
        if data.get("payment_type"):
            pesanan.metode_bayar = _metode(str(data["payment_type"]))
        va = (data.get("va_numbers") or [{}])[0]
        if va.get("va_number"):
            pesanan.bank = str(va.get("bank", ""))[:10]
            pesanan.nomor_va = str(va["va_number"])[:24]

        if pesanan.status == Pesanan.Status.MENUNGGU:
            if ts == "settlement" or (ts == "capture" and fraud == "accept"):
                pesanan.status = Pesanan.Status.DIBAYAR
                pesanan.dibayar_pada = timezone.now()
                # Konsumsi reservasi sekali saja; pesanan lama tanpa reservasi sudah terpotong.
                try:
                    consume_reserved(
                        pesanan.nomor,
                        actor=pesanan.user,
                        ref_type="order",
                        ref_id=pesanan.nomor,
                    )
                except InsufficientStock:
                    logger.exception(
                        "Gagal mengonsumsi reservasi untuk pesanan %s", nomor
                    )
                    raise
                logger.info("Pembayaran pesanan %s diterapkan: dibayar", nomor)
            elif ts in ("expire", "cancel", "failure"):
                pesanan.status = Pesanan.Status.BATAL
                _lepas_stok(pesanan)
                logger.info("Pembayaran pesanan %s diterapkan: batal (%s)", nomor, ts)
            # "deny" (kartu ditolak) sengaja hanya dicatat di status_gateway: pelanggan mungkin masih bisa
            # mencoba kartu lain. Bila tidak jadi bayar, pesanan ditutup oleh kedaluwarsakan_pesanan().
        pesanan.save()
    elif pesanan.status == Pesanan.Status.BATAL and (
        ts == "settlement" or (ts == "capture" and fraud == "accept")
    ):
        # Pembayaran masuk setelah pesanan batal: tandai untuk refund manual (idempoten),
        # tanpa mengubah status atau menyentuh stok.
        logger.warning(
            "Pembayaran masuk untuk pesanan batal %s (status gateway %s)", nomor, ts
        )
        if not pesanan.perlu_refund:
            pesanan.perlu_refund = True
            if data.get("transaction_id"):
                pesanan.id_transaksi = str(data["transaction_id"])[:64]
            if data.get("payment_type"):
                pesanan.metode_bayar = _metode(str(data["payment_type"]))
            pesanan.save(update_fields=["perlu_refund", "id_transaksi", "metode_bayar"])
            catat_riwayat(
                pesanan,
                status_awal,
                pesanan.status,
                sumber=RiwayatStatusPesanan.Sumber.MIDTRANS,
                catatan="Pembayaran masuk setelah pesanan dibatalkan; perlu refund manual",
            )
            notifications.pembayaran_terlambat(pesanan)
    if pesanan.status != status_awal:
        catat_riwayat(
            pesanan,
            status_awal,
            pesanan.status,
            sumber=RiwayatStatusPesanan.Sumber.MIDTRANS,
            catatan="Status pembayaran diperbarui dari Midtrans",
        )
        if pesanan.status == Pesanan.Status.DIBAYAR:
            notifications.pembayaran_berhasil(pesanan)
        elif pesanan.status == Pesanan.Status.BATAL:
            notifications.pesanan_dibatalkan(pesanan)
    return pesanan


def tandai_refund_selesai(nomor: str, *, actor, catatan: str = "", ip=None) -> Pesanan:
    """Admin menandai refund manual sudah diproses (catatan internal, bukan konfirmasi Midtrans).

    Idempoten: permintaan ulang mengembalikan data yang sama tanpa menambah riwayat/audit.
    Status pesanan, pembayaran, dan stok tidak diubah.
    """
    with transaction.atomic():
        pesanan = Pesanan.objects.select_for_update().get(nomor=nomor)
        if (
            pesanan.channel != Pesanan.Channel.ONLINE
            or pesanan.status != Pesanan.Status.BATAL
            or not pesanan.perlu_refund
        ):
            raise PesananError(
                "BUKAN_KASUS_REFUND",
                "Pesanan ini tidak ditandai perlu refund manual.",
                409,
            )
        if pesanan.refund_selesai_pada is not None:
            logger.info("Refund manual pesanan %s sudah ditandai selesai", nomor)
            return pesanan
        catatan = (catatan or "").strip()[:300]
        pesanan.refund_selesai_pada = timezone.now()
        pesanan.refund_diproses_oleh = actor
        pesanan.refund_catatan = catatan
        pesanan.save(
            update_fields=[
                "refund_selesai_pada",
                "refund_diproses_oleh",
                "refund_catatan",
            ]
        )
        pesan_riwayat = "Refund manual ditandai selesai oleh admin"
        if catatan:
            pesan_riwayat += f": {catatan}"
        catat_riwayat(
            pesanan,
            pesanan.status,
            pesanan.status,
            sumber=RiwayatStatusPesanan.Sumber.ADMIN,
            aktor=actor,
            catatan=pesan_riwayat,
        )
        catat(
            actor=actor,
            action=AuditLog.Action.MANUAL_REFUND,
            entity="pesanan",
            entity_id=pesanan.nomor,
            before={"refund_selesai": False},
            after={"refund_selesai": True, "refund_catatan": catatan},
            ip=ip,
        )
        logger.info("Refund manual pesanan %s ditandai selesai oleh admin", nomor)
        return pesanan


def proses_webhook(notif: dict) -> Pesanan:
    """Signature sudah diverifikasi di view. Status dicek ulang ke Midtrans sebelum dipercaya."""
    nomor = str(notif.get("order_id", ""))
    if not Pesanan.objects.filter(nomor=nomor).exists():
        raise Pesanan.DoesNotExist
    try:
        resmi = midtrans.status_transaksi(nomor)
    except midtrans.GatewayError:
        logger.warning("Gagal memeriksa status Midtrans untuk pesanan %s", nomor)
        raise
    if resmi is None:
        raise midtrans.GatewayError()
    return terapkan_status_gateway(nomor, resmi)


def sinkron_status(pesanan) -> Pesanan:
    """Pelanggan menekan 'Cek status' (mis. webhook terlambat). Tanpa transaksi = tidak berubah."""
    resmi = midtrans.status_transaksi(pesanan.nomor)
    if resmi is None:
        return pesanan
    return terapkan_status_gateway(pesanan.nomor, resmi)


class PesananTidakBisaDibatalkan(Exception):
    """Pesanan tidak dalam kondisi yang boleh dibatalkan pembeli; pesan siap ditampilkan."""


def batalkan_pesanan(pesanan) -> Pesanan:
    """Pembeli membatalkan pesanan yang belum dibayar dan stoknya dikembalikan.

    Pesanan yang belum pernah punya Snap token/transaksi Midtrans dibatalkan lokal tanpa
    memanggil Midtrans. Pesanan dengan jejak Midtrans: status resmi diperiksa lebih dulu;
    pembayaran yang keburu masuk tidak boleh dibatalkan, transaksi pending ditutup di
    Midtrans, dan Midtrans tidak terjangkau = gagal (502), tidak pernah dibatalkan secara
    buta. Aman dipanggil bersamaan dengan webhook/kedaluwarsa: stok hanya kembali sekali
    karena status dikunci dan dicek ulang.

    Catatan: Snap yang sudah terbuka di tab lain tanpa memilih metode bayar belum punya
    transaksi di Midtrans, jadi bila dibayar setelah pembatalan hanya tercatat sebagai
    peringatan di `terapkan_status_gateway` (refund manual).
    """
    nomor = pesanan.nomor
    while True:
        segar = Pesanan.objects.only(
            "status", "snap_token", "id_transaksi", "status_gateway"
        ).get(nomor=nomor)
        if segar.status != Pesanan.Status.MENUNGGU:
            raise PesananTidakBisaDibatalkan("Pesanan ini sudah tidak bisa dibatalkan.")

        cek_selesai = False
        if _punya_jejak_midtrans(segar):
            # GatewayError dibiarkan naik (502)
            resmi = midtrans.status_transaksi(nomor)
            if resmi is not None:
                ts = str(resmi.get("transaction_status", ""))
                if ts in ("settlement", "capture"):
                    terapkan_status_gateway(nomor, resmi)
                    raise PesananTidakBisaDibatalkan(
                        "Pembayaran sudah masuk, pesanan tidak bisa dibatalkan."
                    )
                if ts not in ("expire", "cancel", "failure"):
                    midtrans.batalkan_transaksi(nomor)
                    resmi = midtrans.status_transaksi(nomor)
                if resmi is not None:
                    hasil = terapkan_status_gateway(nomor, resmi)
                    if hasil.status == Pesanan.Status.BATAL:
                        return hasil
                    raise PesananTidakBisaDibatalkan(
                        "Pembatalan belum bisa diproses. Coba lagi sebentar."
                    )
            cek_selesai = True

        # Tidak ada transaksi di Midtrans: tutup sendiri.
        with transaction.atomic():
            terkunci = (
                Pesanan.objects.select_for_update()
                .prefetch_related("item")
                .get(nomor=nomor)
            )
            if terkunci.status != Pesanan.Status.MENUNGGU:
                raise PesananTidakBisaDibatalkan(
                    "Pesanan ini sudah tidak bisa dibatalkan."
                )
            if not cek_selesai and _punya_jejak_midtrans(terkunci):
                # Snap token dibuat bersamaan setelah pemeriksaan awal: periksa dulu ke Midtrans.
                continue
            terkunci.status = Pesanan.Status.BATAL
            terkunci.save(update_fields=["status"])
            _lepas_stok(terkunci)
            catat_riwayat(
                terkunci,
                Pesanan.Status.MENUNGGU,
                terkunci.status,
                sumber=RiwayatStatusPesanan.Sumber.PEMBELI,
                aktor=terkunci.user,
                catatan="Dibatalkan pembeli",
            )
            notifications.pesanan_dibatalkan(terkunci)
            return terkunci


def produk_diulas_user(user) -> set[int]:
    """Id produk yang sudah diulas user (termasuk yang disembunyikan moderator)."""
    return set(Ulasan.objects.filter(user=user).values_list("produk_id", flat=True))


def _kedaluwarsakan_satu(nomor: str) -> str | None:
    """Proses satu pesanan kedaluwarsa; None bila statusnya sudah berubah lebih dulu."""
    while True:
        segar = Pesanan.objects.only(
            "status", "snap_token", "id_transaksi", "status_gateway"
        ).get(nomor=nomor)
        if segar.status != Pesanan.Status.MENUNGGU:
            return None

        cek_selesai = False
        if _punya_jejak_midtrans(segar):
            try:
                # Panggilan jaringan dilakukan di luar kunci baris.
                resmi = midtrans.status_transaksi(nomor)
            except midtrans.GatewayError:
                logger.warning(
                    "Job kedaluwarsa: status Midtrans pesanan %s tak dapat diperiksa; dilewati",
                    nomor,
                )
                return "dilewati"
            if resmi is not None:
                try:
                    pesanan = terapkan_status_gateway(nomor, resmi)
                except ValidationError:
                    return "dilewati"  # nominal tidak cocok: perlu dicek manual
                if pesanan.status == Pesanan.Status.DIBAYAR:
                    return "dibayar"
                if pesanan.status == Pesanan.Status.BATAL:
                    return "dibatalkan"
                # Masih pending/deny di Midtrans: tunggu status final (expire) dari Midtrans.
                return "ditunda"
            cek_selesai = True

        # Tanpa jejak Midtrans, atau Midtrans sudah menyatakan transaksi belum ada: tutup sendiri.
        with transaction.atomic():
            pesanan = (
                Pesanan.objects.select_for_update()
                .prefetch_related("item")
                .get(nomor=nomor)
            )
            if pesanan.status != Pesanan.Status.MENUNGGU:
                return None  # keburu diubah webhook/pelanggan
            if not cek_selesai and _punya_jejak_midtrans(pesanan):
                continue  # Snap token terbit bersamaan: periksa ke Midtrans dulu
            pesanan.status = Pesanan.Status.BATAL
            pesanan.save(update_fields=["status"])
            _lepas_stok(pesanan)
            catat_riwayat(
                pesanan,
                Pesanan.Status.MENUNGGU,
                pesanan.status,
                sumber=RiwayatStatusPesanan.Sumber.SISTEM,
                catatan="Kedaluwarsa batas pembayaran",
            )
            notifications.pesanan_dibatalkan(pesanan, oleh_sistem=True)
            return "dibatalkan"


def kedaluwarsakan_pesanan(sekarang=None) -> dict:
    """Tutup pesanan yang lewat `batas_bayar` tanpa dibayar dan kembalikan stoknya.

    Dijalankan berkala (management command `batalkan_pesanan_kedaluwarsa`). Perlu karena Midtrans
    tidak mengirim notifikasi untuk pesanan yang Snap-nya tidak pernah dibuka, sehingga stoknya
    akan terkunci selamanya. Aman dijalankan berulang dan bersamaan dengan webhook.

    Pesanan tanpa Snap token/transaksi Midtrans ditutup lokal tanpa memanggil Midtrans.
    Pesanan yang sudah punya jejak Midtrans diserahkan ke status resmi Midtrans dulu (bisa jadi
    sudah dibayar di menit-menit terakhir). Gagal menghubungi Midtrans = dilewati dan dicoba
    lagi pada putaran berikutnya, tidak pernah dibatalkan secara buta.
    """
    sekarang = sekarang or timezone.now()
    nomor_list = list(
        Pesanan.objects.filter(
            channel=Pesanan.Channel.ONLINE,
            status=Pesanan.Status.MENUNGGU,
            batas_bayar__lte=sekarang,
        )
        .order_by("batas_bayar")
        .values_list("nomor", flat=True)
    )
    hasil = {"dibatalkan": 0, "dibayar": 0, "ditunda": 0, "dilewati": 0}
    for nomor in nomor_list:
        hasil_satu = _kedaluwarsakan_satu(nomor)
        if hasil_satu:
            hasil[hasil_satu] += 1
    logger.info("Job kedaluwarsa pesanan selesai: %s", hasil)
    return hasil


# ---------------------------------------------------------------- pengiriman (Biteship)

STATUS_KIRIM_SELESAI = "delivered"
# Urutan status pengiriman Biteship yang dirilis; status lain diabaikan dan status lebih rendah
# tidak menimpa yang lebih tinggi (mencegah regresi akibat webhook terlambat/replay).
URUTAN_STATUS_KIRIM = {
    "confirmed": 1,
    "scheduled": 2,
    "allocated": 3,
    "picking_up": 4,
    "picked": 5,
    "in_transit": 6,
    "dropping_off": 7,
    "on_hold": 7,
    "return_in_transit": 8,
    "cancelled": 9,
    "rejected": 9,
    "returned": 9,
    "courier_not_found": 9,
    "disposed": 9,
    STATUS_KIRIM_SELESAI: 10,
}
# Status gagal/terminal: absorbing, event terlambat atau duplikat tidak boleh mengubahnya.
STATUS_KIRIM_BATAL = frozenset(
    {"cancelled", "rejected", "returned", "courier_not_found", "disposed"}
)
STATUS_KIRIM_TERMINAL = STATUS_KIRIM_BATAL | {STATUS_KIRIM_SELESAI}
# dropping_off dan on_hold adalah status bercabang (bukan urutan), jadi perpindahan
# di antara keduanya diabaikan sampai ada aturan transisi resmi.
STATUS_KIRIM_SERUMPUN = frozenset({"dropping_off", "on_hold"})
EVENT_WEBHOOK_BITESHIP_DIKENAL = {"order.status", "order.waybill_id"}


def _boleh_ubah_status_kirim(kirim_lama: str, kirim_baru: str) -> bool:
    if kirim_lama in STATUS_KIRIM_TERMINAL:
        return False
    if kirim_lama in STATUS_KIRIM_SERUMPUN and kirim_baru in STATUS_KIRIM_SERUMPUN:
        return False
    return URUTAN_STATUS_KIRIM[kirim_baru] > URUTAN_STATUS_KIRIM.get(kirim_lama, 0)


def _item_paket_pesanan(pesanan) -> list[dict]:
    paket = []
    for i in pesanan.item.select_related("varian__produk"):
        paket.append(
            {
                "name": f"{i.nama} {i.warna}/{i.ukuran}"[:120],
                "sku": i.sku,
                "value": i.harga,
                "quantity": i.jumlah,
                "weight": i.varian.produk.berat_gram,
            }
        )
    return paket


@transaction.atomic
def proses_pesanan(nomor: str, actor, ip=None) -> Pesanan:
    """Admin memulai pemrosesan pesanan yang sudah dibayar (dibayar -> diproses)."""
    pesanan = Pesanan.objects.select_for_update().get(nomor=nomor)
    if pesanan.channel != Pesanan.Channel.ONLINE:
        raise ValidationError({"detail": "Hanya pesanan online yang dapat diproses."})
    if not bisa_diproses(pesanan):
        raise ValidationError(
            {"detail": "Hanya pesanan yang sudah dibayar yang dapat diproses."}
        )
    pesanan.status = Pesanan.Status.DIPROSES
    pesanan.save(update_fields=["status"])
    catat_riwayat(
        pesanan,
        Pesanan.Status.DIBAYAR,
        pesanan.status,
        sumber=RiwayatStatusPesanan.Sumber.ADMIN,
        aktor=actor,
        catatan="Pesanan diproses",
    )
    catat(
        actor=actor,
        action=AuditLog.Action.ORDER_PROCESS,
        entity="pesanan",
        entity_id=pesanan.nomor,
        before={"status": Pesanan.Status.DIBAYAR},
        after={"status": pesanan.status},
        ip=ip,
    )
    notifications.pesanan_diproses(pesanan)
    return pesanan


PENANDA_PENGIRIMAN = "menunggu_biteship"


def buat_pengiriman(nomor: str, actor=None, ip=None) -> Pesanan:
    """Kasir/admin membuat order kurir di Biteship; resi terisi otomatis dan pesanan jadi DIKIRIM.

    Idempoten: baris diklaim dengan penanda (commit sebelum memanggil Biteship) sehingga klik
    ganda/request bersamaan tidak membuat dua shipment. Bila Biteship menolak (4xx) penanda
    dilepas dan bisa dicoba lagi; bila hasilnya ambigu (timeout/5xx) penanda dipertahankan agar
    retry tidak membuat shipment kedua — staf mencocokkan manual di dashboard Biteship.
    """
    with transaction.atomic():
        pesanan = Pesanan.objects.select_for_update().get(nomor=nomor)
        if pesanan.channel != Pesanan.Channel.ONLINE:
            raise ValidationError({"detail": "Hanya pesanan online yang bisa dikirim."})
        if pesanan.biteship_order_id == PENANDA_PENGIRIMAN:
            raise ValidationError(
                {
                    "detail": "Pengiriman pesanan ini sedang diproses atau statusnya belum pasti. Periksa dashboard Biteship sebelum mencoba lagi."
                }
            )
        if pesanan.biteship_order_id:
            raise ValidationError(
                {"detail": "Pengiriman untuk pesanan ini sudah dibuat."}
            )
        if pesanan.status not in (Pesanan.Status.DIBAYAR, Pesanan.Status.DIPROSES):
            raise ValidationError(
                {"detail": "Hanya pesanan yang sudah dibayar yang bisa dikirim."}
            )
        if not (pesanan.kurir_kode and pesanan.layanan_kode):
            raise ValidationError({"detail": "Pesanan ini tidak punya data kurir."})
        pesanan.biteship_order_id = PENANDA_PENGIRIMAN
        pesanan.save(update_fields=["biteship_order_id"])
    try:
        res = biteship.buat_order(pesanan, _item_paket_pesanan(pesanan))
    except biteship.PengirimanDitolak:
        # Biteship memastikan permintaan ditolak: tidak ada shipment, aman dicoba lagi.
        Pesanan.objects.filter(
            pk=pesanan.pk, biteship_order_id=PENANDA_PENGIRIMAN
        ).update(biteship_order_id="")
        raise
    except Exception:
        logger.error(
            "Hasil pembuatan pengiriman Biteship untuk pesanan %s tidak pasti", nomor
        )
        raise
    with transaction.atomic():
        pesanan = Pesanan.objects.select_for_update().get(pk=pesanan.pk)
        status_awal = pesanan.status
        kurir = res.get("courier") or {}
        pesanan.biteship_order_id = str(res.get("id", "")).strip()[:40]
        pesanan.biteship_tracking_id = str(kurir.get("tracking_id") or "").strip()[:40]
        pesanan.resi = str(kurir.get("waybill_id") or "").strip()[:60]
        pesanan.link_lacak = str(kurir.get("link") or "").strip()[:300]
        pesanan.status_kirim = str(res.get("status") or "").strip()[:24]
        pesanan.status = Pesanan.Status.DIKIRIM
        pesanan.save()
        catat_riwayat(
            pesanan,
            status_awal,
            pesanan.status,
            sumber=RiwayatStatusPesanan.Sumber.ADMIN,
            aktor=actor,
            catatan=(
                "Pengiriman dibuat via Biteship"
                if pesanan.biteship_tracking_id
                else "Pengiriman dibuat via Biteship (data tracking belum tersedia)"
            ),
            status_kirim=pesanan.status_kirim,
        )
        if actor:
            catat(
                actor=actor,
                action=AuditLog.Action.ORDER_PROCESS,
                entity="pesanan",
                entity_id=pesanan.nomor,
                before={"status": status_awal},
                after={"status": pesanan.status, "resi": pesanan.resi},
                ip=ip,
            )
    if pesanan.status == Pesanan.Status.DIKIRIM:
        notifications.pesanan_dikirim(pesanan)
    return pesanan


def lacak_pesanan(pesanan) -> dict:
    """Riwayat perjalanan paket dari Biteship (kosong bila belum ada pengiriman)."""
    if not pesanan.biteship_tracking_id:
        return {"resi": pesanan.resi, "status": pesanan.status_kirim, "riwayat": []}
    data = biteship.ambil_tracking(pesanan.biteship_tracking_id)
    return {
        "resi": data.get("waybill_id") or pesanan.resi,
        "status": data.get("status") or pesanan.status_kirim,
        "riwayat": [
            {
                "waktu": h.get("updated_at", ""),
                "status": h.get("status", ""),
                "keterangan": h.get("note", ""),
            }
            for h in data.get("history", [])
        ],
    }


def _teks_webhook(nilai, maks: int) -> str:
    if not isinstance(nilai, (str, int)) or isinstance(nilai, bool):
        return ""
    return str(nilai).strip()[:maks]


def proses_notifikasi_pengiriman(payload: dict) -> Pesanan | None:
    """Webhook Biteship. Hanya membawa secret bersama, jadi status `delivered` tidak pernah
    ditulis dari payload: endpoint tracking resmi harus mengonfirmasi lebih dulu sebelum
    pengiriman ditandai delivered dan pesanan ditutup. Idempoten dan tidak pernah mundur."""
    if not isinstance(payload, dict):
        return None
    order_id = _teks_webhook(payload.get("order_id"), 40)
    if not order_id:
        return None  # uji registrasi webhook / payload tanpa order
    event = _teks_webhook(payload.get("event"), 30)
    if event and event not in EVENT_WEBHOOK_BITESHIP_DIKENAL:
        logger.info(
            "Webhook Biteship event %s untuk order %s diabaikan", event, order_id
        )
        return None
    status = _teks_webhook(payload.get("status"), 24).lower()
    if status and status not in URUTAN_STATUS_KIRIM:
        logger.warning(
            "Webhook Biteship: status tidak dikenal untuk order %s; diabaikan", order_id
        )
        return None
    resi = _teks_webhook(payload.get("courier_waybill_id"), 60)
    tracking = _teks_webhook(payload.get("courier_tracking_id"), 40)
    with transaction.atomic():
        pesanan = (
            Pesanan.objects.select_for_update()
            .filter(biteship_order_id=order_id)
            .first()
        )
        if pesanan is None:
            return None
        # Status terminal/terkunci bersifat absorbing: abaikan seluruh event terlambat/duplikat.
        if (
            pesanan.status == Pesanan.Status.SELESAI
            or pesanan.status_kirim in STATUS_KIRIM_BATAL
        ):
            return None
        if (
            tracking
            and pesanan.biteship_tracking_id
            and tracking != pesanan.biteship_tracking_id
        ):
            logger.warning(
                "Webhook Biteship: tracking_id tidak cocok untuk pesanan %s; diabaikan",
                pesanan.nomor,
            )
            return None
        status_awal, kirim_awal, resi_awal = (
            pesanan.status,
            pesanan.status_kirim,
            pesanan.resi,
        )
        if resi:
            pesanan.resi = resi
        if tracking:
            pesanan.biteship_tracking_id = tracking
        # Status `delivered` dari payload belum sah sampai diverifikasi ke tracking resmi.
        if status and status != STATUS_KIRIM_SELESAI:
            if _boleh_ubah_status_kirim(pesanan.status_kirim, status):
                pesanan.status_kirim = status
        berubah = (pesanan.status_kirim, pesanan.resi) != (kirim_awal, resi_awal)
        pesanan.save()
        if berubah:
            kirim_berubah = pesanan.status_kirim != kirim_awal
            catat_riwayat(
                pesanan,
                status_awal,
                pesanan.status,
                sumber=RiwayatStatusPesanan.Sumber.BITESHIP,
                catatan=(
                    f"Status pengiriman: {pesanan.status_kirim}"
                    if kirim_berubah and pesanan.status_kirim
                    else "Nomor resi diperbarui"
                ),
                status_kirim=pesanan.status_kirim,
            )
            notifications.pengiriman_diperbarui(pesanan)
        perlu_cek = (
            status == STATUS_KIRIM_SELESAI
            and pesanan.status == Pesanan.Status.DIKIRIM
            and pesanan.status_kirim not in STATUS_KIRIM_BATAL
        )
        tracking_id = pesanan.biteship_tracking_id
        pk = pesanan.pk
        nomor = pesanan.nomor
    if perlu_cek:
        if not tracking_id:
            logger.warning(
                "Webhook delivered Biteship tanpa tracking_id untuk pesanan %s; status belum diubah",
                nomor,
            )
        else:
            resmi = biteship.ambil_tracking(
                tracking_id
            )  # gagal/rusak -> galat, Biteship akan mencoba ulang
            if resmi.get("status") == STATUS_KIRIM_SELESAI:
                with transaction.atomic():
                    pesanan = Pesanan.objects.select_for_update().get(pk=pk)
                    if (
                        pesanan.status == Pesanan.Status.DIKIRIM
                        and pesanan.status_kirim not in STATUS_KIRIM_BATAL
                    ):
                        pesanan.status_kirim = STATUS_KIRIM_SELESAI
                        if not pesanan.resi and resmi.get("waybill_id"):
                            pesanan.resi = str(resmi["waybill_id"])[:60]
                        pesanan.status = Pesanan.Status.SELESAI
                        pesanan.save()
                        catat_riwayat(
                            pesanan,
                            Pesanan.Status.DIKIRIM,
                            pesanan.status,
                            sumber=RiwayatStatusPesanan.Sumber.BITESHIP,
                            catatan="Paket sudah diterima",
                            status_kirim=pesanan.status_kirim,
                        )
                        notifications.pengiriman_diperbarui(pesanan)
                        notifications.pesanan_selesai(pesanan)
    pesanan.refresh_from_db()
    return pesanan
