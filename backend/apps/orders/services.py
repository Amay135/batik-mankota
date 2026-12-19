import hashlib
import json
import logging
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.catalog.models import Ulasan, Varian
from apps.crm.services import pelanggan_dari_kontak
from apps.inventory.exceptions import InsufficientStock
from apps.inventory.models import StockMovement
from apps.inventory.services import add_stock, consume_direct

from . import biteship, midtrans
from .models import ItemKeranjang, ItemPesanan, Keranjang, Pesanan

logger = logging.getLogger(__name__)

STATUS_ONGKIR_BELUM = "belum_dipilih"
STATUS_ONGKIR_OK = "ok"
STATUS_ONGKIR_TIDAK_TERSEDIA = "tidak_tersedia"
CACHE_TARIF_DETIK = 600


def keranjang_user(user):
    k, _ = Keranjang.objects.get_or_create(user=user)
    return k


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
    """Simpan kode pos tujuan + pilihan kurir. Ganti kode pos = pilihan kurir lama dibuang."""
    if kode_pos != keranjang.tujuan_kode_pos:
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


def _nomor_unik():
    while True:
        nomor = f"MK-{timezone.localdate():%y%m%d}-{secrets.randbelow(10**5):05d}"
        if not Pesanan.objects.filter(nomor=nomor).exists():
            return nomor


@transaction.atomic
def buat_pesanan(user, data):
    keranjang = keranjang_user(user)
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
        if not v.produk.aktif:
            raise ValidationError({"detail": "Produk tidak tersedia."})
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
        nomor=_nomor_unik(),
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
    )

    try:
        consume_direct(
            [(i.varian_id, i.jumlah) for i in items],
            ref_type="order",
            ref_id=pesanan.nomor,
            actor=user,
            movement_type=StockMovement.Type.ONLINE_OUT,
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
            jumlah=i.jumlah,
        )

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
    """Token Snap untuk pesanan; idempoten: pemanggilan berulang memakai token yang sama."""
    if not bisa_dibayar(pesanan):
        raise ValidationError({"detail": "Pesanan ini tidak bisa dibayar lagi."})
    if pesanan.snap_token:
        return pesanan.snap_token
    token = midtrans.buat_snap_token(pesanan)
    # Dua klik bersamaan bisa membuat dua token; yang pertama tersimpan yang dipakai.
    Pesanan.objects.filter(pk=pesanan.pk, snap_token="").update(snap_token=token)
    pesanan.refresh_from_db(fields=["snap_token"])
    return pesanan.snap_token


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


@transaction.atomic
def terapkan_status_gateway(nomor: str, data: dict) -> Pesanan:
    """Terapkan status resmi dari Midtrans ke pesanan. Idempoten: status final tidak diubah lagi.

    `data` harus berasal dari status API Midtrans (bukan payload webhook mentah).
    """
    pesanan = (
        Pesanan.objects.select_for_update().prefetch_related("item").get(nomor=nomor)
    )
    ts = str(data.get("transaction_status", ""))
    fraud = str(data.get("fraud_status", "accept"))

    try:
        nominal = Decimal(str(data.get("gross_amount", "")))
    except InvalidOperation:
        nominal = None
    if nominal != pesanan.total:
        logger.error("Nominal Midtrans tidak cocok untuk pesanan %s", nomor)
        raise ValidationError({"detail": "Nominal pembayaran tidak sesuai."})

    pesanan.status_gateway = ts[:20]
    pesanan.id_transaksi = str(data.get("transaction_id", pesanan.id_transaksi))[:64]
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
        elif ts in ("expire", "cancel", "failure"):
            pesanan.status = Pesanan.Status.BATAL
            _kembalikan_stok(pesanan)
        # "deny" (kartu ditolak) sengaja hanya dicatat di status_gateway: pelanggan mungkin masih bisa
        # mencoba kartu lain. Bila tidak jadi bayar, pesanan ditutup oleh kedaluwarsakan_pesanan().
    elif pesanan.status == Pesanan.Status.BATAL and ts in ("settlement", "capture"):
        # Pembayaran masuk setelah pesanan batal: butuh penanganan manual (refund).
        logger.warning("Pembayaran masuk untuk pesanan batal %s", nomor)
    pesanan.save()
    return pesanan


def proses_webhook(notif: dict) -> Pesanan:
    """Signature sudah diverifikasi di view. Status dicek ulang ke Midtrans sebelum dipercaya."""
    nomor = str(notif.get("order_id", ""))
    if not Pesanan.objects.filter(nomor=nomor).exists():
        raise Pesanan.DoesNotExist
    resmi = midtrans.status_transaksi(nomor)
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

    Sama seperti `kedaluwarsakan_pesanan`, status resmi Midtrans dicek lebih dulu: pembayaran
    yang keburu masuk tidak boleh dibatalkan, dan transaksi yang masih pending ditutup di
    Midtrans agar tidak bisa dibayar sesudahnya. Midtrans tidak terjangkau = gagal (502),
    tidak pernah dibatalkan secara buta. Aman dipanggil bersamaan dengan webhook/kedaluwarsa:
    stok hanya kembali sekali karena status dikunci dan dicek ulang.

    Catatan: Snap yang sudah terbuka di tab lain tanpa memilih metode bayar belum punya
    transaksi di Midtrans, jadi bila dibayar setelah pembatalan hanya tercatat sebagai
    peringatan di `terapkan_status_gateway` (refund manual).
    """
    nomor = pesanan.nomor
    if pesanan.status != Pesanan.Status.MENUNGGU:
        raise PesananTidakBisaDibatalkan("Pesanan ini sudah tidak bisa dibatalkan.")

    resmi = midtrans.status_transaksi(nomor)  # GatewayError dibiarkan naik (502)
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

    # Tidak ada transaksi di Midtrans: tutup sendiri.
    with transaction.atomic():
        terkunci = (
            Pesanan.objects.select_for_update()
            .prefetch_related("item")
            .get(nomor=nomor)
        )
        if terkunci.status != Pesanan.Status.MENUNGGU:
            raise PesananTidakBisaDibatalkan("Pesanan ini sudah tidak bisa dibatalkan.")
        terkunci.status = Pesanan.Status.BATAL
        terkunci.save(update_fields=["status"])
        _kembalikan_stok(terkunci)
    return terkunci


def produk_diulas_user(user) -> set[int]:
    """Id produk yang sudah diulas user (termasuk yang disembunyikan moderator)."""
    return set(Ulasan.objects.filter(user=user).values_list("produk_id", flat=True))


def kedaluwarsakan_pesanan(sekarang=None) -> dict:
    """Tutup pesanan yang lewat `batas_bayar` tanpa dibayar dan kembalikan stoknya.

    Dijalankan berkala (management command `batalkan_pesanan_kedaluwarsa`). Perlu karena Midtrans
    tidak mengirim notifikasi untuk pesanan yang Snap-nya tidak pernah dibuka, sehingga stoknya
    akan terkunci selamanya. Aman dijalankan berulang dan bersamaan dengan webhook.

    Pesanan yang sudah punya transaksi di Midtrans diserahkan ke status resmi Midtrans dulu
    (bisa jadi sudah dibayar di menit-menit terakhir). Gagal menghubungi Midtrans = dilewati dan
    dicoba lagi pada putaran berikutnya, tidak pernah dibatalkan secara buta.
    """
    sekarang = sekarang or timezone.now()
    nomor_list = list(
        Pesanan.objects.filter(
            status=Pesanan.Status.MENUNGGU, batas_bayar__lte=sekarang
        )
        .order_by("batas_bayar")
        .values_list("nomor", flat=True)
    )
    hasil = {"dibatalkan": 0, "dibayar": 0, "ditunda": 0, "dilewati": 0}
    for nomor in nomor_list:
        try:
            # Panggilan jaringan dilakukan di luar kunci baris.
            resmi = midtrans.status_transaksi(nomor)
        except midtrans.GatewayError:
            hasil["dilewati"] += 1
            continue
        try:
            if resmi is not None:
                pesanan = terapkan_status_gateway(nomor, resmi)
                if pesanan.status == Pesanan.Status.DIBAYAR:
                    hasil["dibayar"] += 1
                elif pesanan.status == Pesanan.Status.BATAL:
                    hasil["dibatalkan"] += 1
                else:
                    # Masih pending/deny di Midtrans: tunggu status final (expire) dari Midtrans.
                    hasil["ditunda"] += 1
                continue
        except ValidationError:
            hasil["dilewati"] += (
                1  # nominal tidak cocok: perlu dicek manual, jangan disentuh
            )
            continue
        # Tidak ada transaksi di Midtrans: tutup sendiri.
        with transaction.atomic():
            pesanan = (
                Pesanan.objects.select_for_update()
                .prefetch_related("item")
                .get(nomor=nomor)
            )
            if pesanan.status != Pesanan.Status.MENUNGGU:
                continue  # keburu diubah webhook/pelanggan
            pesanan.status = Pesanan.Status.BATAL
            pesanan.save(update_fields=["status"])
            _kembalikan_stok(pesanan)
        hasil["dibatalkan"] += 1
    return hasil


# ---------------------------------------------------------------- pengiriman (Biteship)

STATUS_KIRIM_SELESAI = "delivered"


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


def buat_pengiriman(nomor: str) -> Pesanan:
    """Kasir/admin membuat order kurir di Biteship; resi terisi otomatis dan pesanan jadi DIKIRIM.

    Baris pesanan dikunci selama memanggil Biteship supaya klik ganda tidak membuat dua resi
    (aksi ini jarang dan dilakukan staf, jadi kunci singkat dapat diterima).
    """
    with transaction.atomic():
        pesanan = Pesanan.objects.select_for_update().get(nomor=nomor)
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
        res = biteship.buat_order(pesanan, _item_paket_pesanan(pesanan))
        kurir = res.get("courier") or {}
        pesanan.biteship_order_id = str(res.get("id", ""))[:40]
        pesanan.biteship_tracking_id = str(kurir.get("tracking_id", ""))[:40]
        pesanan.resi = str(kurir.get("waybill_id") or "")[:60]
        pesanan.link_lacak = str(kurir.get("link") or "")[:300]
        pesanan.status_kirim = str(res.get("status", ""))[:24]
        pesanan.status = Pesanan.Status.DIKIRIM
        pesanan.save()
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


def proses_notifikasi_pengiriman(payload: dict) -> Pesanan | None:
    """Webhook Biteship. Hanya membawa secret bersama, jadi status `delivered` dicek ulang ke
    endpoint tracking sebelum pesanan ditutup (selaras aturan webhook repo: re-check). Idempoten."""
    order_id = str(payload.get("order_id") or "")
    if not order_id:
        return None  # uji registrasi webhook / payload tanpa order
    with transaction.atomic():
        pesanan = (
            Pesanan.objects.select_for_update()
            .filter(biteship_order_id=order_id)
            .first()
        )
        if pesanan is None:
            return None
        resi = payload.get("courier_waybill_id")
        tracking = payload.get("courier_tracking_id")
        status = str(payload.get("status") or "")
        if resi:
            pesanan.resi = str(resi)[:60]
        if tracking:
            pesanan.biteship_tracking_id = str(tracking)[:40]
        if status:
            pesanan.status_kirim = status[:24]
        pesanan.save()
        perlu_cek = (
            status == STATUS_KIRIM_SELESAI and pesanan.status == Pesanan.Status.DIKIRIM
        )
        tracking_id = pesanan.biteship_tracking_id
    if perlu_cek and tracking_id:
        resmi = biteship.ambil_tracking(
            tracking_id
        )  # gagal -> 502, Biteship akan mencoba ulang
        if resmi.get("status") == STATUS_KIRIM_SELESAI:
            with transaction.atomic():
                pesanan = Pesanan.objects.select_for_update().get(pk=pesanan.pk)
                if pesanan.status == Pesanan.Status.DIKIRIM:
                    pesanan.status = Pesanan.Status.SELESAI
                    pesanan.save(update_fields=["status"])
    pesanan.refresh_from_db()
    return pesanan
