"""Ongkir Biteship, pengiriman, Snap token, dan webhook Midtrans (jaringan diganti fungsi palsu)."""

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import close_old_connections, connection
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.inventory.models import Stock, StockMovement
from apps.orders import biteship, midtrans, services
from apps.orders.models import Pesanan

KUNCI = "SB-Mid-server-test"
ALAMAT = {
    "nama_lengkap": "Rina Wulandari",
    "whatsapp": "0812 8690 1234",
    "email": "rina@email.com",
    "alamat": "Jl. Slamet Riyadi No. 18",
    "provinsi": "Jawa Tengah",
    "kota": "Kota Surakarta",
    "kecamatan": "Laweyan",
    "kode_pos": "57148",
    "kurir_kode": "jne",
    "layanan_kode": "reg",
}


@pytest.fixture(autouse=True)
def _kunci(settings):
    settings.MIDTRANS_SERVER_KEY = KUNCI
    settings.MIDTRANS_CLIENT_KEY = "SB-Mid-client-test"
    cache.clear()


@pytest.fixture
def klien(db):
    call_command("seed_demo")
    c = APIClient()
    r = c.post(
        "/api/v1/auth/masuk/",
        {"email": "rina.wulandari@email.com", "password": "mankota123"},
        format="json",
    )
    assert r.status_code == 200, r.content
    return c


@pytest.fixture
def gateway(monkeypatch):
    """Midtrans palsu: mencatat panggilan dan mengembalikan status yang bisa diatur."""

    class G:
        calls: list = []
        status: dict | None = None  # None = transaksi belum ada

    def request(method, url, payload=None):
        G.calls.append((method, url, payload))
        if method == "POST":
            return {"token": "snap-token-abc", "redirect_url": "https://x"}
        return G.status if G.status is not None else {"status_code": "404"}

    G.calls = []
    G.status = None
    monkeypatch.setattr(midtrans, "_request", request)
    return G


def _pesan(klien):
    r = klien.post("/api/v1/pesanan/", ALAMAT, format="json")
    assert r.status_code == 201, r.content
    return r.json()


def _status(p, ts="settlement", **extra):
    return {
        "order_id": p["nomor"],
        "status_code": "200",
        "gross_amount": f"{p['total']}.00",
        "transaction_status": ts,
        "transaction_id": "trx-1",
        "payment_type": "bank_transfer",
        "va_numbers": [{"bank": "bca", "va_number": "39812345678"}],
        "fraud_status": "accept",
        **extra,
    }


def _notif(p, ts="settlement", kunci=KUNCI):
    n = _status(p, ts)
    raw = n["order_id"] + n["status_code"] + n["gross_amount"] + kunci
    n["signature_key"] = hashlib.sha512(raw.encode()).hexdigest()
    return n


def _stok(sku):
    return Stock.objects.get(variant__sku=sku).qty_on_hand


# ---------- ongkir (Biteship) ----------

TUJUAN = {"kode_pos": "57126", "kurir_kode": "jne", "layanan_kode": "reg"}


def test_ringkasan_ongkir_dari_biteship_dan_status_tujuan(klien):
    k = klien.get("/api/v1/keranjang/").json()
    assert k["ringkasan"]["status_ongkir"] == "belum_dipilih"

    r = klien.put("/api/v1/keranjang/tujuan/", TUJUAN, format="json").json()
    assert r["ringkasan"]["status_ongkir"] == "ok"
    assert (
        r["ringkasan"]["ongkir"] == 10000 and r["ringkasan"]["kurir"] == "JNE Reguler"
    )
    assert r["ringkasan"]["estimasi_kirim"] == "1 - 2 days"

    r = klien.put(
        "/api/v1/keranjang/tujuan/",
        {**TUJUAN, "kurir_kode": "jnt", "layanan_kode": "ez"},
        format="json",
    ).json()
    assert r["ringkasan"]["ongkir"] == 20000

    # Ganti kode pos = pilihan kurir lama dibuang.
    r = klien.put(
        "/api/v1/keranjang/tujuan/", {"kode_pos": "10110"}, format="json"
    ).json()
    assert (
        r["tujuan"]["kurir_kode"] == ""
        and r["ringkasan"]["status_ongkir"] == "belum_dipilih"
    )


def test_opsi_ongkir_mengirim_berat_per_produk(klien, biteship_palsu):
    r = klien.get("/api/v1/ongkir/opsi/?kode_pos=57126")
    assert r.status_code == 200
    assert {o["kurir_kode"] for o in r.json()} == {"jne", "jnt"}
    _, path, payload = biteship_palsu.calls[-1]
    assert path == "/rates/couriers" and payload["destination_postal_code"] == 57126
    assert all(i["weight"] == 500 for i in payload["items"])  # default berat_gram


def test_opsi_ongkir_kode_pos_tidak_valid_ditolak(klien):
    assert klien.get("/api/v1/ongkir/opsi/?kode_pos=12").status_code == 400


def test_biteship_mati_ringkasan_tidak_error_tapi_ongkir_tidak_tersedia(
    klien, biteship_palsu
):
    klien.put("/api/v1/keranjang/tujuan/", TUJUAN, format="json")
    biteship_palsu.gagal = biteship.PengirimanError()
    cache.clear()
    r = klien.get("/api/v1/keranjang/")
    assert r.status_code == 200
    assert r.json()["ringkasan"]["status_ongkir"] == "tidak_tersedia"


def test_checkout_menghitung_ulang_ongkir_dari_biteship(klien):
    p = klien.post(
        "/api/v1/pesanan/",
        {**ALAMAT, "kurir_kode": "jnt", "layanan_kode": "ez"},
        format="json",
    ).json()
    assert p["ongkir"] == 20000 and p["kurir"] == "J&T Express EZ"
    # Subtotal 790rb >= 750rb => gratis ongkir; total tidak memasukkan ongkir.
    assert p["promo_ongkir"] == 20000 and p["total"] == p["subtotal"]


def test_checkout_layanan_tidak_tersedia_ditolak_tanpa_mengurangi_stok(klien):
    awal = _stok("KM-001-ID-L")
    r = klien.post(
        "/api/v1/pesanan/",
        {**ALAMAT, "kurir_kode": "sicepat", "layanan_kode": "halu"},
        format="json",
    )
    assert r.status_code == 400 and "kurir" in r.json()
    assert _stok("KM-001-ID-L") == awal and Pesanan.objects.count() == 0


def test_checkout_biteship_mati_502_tanpa_mengurangi_stok(klien, biteship_palsu):
    awal = _stok("KM-001-ID-L")
    biteship_palsu.gagal = biteship.PengirimanError()
    r = klien.post("/api/v1/pesanan/", ALAMAT, format="json")
    assert r.status_code == 502
    assert _stok("KM-001-ID-L") == awal and Pesanan.objects.count() == 0


def test_checkout_mengabaikan_ongkir_dari_klien(klien):
    p = klien.post(
        "/api/v1/pesanan/", {**ALAMAT, "ongkir": 1, "total": 1}, format="json"
    ).json()
    assert p["ongkir"] == 10000 and p["total"] != 1


# ---------- pengiriman: resi otomatis, lacak, webhook ----------


def _staf(role="kasir"):
    u = User.objects.create_user(
        email=f"{role}@mankota.test", password="rahasia-kuat-1", role=role
    )
    c = APIClient()
    assert (
        c.post(
            "/api/v1/auth/masuk/",
            {"email": u.email, "password": "rahasia-kuat-1"},
            format="json",
        ).status_code
        == 200
    )
    return c


def _dibayar(klien):
    p = _pesan(klien)
    Pesanan.objects.filter(nomor=p["nomor"]).update(status="dibayar")
    return p


def test_kasir_buat_pengiriman_resi_terisi_otomatis(klien, biteship_palsu):
    p = _dibayar(klien)
    r = _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    assert r.status_code == 200, r.content
    j = r.json()
    assert j["status"] == "dikirim" and j["resi"] == "RESI123"
    assert j["link_lacak"] == "https://biteship.com/trk-1"
    _, _, payload = next(c for c in biteship_palsu.calls if c[1] == "/orders")
    assert payload["courier_company"] == "jne" and payload["courier_type"] == "reg"
    assert payload["reference_id"] == p["nomor"]
    assert payload["items"][0]["weight"] == 500


def test_pengiriman_dua_kali_ditolak_dan_tidak_membuat_resi_ganda(
    klien, biteship_palsu
):
    p = _dibayar(klien)
    kasir = _staf()
    assert kasir.post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    assert kasir.post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 400
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1


def test_pengiriman_pesanan_belum_dibayar_ditolak(klien, biteship_palsu):
    p = _pesan(klien)
    r = _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    assert r.status_code == 400
    assert not [c for c in biteship_palsu.calls if c[1] == "/orders"]


def test_pengiriman_biteship_gagal_pesanan_tetap_dibayar(klien, biteship_palsu):
    p = _dibayar(klien)
    biteship_palsu.gagal = biteship.PengirimanError()
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 502
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibayar" and o.biteship_order_id == ""


def test_pengiriman_hanya_kasir_atau_admin(klien):
    p = _dibayar(klien)
    assert klien.post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 403
    assert APIClient().post(
        f"/api/v1/pesanan/{p['nomor']}/pengiriman/"
    ).status_code in (401, 403)


def test_lacak_milik_sendiri(klien, biteship_palsu):
    p = _dibayar(klien)
    _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    biteship_palsu.tracking = {
        "status": "dropping_off",
        "waybill_id": "RESI123",
        "history": [
            {
                "updated_at": "2026-12-01T10:00:00+07:00",
                "status": "picked",
                "note": "Dijemput",
            }
        ],
    }
    r = klien.get(f"/api/v1/pesanan/{p['nomor']}/lacak/").json()
    assert r["resi"] == "RESI123" and r["status"] == "dropping_off"
    assert r["riwayat"][0]["keterangan"] == "Dijemput"


def _hook(klien_, payload, secret="rahasia-webhook"):
    return APIClient().post(
        "/api/v1/pengiriman/webhook/",
        payload,
        format="json",
        headers={"X-Mankota-Webhook": secret},
    )


def test_webhook_pengiriman_secret_salah_ditolak(klien):
    assert _hook(klien, {}, secret="salah").status_code == 403


def test_webhook_pengiriman_body_kosong_200_untuk_uji_registrasi(klien):
    assert _hook(klien, {}).status_code == 200


def test_webhook_pengiriman_tanpa_secret_terkonfigurasi_menolak_semua(klien, settings):
    settings.BITESHIP_WEBHOOK_SECRET = ""
    assert _hook(klien, {}, secret="").status_code == 403


def test_webhook_delivered_dicek_ulang_lalu_selesai(klien, biteship_palsu):
    p = _dibayar(klien)
    _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    payload = {
        "order_id": "bsid-1",
        "status": "delivered",
        "courier_waybill_id": "RESI999",
    }

    # Payload mengaku delivered tapi Biteship bilang belum: tidak boleh selesai.
    biteship_palsu.tracking = {"status": "dropping_off", "history": []}
    assert _hook(klien, payload).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dikirim" and o.resi == "RESI999"

    biteship_palsu.tracking = {"status": "delivered", "history": []}
    assert _hook(klien, payload).status_code == 200
    assert _hook(klien, payload).status_code == 200  # idempoten
    o.refresh_from_db()
    assert o.status == "selesai" and o.status_kirim == "delivered"


def test_webhook_status_perantara_hanya_dicatat(klien):
    p = _dibayar(klien)
    _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    assert _hook(klien, {"order_id": "bsid-1", "status": "picked"}).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dikirim" and o.status_kirim == "picked"


def test_webhook_order_tak_dikenal_200(klien):
    assert (
        _hook(klien, {"order_id": "tidak-ada", "status": "delivered"}).status_code
        == 200
    )


# ---------- snap ----------


def test_snap_token_dibuat_sekali_dan_rincian_sama_dengan_total(klien, gateway):
    p = _pesan(klien)
    r1 = klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/")
    r2 = klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/")
    assert (
        r1.status_code == 200
        and r1.json()["snap_token"] == "snap-token-abc" == r2.json()["snap_token"]
    )
    assert (
        r1.json()["client_key"] == "SB-Mid-client-test"
        and "snap.js" in r1.json()["snap_js_url"]
    )
    posts = [c for c in gateway.calls if c[0] == "POST"]
    assert len(posts) == 1  # idempoten: tidak membuat token ganda
    payload = posts[0][2]
    assert payload["transaction_details"] == {
        "order_id": p["nomor"],
        "gross_amount": p["total"],
    }
    assert (
        sum(i["price"] * i["quantity"] for i in payload["item_details"]) == p["total"]
    )
    assert KUNCI not in str(payload) and "server" not in r1.content.decode().lower()


def test_snap_pesanan_orang_lain_atau_sudah_dibayar_ditolak(klien, gateway):
    p = _pesan(klien)
    lain = APIClient()
    lain.post(
        "/api/v1/auth/daftar/",
        {"email": "lain@email.com", "password": "rahasia-kuat-1", "nama_lengkap": "L"},
        format="json",
    )
    assert lain.post(f"/api/v1/pembayaran/{p['nomor']}/snap/").status_code == 404
    Pesanan.objects.filter(nomor=p["nomor"]).update(status="dibayar")
    assert klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/").status_code == 400
    assert not [c for c in gateway.calls if c[0] == "POST"]


def test_snap_tanpa_kunci_server_gagal_502(klien, settings):
    settings.MIDTRANS_SERVER_KEY = ""
    p = _pesan(klien)
    assert klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/").status_code == 502


# ---------- webhook ----------


def test_webhook_signature_salah_ditolak(klien, gateway):
    p = _pesan(klien)
    gateway.status = _status(p)
    r = APIClient().post(
        "/api/v1/pembayaran/webhook/", _notif(p, kunci="kunci-salah"), format="json"
    )
    assert r.status_code == 403
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert (
        APIClient().post("/api/v1/pembayaran/webhook/", {}, format="json").status_code
        == 403
    )


def test_webhook_settlement_menandai_dibayar_idempoten(klien, gateway):
    p = _pesan(klien)
    gateway.status = _status(p)
    anon = APIClient(enforce_csrf_checks=True)  # webhook tidak boleh butuh CSRF
    for _ in range(3):
        assert (
            anon.post(
                "/api/v1/pembayaran/webhook/", _notif(p), format="json"
            ).status_code
            == 200
        )
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert (
        o.status == "dibayar" and o.dibayar_pada and o.metode_bayar == "transfer_bank"
    )
    assert o.nomor_va == "39812345678" and o.bank == "bca" and o.id_transaksi == "trx-1"
    # Stok tidak berubah lagi (sudah dikurangi saat pesanan dibuat) dan tidak ada retur.
    assert not StockMovement.objects.filter(
        ref_id=p["nomor"], type="RETURN_IN"
    ).exists()


def test_webhook_memakai_status_resmi_bukan_payload(klien, gateway):
    # Penyerang tahu signature (mis. replay notifikasi pending) tetapi Midtrans bilang pending.
    p = _pesan(klien)
    gateway.status = _status(p, "pending")
    APIClient().post(
        "/api/v1/pembayaran/webhook/", _notif(p, "settlement"), format="json"
    )
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_webhook_nominal_tidak_cocok_tidak_menandai_dibayar(klien, gateway):
    p = _pesan(klien)
    gateway.status = {**_status(p), "gross_amount": "1000.00"}
    r = APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert r.status_code == 400
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_webhook_capture_challenge_belum_dibayar(klien, gateway):
    p = _pesan(klien)
    gateway.status = _status(p, "capture", fraud_status="challenge")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p, "capture"), format="json")
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    gateway.status = _status(p, "capture", fraud_status="accept")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p, "capture"), format="json")
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_webhook_expire_membatalkan_dan_mengembalikan_stok_sekali(klien, gateway):
    awal = {s: _stok(s) for s in ("KM-001-ID-L", "BS-001-SG-M")}
    p = _pesan(klien)
    assert _stok("KM-001-ID-L") == awal["KM-001-ID-L"] - 1
    gateway.status = _status(p, "expire")
    for _ in range(2):
        assert (
            APIClient()
            .post("/api/v1/pembayaran/webhook/", _notif(p, "expire"), format="json")
            .status_code
            == 200
        )
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibatalkan" and o.status_gateway == "expire"
    assert {s: _stok(s) for s in awal} == awal
    assert (
        StockMovement.objects.filter(ref_id=p["nomor"], type="RETURN_IN").count() == 2
    )  # 2 varian, sekali


def test_webhook_pesanan_tak_dikenal_200(klien, gateway):
    n = {
        "order_id": "MK-TIDAK-ADA",
        "status_code": "200",
        "gross_amount": "1.00",
        "transaction_status": "settlement",
    }
    n["signature_key"] = hashlib.sha512(
        (n["order_id"] + "200" + "1.00" + KUNCI).encode()
    ).hexdigest()
    assert (
        APIClient().post("/api/v1/pembayaran/webhook/", n, format="json").status_code
        == 200
    )


def test_pembayaran_terlambat_untuk_pesanan_batal_tidak_membangkitkan_pesanan(
    klien, gateway
):
    p = _pesan(klien)
    gateway.status = _status(p, "expire")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p, "expire"), format="json")
    gateway.status = _status(p, "settlement")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"


# ---------- sinkron ----------


def test_sinkron_mengambil_status_dari_midtrans(klien, gateway):
    p = _pesan(klien)
    r = klien.post(f"/api/v1/pembayaran/{p['nomor']}/sinkron/")
    assert (
        r.status_code == 200 and r.json()["status"] == "menunggu_pembayaran"
    )  # belum ada transaksi
    gateway.status = _status(p)
    r = klien.post(f"/api/v1/pembayaran/{p['nomor']}/sinkron/").json()
    assert r["status"] == "dibayar" and r["bisa_dibayar"] is False


def test_pesanan_kadaluarsa_tidak_bisa_dibayar(klien, gateway):
    from datetime import timedelta

    from django.utils import timezone

    p = _pesan(klien)
    Pesanan.objects.filter(nomor=p["nomor"]).update(
        batas_bayar=timezone.now() - timedelta(minutes=1)
    )
    assert klien.get(f"/api/v1/pesanan/{p['nomor']}/").json()["bisa_dibayar"] is False
    assert klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/").status_code == 400


# ---------- konkurensi ----------


@pytest.mark.django_db(transaction=True)
def test_webhook_expire_bersamaan_mengembalikan_stok_sekali(seeded_tx, gateway):
    if connection.vendor != "postgresql":
        pytest.skip("Tes stok wajib PostgreSQL")
    user = User.objects.get(email="rina.wulandari@email.com")
    awal = _stok("KM-001-ID-L")
    pesanan = services.buat_pesanan(user, ALAMAT)
    data = {
        "gross_amount": f"{pesanan.total}.00",
        "transaction_status": "expire",
    }
    barrier = threading.Barrier(4)

    def kirim(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            services.terapkan_status_gateway(pesanan.nomor, data)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(kirim, range(4)))

    assert _stok("KM-001-ID-L") == awal
    assert (
        StockMovement.objects.filter(ref_id=pesanan.nomor, type="RETURN_IN").count()
        == 2
    )
    assert Pesanan.objects.get(pk=pesanan.pk).status == "dibatalkan"


@pytest.fixture
def seeded_tx(transactional_db):
    call_command("seed_demo")


# ---------- deny & kedaluwarsa ----------


def _lewat_batas(p):
    from datetime import timedelta

    from django.utils import timezone

    Pesanan.objects.filter(nomor=p["nomor"]).update(
        batas_bayar=timezone.now() - timedelta(minutes=1)
    )


def test_deny_hanya_dicatat_pesanan_tetap_menunggu(klien, gateway):
    awal = _stok("KM-001-ID-L")
    p = _pesan(klien)
    gateway.status = _status(p, "deny")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p, "deny"), format="json")
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "menunggu_pembayaran" and o.status_gateway == "deny"
    assert _stok("KM-001-ID-L") == awal - 1  # stok belum dikembalikan
    # Pelanggan mencoba lagi dan berhasil.
    gateway.status = _status(p, "settlement")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_kedaluwarsa_membatalkan_pesanan_tanpa_transaksi_dan_mengembalikan_stok(
    klien, gateway
):
    awal = {s: _stok(s) for s in ("KM-001-ID-L", "BS-001-SG-M")}
    p = _pesan(klien)
    _lewat_batas(p)
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
    assert {s: _stok(s) for s in awal} == awal
    # Putaran kedua tidak mengembalikan stok lagi.
    assert services.kedaluwarsakan_pesanan() == {
        "dibatalkan": 0,
        "dibayar": 0,
        "ditunda": 0,
        "dilewati": 0,
    }
    assert {s: _stok(s) for s in awal} == awal
    assert (
        StockMovement.objects.filter(ref_id=p["nomor"], type="RETURN_IN").count() == 2
    )


def test_kedaluwarsa_tidak_menyentuh_pesanan_yang_belum_lewat_batas(klien, gateway):
    p = _pesan(klien)
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 0
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_kedaluwarsa_menghormati_pembayaran_menit_terakhir(klien, gateway):
    p = _pesan(klien)
    _lewat_batas(p)
    gateway.status = _status(p, "settlement")
    assert services.kedaluwarsakan_pesanan()["dibayar"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_kedaluwarsa_menunggu_status_final_bila_masih_pending_di_midtrans(
    klien, gateway
):
    p = _pesan(klien)
    _lewat_batas(p)
    gateway.status = _status(p, "pending")
    assert services.kedaluwarsakan_pesanan()["ditunda"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    gateway.status = _status(p, "expire")
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1


def test_kedaluwarsa_dilewati_bila_midtrans_tak_terjangkau(klien, monkeypatch):
    awal = _stok("KM-001-ID-L")
    p = _pesan(klien)
    _lewat_batas(p)

    def galat(_):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "status_transaksi", galat)
    assert services.kedaluwarsakan_pesanan()["dilewati"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _stok("KM-001-ID-L") == awal - 1


def test_kedaluwarsa_dilewati_bila_nominal_tidak_cocok(klien, gateway):
    p = _pesan(klien)
    _lewat_batas(p)
    gateway.status = _status(p, "expire", gross_amount="1.00")
    assert services.kedaluwarsakan_pesanan()["dilewati"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_command_batalkan_pesanan_kedaluwarsa(klien, gateway, capsys):
    p = _pesan(klien)
    _lewat_batas(p)
    call_command("batalkan_pesanan_kedaluwarsa")
    assert "Dibatalkan 1" in capsys.readouterr().out
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
