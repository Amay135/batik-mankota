"""Dashboard pesanan marketplace admin: daftar, detail, proses, pengiriman, riwayat."""

import time
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import totp
from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.audit.models import AuditLog
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.orders import biteship, services
from apps.orders.models import ItemPesanan, Pesanan, RiwayatStatusPesanan
from apps.pos.models import CashShift, Employee

PASSWORD = "rahasia-kuat-1"
LIST_URL = "/api/v1/admin/pesanan/"
RINGKASAN_URL = "/api/v1/admin/pesanan/ringkasan/"


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def pembeli(db):
    return User.objects.create_user(
        email="pembeli@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pembeli",
    )


@pytest.fixture
def shift(db, kasir):
    karyawan = Employee.objects.create(name="Kasir Satu")
    return CashShift.objects.create(
        employee=karyawan,
        holder_name="Kasir Satu",
        opening_cash=0,
        opened_by=kasir,
    )


@pytest.fixture
def varian(db):
    kategori = Kategori.objects.create(nama="Pria", slug="pria", label_pendek="Pria")
    motif = Motif.objects.create(nama="Parang", slug="parang")
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )
    return Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="KM-001", harga_beli=200_000
    )


def _admin_client(user, *, verified=True):
    c = APIClient()
    c.force_login(user)
    if verified:
        session = c.session
        session[ADMIN_2FA_SESSION_KEY] = user.pk
        session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
        session.save()
    return c


def _online(pembeli, nomor, status=Pesanan.Status.MENUNGGU, **extra):
    data = {
        "nomor": nomor,
        "user": pembeli,
        "status": status,
        "nama_lengkap": "Rina Wulandari",
        "whatsapp": "0812 8690 1234",
        "email": "rina@email.com",
        "alamat": "Jl. Slamet Riyadi No. 18",
        "provinsi": "Jawa Tengah",
        "kota": "Kota Surakarta",
        "kecamatan": "Laweyan",
        "kode_pos": "57148",
        "kurir": "JNE Reguler",
        "kurir_kode": "jne",
        "layanan_kode": "reg",
        "estimasi_kirim": "1 - 2 days",
        "subtotal": 365_000,
        "ongkir": 10_000,
        "total": 375_000,
        "metode_bayar": "transfer_bank",
    }
    if status in services.STATUS_LUNAS:
        data["dibayar_pada"] = timezone.now()
    data.update(extra)
    return Pesanan.objects.create(**data)


def _pos(kasir, shift, nomor):
    return Pesanan.objects.create(
        nomor=nomor,
        channel=Pesanan.Channel.POS,
        kasir=kasir,
        shift=shift,
        status=Pesanan.Status.DIBAYAR,
        metode_bayar=Pesanan.Metode.TUNAI,
        cash_received=100_000,
        subtotal=100_000,
        total=100_000,
    )


def _item(pesanan, varian):
    return ItemPesanan.objects.create(
        pesanan=pesanan,
        varian=varian,
        nama="Kemeja Parang (snapshot)",
        slug="kemeja-parang",
        motif="parang",
        bentuk="kemeja",
        warna="indigo",
        ukuran="L",
        sku=varian.sku,
        harga=365_000,
        unit_cost=200_000,
        jumlah=2,
    )


# ---------- daftar & ringkasan ----------


def test_daftar_hanya_pesanan_online_dengan_filter_dan_pagination(
    admin, pembeli, kasir, shift
):
    _online(
        pembeli, "MK-1", nama_lengkap="Rina Wulandari", status=Pesanan.Status.MENUNGGU
    )
    _online(pembeli, "MK-2", nama_lengkap="Budi Santoso", status=Pesanan.Status.DIBAYAR)
    _online(
        pembeli, "MK-3", nama_lengkap="Citra Lestari", status=Pesanan.Status.SELESAI
    )
    _online(pembeli, "MK-4", nama_lengkap="Dewi", status=Pesanan.Status.BATAL)
    _pos(kasir, shift, "POS-1")
    client = _admin_client(admin)

    data = client.get(LIST_URL).json()
    assert data["count"] == 4
    nomor = [p["nomor"] for p in data["results"]]
    assert nomor == ["MK-4", "MK-3", "MK-2", "MK-1"]
    assert "POS-1" not in nomor
    assert all(
        p["status_bayar"] in ("menunggu", "lunas", "batal") for p in data["results"]
    )

    assert client.get(f"{LIST_URL}?q=Rina").json()["count"] == 1
    assert client.get(f"{LIST_URL}?q=MK-2").json()["results"][0]["nomor"] == "MK-2"
    assert (
        client.get(f"{LIST_URL}?status=dibayar").json()["results"][0]["nomor"] == "MK-2"
    )
    assert client.get(f"{LIST_URL}?status_bayar=lunas").json()["count"] == 2
    assert client.get(f"{LIST_URL}?status_bayar=batal").json()["count"] == 1
    assert client.get(f"{LIST_URL}?status_kirim=belum").json()["count"] == 4

    halaman = client.get(f"{LIST_URL}?per_halaman=2&page=2").json()
    assert halaman["count"] == 4 and len(halaman["results"]) == 2
    assert halaman["results"][0]["nomor"] == "MK-2"

    kemarin = (timezone.localdate() - timedelta(days=1)).isoformat()
    assert client.get(f"{LIST_URL}?sampai={kemarin}").json()["count"] == 0
    assert client.get(f"{LIST_URL}?dari={kemarin}").json()["count"] == 4


def test_ringkasan_hanya_menghitung_online(admin, pembeli, kasir, shift):
    _online(pembeli, "MK-1", status=Pesanan.Status.MENUNGGU)
    _online(pembeli, "MK-2", status=Pesanan.Status.DIBAYAR)
    _online(pembeli, "MK-3", status=Pesanan.Status.DIPROSES)
    _online(pembeli, "MK-4", status=Pesanan.Status.DIKIRIM)
    _online(pembeli, "MK-5", status=Pesanan.Status.SELESAI)
    _online(pembeli, "MK-6", status=Pesanan.Status.BATAL)
    _pos(kasir, shift, "POS-1")
    r = _admin_client(admin).get(RINGKASAN_URL)
    assert r.status_code == 200
    assert r.json() == {
        "total": 6,
        "menunggu_pembayaran": 1,
        "perlu_diproses": 2,
        "dalam_pengiriman": 1,
        "selesai": 1,
    }


# ---------- izin ----------


def test_izin_semua_endpoint_admin(admin, kasir, pembeli):
    nomor = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR).nomor
    tamu = APIClient()
    user = APIClient()
    user.force_login(pembeli)
    kasir_client = _admin_client(kasir)
    belum_2fa = _admin_client(admin, verified=False)
    admin_client = _admin_client(admin)

    endpoints = [
        ("get", LIST_URL),
        ("get", RINGKASAN_URL),
        ("get", f"{LIST_URL}{nomor}/"),
        ("post", f"{LIST_URL}{nomor}/proses/"),
    ]
    for method, url in endpoints:
        assert getattr(tamu, method)(url).status_code == 401
        assert getattr(user, method)(url).status_code == 403
        assert getattr(kasir_client, method)(url).status_code == 403
        assert getattr(belum_2fa, method)(url).status_code == 403
        assert getattr(admin_client, method)(url).status_code not in (401, 403)


# ---------- detail ----------


def test_detail_snapshot_item_pengiriman_dan_riwayat(admin, pembeli, varian):
    p = _online(
        pembeli,
        "MK-1",
        status=Pesanan.Status.DIPROSES,
        biteship_order_id="bsid-1",
        biteship_tracking_id="trk-1",
        status_kirim="picked",
        resi="RESI123",
        link_lacak="https://biteship.com/trk-1",
    )
    _item(p, varian)
    services.catat_riwayat(
        p,
        Pesanan.Status.MENUNGGU,
        Pesanan.Status.DIBAYAR,
        sumber=RiwayatStatusPesanan.Sumber.MIDTRANS,
    )
    services.catat_riwayat(
        p,
        Pesanan.Status.DIBAYAR,
        Pesanan.Status.DIPROSES,
        sumber=RiwayatStatusPesanan.Sumber.ADMIN,
        aktor=admin,
    )
    # Harga produk berubah setelah transaksi: detail harus memakai snapshot ItemPesanan.
    varian.produk.harga = 999_000
    varian.produk.save(update_fields=["harga"])

    r = _admin_client(admin).get(f"{LIST_URL}MK-1/")
    assert r.status_code == 200
    d = r.json()
    assert d["nomor"] == "MK-1" and d["email"] == "rina@email.com"
    assert d["status_bayar"] == "lunas"
    assert d["item"][0]["harga"] == 365_000 and d["item"][0]["subtotal"] == 730_000
    assert d["resi"] == "RESI123" and d["status_kirim"] == "picked"
    assert d["status_pengiriman"] == "picked"
    assert d["bisa_diproses"] is False and d["bisa_dikirim"] is False
    assert [x["status_sesudah"] for x in d["riwayat"]] == ["dibayar", "diproses"]
    assert d["riwayat"][1]["aktor_email"] == admin.email
    assert d["riwayat"][0]["sumber"] == "midtrans"


def test_detail_tidak_bisa_mengakses_pos(admin, pembeli, kasir, shift):
    _pos(kasir, shift, "POS-1")
    _online(pembeli, "MK-1")
    client = _admin_client(admin)
    assert client.get(f"{LIST_URL}POS-1/").status_code == 404
    assert client.get(f"{LIST_URL}TIDAK-ADA/").status_code == 404


# ---------- proses pesanan ----------


@pytest.mark.parametrize(
    "status",
    [
        Pesanan.Status.MENUNGGU,
        Pesanan.Status.DIPROSES,
        Pesanan.Status.DIKIRIM,
        Pesanan.Status.SELESAI,
        Pesanan.Status.BATAL,
    ],
)
def test_proses_transisi_illegal_ditolak(admin, pembeli, status):
    p = _online(pembeli, "MK-1", status=status)
    jumlah_riwayat = RiwayatStatusPesanan.objects.filter(pesanan=p).count()
    r = _admin_client(admin).post(f"{LIST_URL}MK-1/proses/")
    assert r.status_code == 400
    p.refresh_from_db()
    assert p.status == status
    assert RiwayatStatusPesanan.objects.filter(pesanan=p).count() == jumlah_riwayat
    assert not AuditLog.objects.filter(action=AuditLog.Action.ORDER_PROCESS).exists()


def test_proses_pesanan_dibayar_berhasil_dan_tercatat(admin, pembeli):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR)
    r = _admin_client(admin).post(f"{LIST_URL}MK-1/proses/")
    assert r.status_code == 200, r.content
    assert r.json()["status"] == "diproses"
    p.refresh_from_db()
    assert p.status == Pesanan.Status.DIPROSES
    assert p.dibayar_pada is not None  # status pembayaran tidak diubah manual
    assert services.status_bayar(p) == "lunas"

    riwayat = RiwayatStatusPesanan.objects.get(pesanan=p)
    assert (riwayat.status_sebelum, riwayat.status_sesudah) == ("dibayar", "diproses")
    assert riwayat.sumber == "admin" and riwayat.aktor == admin

    log = AuditLog.objects.get(action=AuditLog.Action.ORDER_PROCESS)
    assert log.actor == admin and log.entity_id == "MK-1"
    assert log.before == {"status": "dibayar"}
    assert log.after == {"status": "diproses"}


def test_proses_tidak_untuk_pesanan_pos(admin, kasir, shift):
    _pos(kasir, shift, "POS-1")
    r = _admin_client(admin).post(f"{LIST_URL}POS-1/proses/")
    assert r.status_code == 404
    assert Pesanan.objects.get(nomor="POS-1").status == Pesanan.Status.DIBAYAR


# ---------- pengiriman Biteship ----------


def test_buat_pengiriman_dari_admin_mencatat_riwayat_dan_audit(
    admin, pembeli, varian, biteship_palsu
):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR)
    _item(p, varian)
    client = _admin_client(admin)
    assert client.get(f"{LIST_URL}MK-1/").json()["bisa_dikirim"] is True

    r = client.post("/api/v1/pesanan/MK-1/pengiriman/")
    assert r.status_code == 200, r.content
    j = r.json()
    assert j["status"] == "dikirim" and j["resi"] == "RESI123"
    p.refresh_from_db()
    assert p.status == Pesanan.Status.DIKIRIM and p.biteship_order_id == "bsid-1"
    riwayat = list(
        RiwayatStatusPesanan.objects.filter(pesanan=p).values_list(
            "status_sebelum", "status_sesudah", "sumber", "aktor_id"
        )
    )
    assert riwayat == [("dibayar", "dikirim", "admin", admin.pk)]
    assert AuditLog.objects.filter(
        action=AuditLog.Action.ORDER_PROCESS, entity_id="MK-1"
    ).exists()
    assert client.get(f"{LIST_URL}MK-1/").json()["bisa_dikirim"] is False


def test_pengiriman_ganda_dicegah(admin, pembeli, varian, biteship_palsu):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR)
    _item(p, varian)
    client = _admin_client(admin)
    assert client.post("/api/v1/pesanan/MK-1/pengiriman/").status_code == 200
    assert client.post("/api/v1/pesanan/MK-1/pengiriman/").status_code == 400
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1
    assert RiwayatStatusPesanan.objects.filter(pesanan=p).count() == 1


def test_pengiriman_ditolak_bila_belum_dibayar_atau_pos(
    admin, pembeli, kasir, shift, varian, biteship_palsu
):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.MENUNGGU)
    _item(p, varian)
    pos = _pos(kasir, shift, "POS-1")
    client = _admin_client(admin)
    assert client.post("/api/v1/pesanan/MK-1/pengiriman/").status_code == 400
    assert client.post("/api/v1/pesanan/POS-1/pengiriman/").status_code == 404
    assert not [c for c in biteship_palsu.calls if c[1] == "/orders"]
    p.refresh_from_db()
    pos.refresh_from_db()
    assert p.status == Pesanan.Status.MENUNGGU
    assert pos.status == Pesanan.Status.DIBAYAR
    assert RiwayatStatusPesanan.objects.filter(pesanan=p).count() == 0


def test_biteship_gagal_status_dan_riwayat_tidak_berubah(
    admin, pembeli, varian, biteship_palsu
):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIPROSES)
    _item(p, varian)
    biteship_palsu.gagal = biteship.PengirimanError()
    r = _admin_client(admin).post("/api/v1/pesanan/MK-1/pengiriman/")
    assert r.status_code == 502
    p.refresh_from_db()
    assert p.status == Pesanan.Status.DIPROSES
    assert p.biteship_order_id == services.PENANDA_PENGIRIMAN
    assert RiwayatStatusPesanan.objects.filter(pesanan=p).count() == 0
    assert not AuditLog.objects.filter(action=AuditLog.Action.ORDER_PROCESS).exists()


# ---------- webhook Biteship & riwayat ----------


def _hook(payload):
    return APIClient().post(
        "/api/v1/pengiriman/webhook/",
        payload,
        format="json",
        headers={"X-Mankota-Webhook": "rahasia-webhook"},
    )


def test_webhook_berulang_tidak_duplikasi_riwayat_dan_selesai_sekali(
    admin, pembeli, varian, biteship_palsu
):
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR)
    _item(p, varian)
    assert (
        _admin_client(admin).post("/api/v1/pesanan/MK-1/pengiriman/").status_code == 200
    )
    picked = {"order_id": "bsid-1", "status": "picked"}
    assert _hook(picked).status_code == 200
    assert _hook(picked).status_code == 200
    assert _hook(picked).status_code == 200
    assert (
        RiwayatStatusPesanan.objects.filter(pesanan=p, status_kirim="picked").count()
        == 1
    )

    biteship_palsu.tracking = {"status": "delivered", "history": []}
    delivered = {"order_id": "bsid-1", "status": "delivered"}
    assert _hook(delivered).status_code == 200
    assert _hook(delivered).status_code == 200
    p.refresh_from_db()
    assert p.status == Pesanan.Status.SELESAI
    selesai = RiwayatStatusPesanan.objects.filter(pesanan=p, status_sesudah="selesai")
    assert selesai.count() == 1
    assert selesai.get().sumber == "biteship"


# ---------- reservasi stok tidak tersentuh oleh proses admin ----------


def test_proses_dan_pengiriman_tidak_mengubah_stok(admin, pembeli, varian):
    from apps.inventory.models import Stock, StockReservation
    from apps.inventory.services import add_stock, reserve

    add_stock(varian.pk, 10, ref_type="test", ref_id="awal", note="awal")
    p = _online(pembeli, "MK-1", status=Pesanan.Status.DIBAYAR)
    reserve(
        [(varian.pk, 2)],
        order_ref=p.nomor,
        expires_at=timezone.now() + timedelta(hours=1),
    )
    stok_awal = Stock.objects.get(variant=varian)
    before = (stok_awal.qty_on_hand, stok_awal.qty_reserved)
    client = _admin_client(admin)
    assert client.post(f"{LIST_URL}{p.nomor}/proses/").status_code == 200
    assert client.post(f"/api/v1/pesanan/{p.nomor}/pengiriman/").status_code == 200
    stok_akhir = Stock.objects.get(variant=varian)
    assert (stok_akhir.qty_on_hand, stok_akhir.qty_reserved) == before
    assert StockReservation.objects.get(order_ref=p.nomor).status == (
        StockReservation.Status.ACTIVE
    )
