"""Ongkir Biteship, pengiriman, Snap token, dan webhook Midtrans (jaringan diganti fungsi palsu)."""

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.inventory.models import Stock, StockMovement, StockReservation
from apps.notifications.models import Notification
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
    settings.MIDTRANS_SIGNATURE_KEY = ""
    settings.MIDTRANS_SIGNATURE_KEY_PREVIOUS = ""
    settings.MIDTRANS_IS_PRODUCTION = False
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


def _headers():
    return {"Idempotency-Key": uuid4().hex}


def _pesan(klien):
    r = klien.post("/api/v1/pesanan/", ALAMAT, format="json", headers=_headers())
    assert r.status_code == 201, r.content
    return r.json()


def _pasang_snap(p):
    """Tandai pesanan pernah membuat Snap token (punya jejak transaksi Midtrans)."""
    Pesanan.objects.filter(nomor=p["nomor"]).update(snap_token="snap-token-abc")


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


def _terpesan(sku):
    return Stock.objects.get(variant__sku=sku).qty_reserved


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


def test_ganti_kode_pos_dengan_kurir_baru_sekaligus_tidak_dibuang(klien):
    klien.put("/api/v1/keranjang/tujuan/", {"kode_pos": "10110"}, format="json")
    r = klien.put("/api/v1/keranjang/tujuan/", TUJUAN, format="json").json()
    assert r["tujuan"]["kode_pos"] == "57126" and r["tujuan"]["kurir_kode"] == "jne"
    assert r["ringkasan"]["status_ongkir"] == "ok"
    assert r["ringkasan"]["ongkir"] == 10000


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
        headers=_headers(),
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
        headers=_headers(),
    )
    assert r.status_code == 400 and "kurir" in r.json()
    assert _stok("KM-001-ID-L") == awal and Pesanan.objects.count() == 0


def test_checkout_biteship_mati_502_tanpa_mengurangi_stok(klien, biteship_palsu):
    awal = _stok("KM-001-ID-L")
    biteship_palsu.gagal = biteship.PengirimanError()
    r = klien.post("/api/v1/pesanan/", ALAMAT, format="json", headers=_headers())
    assert r.status_code == 502
    assert _stok("KM-001-ID-L") == awal and Pesanan.objects.count() == 0


def test_checkout_mengabaikan_ongkir_dari_klien(klien):
    p = klien.post(
        "/api/v1/pesanan/",
        {**ALAMAT, "ongkir": 1, "total": 1},
        format="json",
        headers=_headers(),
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
    kasir = _staf()
    biteship_palsu.gagal = biteship.PengirimanError()
    assert kasir.post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 502
    o = Pesanan.objects.get(nomor=p["nomor"])
    # Hasil ambigu (timeout/5xx): penanda dipertahankan dan retry tidak memanggil Biteship lagi.
    assert o.status == "dibayar"
    assert o.biteship_order_id == services.PENANDA_PENGIRIMAN
    assert kasir.post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 400
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1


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
    assert _hook(klien, {"order_id": "bsid-1"}, secret="salah").status_code == 403


def test_webhook_pengiriman_body_kosong_200_untuk_uji_registrasi(klien):
    assert _hook(klien, {}).status_code == 200
    # Ping uji registrasi tanpa header secret tetap 200 dan tidak mengubah data.
    assert (
        APIClient().post("/api/v1/pengiriman/webhook/", {}, format="json").status_code
        == 200
    )


def test_webhook_pengiriman_tanpa_secret_terkonfigurasi_menolak_semua(klien, settings):
    settings.BITESHIP_WEBHOOK_SECRET = ""
    assert _hook(klien, {"order_id": "bsid-1"}, secret="").status_code == 403
    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "delivered"}).status_code == 403
    )


def test_webhook_delivered_dicek_ulang_lalu_selesai(klien, biteship_palsu):
    p = _dibayar(klien)
    _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    payload = {
        "order_id": "bsid-1",
        "status": "delivered",
        "courier_waybill_id": "RESI999",
    }

    # Payload mengaku delivered tapi Biteship bilang belum: status_kirim tidak boleh "delivered".
    biteship_palsu.tracking = {"status": "dropping_off", "history": []}
    assert _hook(klien, payload).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert (
        o.status == "dikirim" and o.status_kirim != "delivered" and o.resi == "RESI999"
    )

    biteship_palsu.tracking = {"status": "delivered", "history": []}
    assert _hook(klien, payload).status_code == 200
    riwayat_awal = Pesanan.objects.get(nomor=p["nomor"]).riwayat.count()
    assert _hook(klien, payload).status_code == 200  # idempoten
    o.refresh_from_db()
    assert o.status == "selesai" and o.status_kirim == "delivered"
    assert o.riwayat.count() == riwayat_awal


def test_webhook_delivered_tanpa_tracking_id_tidak_menutup_pesanan(klien):
    p = _dibayar(klien)
    _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    Pesanan.objects.filter(nomor=p["nomor"]).update(biteship_tracking_id="")
    payload = {"order_id": "bsid-1", "status": "delivered"}
    assert _hook(klien, payload).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dikirim" and o.status_kirim != "delivered"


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


def test_snap_tidak_membocorkan_server_atau_signature_key(klien, gateway, settings):
    settings.MIDTRANS_SIGNATURE_KEY = "sig-rahasia-baru"
    settings.MIDTRANS_SIGNATURE_KEY_PREVIOUS = "sig-rahasia-lama"
    p = _pesan(klien)
    r = klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/")
    assert r.status_code == 200
    body = r.content.decode()
    for rahasia in (
        KUNCI,
        "sig-rahasia-baru",
        "sig-rahasia-lama",
    ):
        assert rahasia not in body
    assert set(r.json()) == {"snap_token", "client_key", "snap_js_url"}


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


def test_webhook_tanpa_server_key_ditolak_403_bukan_502(klien, gateway, settings):
    p = _pesan(klien)
    gateway.status = _status(p)
    notif = _notif(p)
    settings.MIDTRANS_SERVER_KEY = ""
    r = APIClient().post("/api/v1/pembayaran/webhook/", notif, format="json")
    assert r.status_code == 403
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_webhook_dan_snap_tolak_kunci_tidak_sesuai_mode(klien, gateway, settings):
    p = _pesan(klien)
    gateway.status = _status(p)
    notif = _notif(p)
    settings.MIDTRANS_IS_PRODUCTION = True  # kunci masih SB- (sandbox)
    assert (
        APIClient()
        .post("/api/v1/pembayaran/webhook/", notif, format="json")
        .status_code
        == 403
    )
    assert klien.post(f"/api/v1/pembayaran/{p['nomor']}/snap/").status_code == 502
    assert not [c for c in gateway.calls if c[0] == "POST"]


def test_webhook_signature_key_terpisah_diterima_dan_cek_status_resmi(
    klien, gateway, settings
):
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    p = _pesan(klien)
    gateway.status = _status(p)
    r = APIClient().post(
        "/api/v1/pembayaran/webhook/",
        _notif(p, kunci="sig-baru-rahasia"),
        format="json",
    )
    assert r.status_code == 200
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"
    assert any(c[0] == "GET" and p["nomor"] in c[1] for c in gateway.calls)


def test_webhook_signature_previous_key_diterima_selama_rotasi(
    klien, gateway, settings
):
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    settings.MIDTRANS_SIGNATURE_KEY_PREVIOUS = "sig-lama-rahasia"
    p = _pesan(klien)
    gateway.status = _status(p)
    r = APIClient().post(
        "/api/v1/pembayaran/webhook/",
        _notif(p, kunci="sig-lama-rahasia"),
        format="json",
    )
    assert r.status_code == 200
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_webhook_signature_tidak_valid_tidak_cek_status(klien, gateway, settings):
    settings.MIDTRANS_SIGNATURE_KEY = "sig-baru-rahasia"
    p = _pesan(klien)
    gateway.status = _status(p)
    for kunci in ("salah", "SB-Mid-client-test", KUNCI):
        r = APIClient().post(
            "/api/v1/pembayaran/webhook/", _notif(p, kunci=kunci), format="json"
        )
        assert r.status_code == 403
    assert gateway.calls == []
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_webhook_status_api_gagal_tidak_menandai_lunas(klien, gateway, monkeypatch):
    p = _pesan(klien)
    gateway.status = _status(p)

    def timeout(_nomor):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "status_transaksi", timeout)
    r = APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert r.status_code == 502
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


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
    # Reservasi dikonsumsi tepat sekali dan tidak ada retur.
    assert _terpesan("KM-001-ID-L") == 0
    assert StockMovement.objects.filter(
        ref_id=p["nomor"], type=StockMovement.Type.ONLINE_OUT
    ).count() == len(p["item"])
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


def test_webhook_order_id_status_resmi_tidak_cocok_ditolak(klien, gateway):
    p = _pesan(klien)
    gateway.status = {**_status(p), "order_id": "MK-LAIN-00000"}
    r = APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert r.status_code == 400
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


def test_webhook_expire_melepas_reservasi_sekali(klien, gateway):
    awal = {s: _stok(s) for s in ("KM-001-ID-L", "BS-001-SG-M")}
    p = _pesan(klien)
    assert _stok("KM-001-ID-L") == awal["KM-001-ID-L"]
    assert _terpesan("KM-001-ID-L") == 1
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
    assert {s: _terpesan(s) for s in awal} == dict.fromkeys(awal, 0)
    assert (
        StockReservation.objects.filter(
            order_ref=p["nomor"], status=StockReservation.Status.RELEASED
        ).count()
        == 2
    )  # 2 varian, sekali
    assert (
        StockMovement.objects.filter(ref_id=p["nomor"], type="RETURN_IN").count() == 0
    )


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
    User.objects.create_user(
        email="admin-refund@mankota.test",
        password="rahasia-kuat-1",
        role=User.Role.ADMIN,
        is_active=True,
    )
    p = _pesan(klien)
    gateway.status = _status(p, "expire")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p, "expire"), format="json")
    gateway.status = _status(p, "settlement")
    for _ in range(2):
        assert (
            APIClient()
            .post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
            .status_code
            == 200
        )
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibatalkan"
    assert o.perlu_refund is True
    assert o.id_transaksi == "trx-1"
    assert o.riwayat.filter(catatan__contains="refund manual").count() == 1
    notif_refund = Notification.objects.filter(
        kind=Notification.Kind.MANUAL_REFUND, key=f"order-refund-{p['nomor']}"
    )
    assert notif_refund.exists()
    assert (
        notif_refund.filter(user__role=User.Role.ADMIN).count() == notif_refund.count()
    )
    # Stok sudah dilepas saat expire dan tidak dikonsumsi lagi saat pembayaran terlambat.
    assert _terpesan("KM-001-ID-L") == 0


def test_pembayaran_terlambat_setelah_kedaluwarsa_job_ditandai_refund(klien, gateway):
    stok_awal = _stok("KM-001-ID-L")
    p = _pesan(klien)
    gateway.status = None  # belum ada transaksi di Midtrans
    Pesanan.objects.filter(nomor=p["nomor"]).update(
        batas_bayar=timezone.now() - timedelta(minutes=1)
    )
    hasil = services.kedaluwarsakan_pesanan()
    assert hasil["dibatalkan"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"

    gateway.status = _status(p, "settlement")
    assert (
        APIClient()
        .post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
        .status_code
        == 200
    )
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibatalkan" and o.perlu_refund is True
    assert _terpesan("KM-001-ID-L") == 0
    assert _stok("KM-001-ID-L") == stok_awal  # stok tidak dikonsumsi dua kali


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
    pesanan, _ = services.buat_pesanan(user, ALAMAT, idempotency_key="konkurensi-1")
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
    assert _terpesan("KM-001-ID-L") == 0
    assert (
        StockReservation.objects.filter(
            order_ref=pesanan.nomor, status=StockReservation.Status.RELEASED
        ).count()
        == 2
    )
    assert (
        StockMovement.objects.filter(ref_id=pesanan.nomor, type="RETURN_IN").count()
        == 0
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
    # Stok masih tertahan reservasi, belum dikonsumsi.
    assert _stok("KM-001-ID-L") == awal and _terpesan("KM-001-ID-L") == 1
    # Pelanggan mencoba lagi dan berhasil; reservasi dikonsumsi.
    gateway.status = _status(p, "settlement")
    APIClient().post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"
    assert _stok("KM-001-ID-L") == awal - 1 and _terpesan("KM-001-ID-L") == 0


def test_kedaluwarsa_membatalkan_pesanan_tanpa_transaksi_dan_mengembalikan_stok(
    klien, gateway
):
    awal = {s: _stok(s) for s in ("KM-001-ID-L", "BS-001-SG-M")}
    p = _pesan(klien)
    _lewat_batas(p)
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
    assert gateway.calls == []  # tanpa Snap token tidak perlu memanggil Midtrans
    assert {s: _stok(s) for s in awal} == awal
    assert {s: _terpesan(s) for s in awal} == dict.fromkeys(awal, 0)
    # Putaran kedua tidak melepas reservasi lagi.
    assert services.kedaluwarsakan_pesanan() == {
        "dibatalkan": 0,
        "dibayar": 0,
        "ditunda": 0,
        "dilewati": 0,
    }
    assert {s: _stok(s) for s in awal} == awal
    assert (
        StockReservation.objects.filter(
            order_ref=p["nomor"], status=StockReservation.Status.RELEASED
        ).count()
        == 2
    )


def test_kedaluwarsa_tidak_menyentuh_pesanan_yang_belum_lewat_batas(klien, gateway):
    p = _pesan(klien)
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 0
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_kedaluwarsa_menghormati_pembayaran_menit_terakhir(klien, gateway):
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)
    gateway.status = _status(p, "settlement")
    assert services.kedaluwarsakan_pesanan()["dibayar"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_kedaluwarsa_menunggu_status_final_bila_masih_pending_di_midtrans(
    klien, gateway
):
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)
    gateway.status = _status(p, "pending")
    assert services.kedaluwarsakan_pesanan()["ditunda"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _terpesan("KM-001-ID-L") == 1
    gateway.status = _status(p, "expire")
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1
    assert _terpesan("KM-001-ID-L") == 0


def test_kedaluwarsa_dilewati_bila_midtrans_tak_terjangkau(klien, monkeypatch):
    awal = _stok("KM-001-ID-L")
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)

    def galat(_):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "status_transaksi", galat)
    assert services.kedaluwarsakan_pesanan()["dilewati"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _stok("KM-001-ID-L") == awal and _terpesan("KM-001-ID-L") == 1


def test_kedaluwarsa_tanpa_snap_tetap_lokal_saat_midtrans_tak_terjangkau(
    klien, monkeypatch, settings
):
    settings.MIDTRANS_SERVER_KEY = ""
    settings.MIDTRANS_CLIENT_KEY = ""
    awal = _stok("KM-001-ID-L")
    p = _pesan(klien)
    _lewat_batas(p)

    def galat(_):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "status_transaksi", galat)
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
    assert _stok("KM-001-ID-L") == awal and _terpesan("KM-001-ID-L") == 0
    assert StockReservation.objects.filter(
        order_ref=p["nomor"], status=StockReservation.Status.RELEASED
    ).count() == len(p["item"])
    # Putaran ulang idempoten: reservasi tidak dilepas dua kali.
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 0
    assert StockReservation.objects.filter(
        order_ref=p["nomor"], status=StockReservation.Status.RELEASED
    ).count() == len(p["item"])


def test_kedaluwarsa_snap_tetapi_midtrans_404_tetap_batal_lokal(klien, gateway):
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)
    gateway.status = None  # status_code 404: transaksi belum pernah ada di Midtrans
    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
    assert _terpesan("KM-001-ID-L") == 0


def test_kedaluwarsa_dilewati_bila_nominal_tidak_cocok(klien, gateway):
    p = _pesan(klien)
    _pasang_snap(p)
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


def test_command_dijalankan_dua_kali_tidak_membatalkan_ganda(klien, gateway, capsys):
    p = _pesan(klien)
    _lewat_batas(p)
    call_command("batalkan_pesanan_kedaluwarsa")
    call_command("batalkan_pesanan_kedaluwarsa")
    out = capsys.readouterr().out
    assert out.count("Dibatalkan 1") == 1 and "Dibatalkan 0" in out
    assert StockReservation.objects.filter(
        order_ref=p["nomor"], status=StockReservation.Status.RELEASED
    ).count() == len(p["item"])
    assert _terpesan("KM-001-ID-L") == 0


def test_kedaluwarsa_capture_accept_dianggap_sudah_dibayar(klien, gateway):
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)
    gateway.status = _status(p, "capture", fraud_status="accept")
    assert services.kedaluwarsakan_pesanan()["dibayar"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibayar"


def test_kedaluwarsa_capture_challenge_tidak_membatalkan(klien, gateway):
    p = _pesan(klien)
    _pasang_snap(p)
    _lewat_batas(p)
    gateway.status = _status(p, "capture", fraud_status="challenge")
    assert services.kedaluwarsakan_pesanan()["ditunda"] == 1
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _terpesan("KM-001-ID-L") == 1


@pytest.mark.parametrize(
    "status",
    ["dibayar", "diproses", "dikirim", "selesai", "dibatalkan"],
)
def test_kedaluwarsa_tidak_menyentuh_pesanan_di_luar_menunggu(klien, gateway, status):
    p = _pesan(klien)
    _lewat_batas(p)
    Pesanan.objects.filter(nomor=p["nomor"]).update(status=status)
    assert services.kedaluwarsakan_pesanan() == {
        "dibatalkan": 0,
        "dibayar": 0,
        "ditunda": 0,
        "dilewati": 0,
    }
    assert Pesanan.objects.get(nomor=p["nomor"]).status == status
    assert _terpesan("KM-001-ID-L") == 1


def test_notifikasi_pembayaran_dan_batal_tidak_ganda(klien, gateway):
    from apps.notifications.models import Notification

    admin = User.objects.create_user(
        email="admin-notif-webhook@mankota.test",
        password="rahasia-kuat-1",
        role=User.Role.ADMIN,
        is_active=True,
    )
    p = _pesan(klien)
    # Pesanan baru -> admin mendapat satu notifikasi.
    assert (
        Notification.objects.filter(
            kind="new_order", key=f"order-new-{p['nomor']}"
        ).count()
        == 1
    )
    assert Notification.objects.filter(user=admin, kind="new_order").count() == 1

    gateway.status = _status(p)
    for _ in range(3):
        assert (
            APIClient()
            .post("/api/v1/pembayaran/webhook/", _notif(p), format="json")
            .status_code
            == 200
        )
    assert (
        Notification.objects.filter(
            kind="payment_success", key=f"order-paid-{p['nomor']}"
        ).count()
        == 2
    )
    assert (
        Notification.objects.filter(
            user=admin, kind="payment_success", key=f"order-paid-{p['nomor']}"
        ).count()
        == 1
    )
    assert all(
        "token" not in n.message.lower()
        for n in Notification.objects.filter(kind="payment_success")
    )


def test_notifikasi_pembatalan_lewat_webhook(klien, gateway):
    from apps.notifications.models import Notification

    User.objects.create_user(
        email="admin-notif-batal@mankota.test",
        password="rahasia-kuat-1",
        role=User.Role.ADMIN,
        is_active=True,
    )
    p = _pesan(klien)
    gateway.status = _status(p, "expire")
    for _ in range(2):
        assert (
            APIClient()
            .post("/api/v1/pembayaran/webhook/", _notif(p, "expire"), format="json")
            .status_code
            == 200
        )
    assert (
        Notification.objects.filter(
            kind="order_cancelled", key=f"order-cancel-{p['nomor']}"
        ).count()
        == 2
    )


# ---------- hardening pengiriman & Midtrans (Tahap 11.6) ----------


def test_pengiriman_sukses_tanpa_tracking_tetap_dicatat(
    klien, biteship_palsu, monkeypatch
):
    p = _dibayar(klien)
    monkeypatch.setattr(
        biteship,
        "_request",
        lambda method, path, payload=None: {
            "success": True,
            "id": "bsid-2",
            "status": "confirmed",
            "courier": {},
        },
    )
    r = _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    assert r.status_code == 200, r.content
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dikirim" and o.biteship_order_id == "bsid-2"
    assert o.biteship_tracking_id == "" and o.resi == ""
    assert o.riwayat.filter(catatan__contains="tracking belum tersedia").exists()


def test_pengiriman_success_false_tanpa_id_penanda_dilepas(
    klien, biteship_palsu, monkeypatch
):
    p = _dibayar(klien)
    monkeypatch.setattr(
        biteship,
        "_request",
        lambda method, path, payload=None: {
            "success": False,
            "error": "Area tidak dilayani",
        },
    )
    r = _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/")
    assert r.status_code == 422
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.biteship_order_id == "" and o.status == "dibayar"


def test_webhook_pengiriman_tidak_bisa_mundur_atau_status_asing(klien):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    assert _hook(klien, {"order_id": "bsid-1", "status": "picked"}).status_code == 200
    riwayat_awal = Pesanan.objects.get(nomor=p["nomor"]).riwayat.count()

    # Status lebih rendah/duplikat dan status tak dikenal diabaikan tanpa riwayat baru.
    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "confirmed"}).status_code == 200
    )
    assert _hook(klien, {"order_id": "bsid-1", "status": "picked"}).status_code == 200
    assert _hook(klien, {"order_id": "bsid-1", "status": "aneh"}).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status_kirim == "picked"
    assert o.riwayat.count() == riwayat_awal


def test_webhook_pengiriman_tracking_id_berbeda_diabaikan(klien):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    r = _hook(
        klien,
        {
            "order_id": "bsid-1",
            "status": "picked",
            "courier_tracking_id": "trk-lain",
        },
    )
    assert r.status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status_kirim == "confirmed" and o.biteship_tracking_id == "trk-1"


def test_webhook_delivered_tidak_dipercaya_bila_tracking_resmi_rusak(
    klien, biteship_palsu
):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    for tracking in (
        {"success": False, "status": "delivered"},
        {"id": "trk-lain", "status": "delivered"},
        {"courier": {"tracking_id": "trk-lain"}, "status": "delivered"},
    ):
        biteship_palsu.tracking = tracking
        r = _hook(klien, {"order_id": "bsid-1", "status": "delivered"})
        assert r.status_code == 502
        o = Pesanan.objects.get(nomor=p["nomor"])
        assert o.status == "dikirim" and o.status_kirim != "delivered"


def test_webhook_pengiriman_ping_kosong_tidak_mengubah_pesanan_terkirim(klien):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    sebelum = Pesanan.objects.values().get(nomor=p["nomor"])
    assert _hook(klien, {}).status_code == 200
    assert (
        APIClient().post("/api/v1/pengiriman/webhook/", {}, format="json").status_code
        == 200
    )
    assert Pesanan.objects.values().get(nomor=p["nomor"]) == sebelum


def test_webhook_midtrans_status_tidak_dikenal_tidak_mengubah_data(klien, gateway):
    p = _pesan(klien)
    gateway.status = _status(p, "status_aneh")
    r = APIClient().post(
        "/api/v1/pembayaran/webhook/", _notif(p, "status_aneh"), format="json"
    )
    assert r.status_code == 400
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "menunggu_pembayaran" and o.status_gateway == ""
    assert o.dibayar_pada is None
    assert _terpesan("KM-001-ID-L") == 1


def test_webhook_midtrans_status_lunas_tidak_mundur(klien, gateway):
    p = _pesan(klien)
    gateway.status = _status(p, "settlement")
    assert (
        APIClient()
        .post("/api/v1/pembayaran/webhook/", _notif(p, "settlement"), format="json")
        .status_code
        == 200
    )
    dibayar_pada = Pesanan.objects.get(nomor=p["nomor"]).dibayar_pada
    gateway.status = _status(p, "pending")
    assert (
        APIClient()
        .post("/api/v1/pembayaran/webhook/", _notif(p, "pending"), format="json")
        .status_code
        == 200
    )
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibayar" and o.dibayar_pada == dibayar_pada
    assert o.status_gateway == "settlement"
    assert _terpesan("KM-001-ID-L") == 0
    assert StockMovement.objects.filter(
        ref_id=p["nomor"], type=StockMovement.Type.ONLINE_OUT
    ).count() == len(p["item"])


def test_webhook_pengiriman_event_lain_diabaikan_dan_status_resmi_dikenal(klien):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    # Event selain order.status/order.waybill_id tidak mengubah status.
    assert (
        _hook(
            klien,
            {
                "order_id": "bsid-1",
                "event": "order.price",
                "status": "picked",
            },
        ).status_code
        == 200
    )
    assert Pesanan.objects.get(nomor=p["nomor"]).status_kirim == "confirmed"

    assert (
        _hook(
            klien,
            {
                "order_id": "bsid-1",
                "event": "order.status",
                "status": "in_transit",
            },
        ).status_code
        == 200
    )
    assert Pesanan.objects.get(nomor=p["nomor"]).status_kirim == "in_transit"
    assert (
        _hook(
            klien,
            {"order_id": "bsid-1", "event": "order.status", "status": "scheduled"},
        ).status_code
        == 200
    )
    assert Pesanan.objects.get(nomor=p["nomor"]).status_kirim == "in_transit"


# ---------- status terminal, status bercabang, idempotensi notifikasi ----------


@pytest.mark.parametrize("terminal", sorted(services.STATUS_KIRIM_BATAL))
def test_webhook_status_terminal_absorbing(klien, biteship_palsu, terminal):
    User.objects.create_user(
        email=f"admin-terminal-{terminal}@mankota.test",
        password="rahasia-kuat-1",
        role=User.Role.ADMIN,
    )
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    nomor = p["nomor"]
    assert _hook(klien, {"order_id": "bsid-1", "status": terminal}).status_code == 200
    o = Pesanan.objects.get(nomor=nomor)
    assert o.status_kirim == terminal and o.status == "dikirim"
    assert o.resi == "RESI123"
    riwayat = o.riwayat.count()
    notif = Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
    panggilan = len(biteship_palsu.calls)

    # Event duplikat, status lebih lama, delivered (tracking pun mengaku delivered),
    # dan status terminal lain semuanya tidak boleh mengubah apa pun.
    biteship_palsu.tracking = {
        "status": "delivered",
        "waybill_id": "RESI123",
        "history": [],
    }
    lain = "returned" if terminal != "returned" else "cancelled"
    for payload in (
        {"order_id": "bsid-1", "status": terminal},
        {"order_id": "bsid-1", "status": terminal, "courier_waybill_id": "RESI-LAIN"},
        {"order_id": "bsid-1", "status": "picked"},
        {"order_id": "bsid-1", "status": "delivered"},
        {"order_id": "bsid-1", "status": lain},
    ):
        assert _hook(klien, payload).status_code == 200

    o.refresh_from_db()
    assert o.status_kirim == terminal and o.status == "dikirim"
    assert o.resi == "RESI123"
    assert o.riwayat.count() == riwayat
    assert (
        Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
        == notif
    )
    assert not Notification.objects.filter(key=f"order-completed-{nomor}").exists()
    assert len(biteship_palsu.calls) == panggilan  # tidak ada cek tracking


@pytest.mark.parametrize(
    "awal,lawan", [("dropping_off", "on_hold"), ("on_hold", "dropping_off")]
)
def test_webhook_status_bercabang_tidak_saling_menimpa(klien, awal, lawan):
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    assert _hook(klien, {"order_id": "bsid-1", "status": awal}).status_code == 200
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status_kirim == awal
    riwayat = o.riwayat.count()

    # Status bercabang tidak saling menggantikan; status lebih lama tetap ditolak.
    assert _hook(klien, {"order_id": "bsid-1", "status": lawan}).status_code == 200
    assert _hook(klien, {"order_id": "bsid-1", "status": "picked"}).status_code == 200
    o.refresh_from_db()
    assert o.status_kirim == awal and o.riwayat.count() == riwayat

    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "return_in_transit"}).status_code
        == 200
    )
    o.refresh_from_db()
    assert o.status_kirim == "return_in_transit"


def test_webhook_pengiriman_notifikasi_idempoten_per_status_dan_admin(
    klien, biteship_palsu
):
    admins = [
        User.objects.create_user(
            email=f"admin-kirim-{i}@mankota.test",
            password="rahasia-kuat-1",
            role=User.Role.ADMIN,
        )
        for i in range(2)
    ]
    p = _dibayar(klien)
    assert _staf().post(f"/api/v1/pesanan/{p['nomor']}/pengiriman/").status_code == 200
    nomor = p["nomor"]

    def jumlah(status):
        return Notification.objects.filter(key=f"order-ship-{nomor}-{status}").count()

    def riwayat(status):
        return (
            Pesanan.objects.get(nomor=nomor).riwayat.filter(status_kirim=status).count()
        )

    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "allocated"}).status_code == 200
    )
    assert jumlah("allocated") == len(admins) == 2
    assert riwayat("allocated") == 1
    assert (
        Notification.objects.filter(
            key=f"order-ship-{nomor}-allocated", user__in=admins
        ).count()
        == 2
    )

    for _ in range(4):
        assert (
            _hook(klien, {"order_id": "bsid-1", "status": "allocated"}).status_code
            == 200
        )
    assert jumlah("allocated") == 2 and riwayat("allocated") == 1

    total = Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
    assert _hook(klien, {"order_id": "bsid-1", "status": "picked"}).status_code == 200
    assert jumlah("picked") == 2 and riwayat("picked") == 1
    assert (
        Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
        == total + 2
    )

    # Event lebih lama setelah status terbaru tidak membuat riwayat/notifikasi.
    riwayat_sebelum = Pesanan.objects.get(nomor=nomor).riwayat.count()
    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "confirmed"}).status_code == 200
    )
    assert Pesanan.objects.get(nomor=nomor).riwayat.count() == riwayat_sebelum
    assert (
        Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
        == total + 2
    )

    assert (
        _hook(klien, {"order_id": "bsid-1", "status": "cancelled"}).status_code == 200
    )
    assert jumlah("cancelled") == 2 and riwayat("cancelled") == 1
    total_terminal = Notification.objects.filter(
        key__startswith=f"order-ship-{nomor}-"
    ).count()
    for _ in range(3):
        assert (
            _hook(klien, {"order_id": "bsid-1", "status": "cancelled"}).status_code
            == 200
        )
    assert jumlah("cancelled") == 2 and riwayat("cancelled") == 1
    assert (
        Notification.objects.filter(key__startswith=f"order-ship-{nomor}-").count()
        == total_terminal
    )
