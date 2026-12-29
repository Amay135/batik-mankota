"""Pembatalan pesanan oleh pembeli, field ulasan di item pesanan, dan mode loop job kedaluwarsa."""

import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import close_old_connections, connection
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.inventory.models import Stock, StockMovement, StockReservation
from apps.orders import midtrans, services
from apps.orders.models import Pesanan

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
SKU = "KM-001-ID-L"


@pytest.fixture(autouse=True)
def _kunci(settings):
    settings.MIDTRANS_SERVER_KEY = "SB-Mid-server-test"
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
    """Midtrans palsu. `status` None = transaksi belum ada; POST /cancel mengubahnya jadi cancel
    kecuali `cancel_berhasil` dimatikan."""

    class G:
        calls: list = []
        status: dict | None = None
        cancel_berhasil = True

    def request(method, url, payload=None):
        G.calls.append((method, url, payload))
        if method == "POST" and url.endswith("/cancel"):
            if G.cancel_berhasil and G.status is not None:
                G.status = {**G.status, "transaction_status": "cancel"}
            return {"status_code": "200"}
        if method == "POST":
            return {"token": "snap-token-abc", "redirect_url": "https://x"}
        return G.status if G.status is not None else {"status_code": "404"}

    G.calls = []
    G.status = None
    G.cancel_berhasil = True
    monkeypatch.setattr(midtrans, "_request", request)
    return G


def _pesan(klien):
    r = klien.post(
        "/api/v1/pesanan/",
        ALAMAT,
        format="json",
        headers={"Idempotency-Key": uuid4().hex},
    )
    assert r.status_code == 201, r.content
    return r.json()


def _status(p, ts="pending"):
    return {
        "order_id": p["nomor"],
        "status_code": "201",
        "gross_amount": f"{p['total']}.00",
        "transaction_status": ts,
        "transaction_id": "trx-1",
        "payment_type": "bank_transfer",
        "fraud_status": "accept",
    }


def _stok():
    return Stock.objects.get(variant__sku=SKU).qty_on_hand


def _terpesan():
    return Stock.objects.get(variant__sku=SKU).qty_reserved


def _reservasi_terlepas(p):
    return StockReservation.objects.filter(
        order_ref=p["nomor"], status=StockReservation.Status.RELEASED
    ).count()


def _batal(klien, p):
    return klien.post(f"/api/v1/pesanan/{p['nomor']}/batalkan/")


def _movement_balik(p):
    return StockMovement.objects.filter(ref_id=p["nomor"], type="RETURN_IN").count()


def _pasang_snap(p):
    """Tandai pesanan pernah membuat Snap token (punya jejak transaksi Midtrans)."""
    Pesanan.objects.filter(nomor=p["nomor"]).update(snap_token="snap-token-abc")


# ---------- pembatalan ----------


def test_batal_tanpa_transaksi_melepas_reservasi_sekali(klien, gateway):
    awal = _stok()
    p = _pesan(klien)
    assert _stok() == awal and _terpesan() == 1

    r = _batal(klien, p)
    assert r.status_code == 200, r.content
    assert r.json()["status"] == "dibatalkan"
    assert _stok() == awal and _terpesan() == 0
    n = _reservasi_terlepas(p)
    assert n == len(p["item"])
    assert _movement_balik(p) == 0

    # Panggilan kedua ditolak dan tidak melepas reservasi lagi.
    r2 = _batal(klien, p)
    assert r2.status_code == 409
    assert r2.json()["code"] == "PESANAN_TIDAK_BISA_DIBATALKAN"
    assert _stok() == awal and _terpesan() == 0
    assert _reservasi_terlepas(p) == n
    assert gateway.calls == []


def test_batal_tanpa_snap_tetap_lokal_walau_midtrans_tak_terjangkau(
    klien, gateway, monkeypatch, settings
):
    settings.MIDTRANS_SERVER_KEY = ""
    settings.MIDTRANS_CLIENT_KEY = ""
    awal = _stok()
    p = _pesan(klien)

    def mati(*a, **k):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "_request", mati)
    r = _batal(klien, p)
    assert r.status_code == 200, r.content
    assert r.json()["status"] == "dibatalkan"
    assert gateway.calls == []
    assert _stok() == awal and _terpesan() == 0
    assert _reservasi_terlepas(p) == len(p["item"])


def test_batal_transaksi_pending_menutup_transaksi_di_midtrans(klien, gateway):
    awal = _stok()
    p = _pesan(klien)
    _pasang_snap(p)
    gateway.status = _status(p, "pending")

    r = _batal(klien, p)
    assert r.status_code == 200, r.content
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "dibatalkan"
    assert [c for c in gateway.calls if c[0] == "POST" and c[1].endswith("/cancel")]
    assert _stok() == awal and _terpesan() == 0


def test_batal_ditolak_bila_pembayaran_keburu_masuk(klien, gateway):
    awal = _stok()
    p = _pesan(klien)
    _pasang_snap(p)
    gateway.status = _status(p, "settlement")

    r = _batal(klien, p)
    assert r.status_code == 409
    o = Pesanan.objects.get(nomor=p["nomor"])
    assert o.status == "dibayar"  # status resmi Midtrans diterapkan
    assert _stok() == awal - 1
    assert not [c for c in gateway.calls if c[1].endswith("/cancel")]


def test_batal_ditolak_bila_midtrans_menolak_menutup_transaksi(klien, gateway):
    awal = _stok()
    p = _pesan(klien)
    _pasang_snap(p)
    gateway.status = _status(p, "pending")
    gateway.cancel_berhasil = False

    r = _batal(klien, p)
    assert r.status_code == 409
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _stok() == awal and _terpesan() == 1


def test_batal_midtrans_tak_terjangkau_502_tanpa_mengubah_apa_pun(
    klien, gateway, monkeypatch
):
    awal = _stok()
    p = _pesan(klien)
    _pasang_snap(p)

    def mati(*a, **k):
        raise midtrans.GatewayError()

    monkeypatch.setattr(midtrans, "_request", mati)
    r = _batal(klien, p)
    assert r.status_code == 502
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"
    assert _stok() == awal and _terpesan() == 1


def test_batal_duplikat_dengan_snap_melepas_reservasi_sekali(klien, gateway):
    awal = _stok()
    p = _pesan(klien)
    _pasang_snap(p)
    gateway.status = _status(p, "pending")

    assert _batal(klien, p).status_code == 200
    n = _reservasi_terlepas(p)
    assert n == len(p["item"]) and n > 0
    assert _batal(klien, p).status_code == 409
    assert _reservasi_terlepas(p) == n
    assert _stok() == awal and _terpesan() == 0


@pytest.mark.parametrize("status", ["dibayar", "diproses", "dikirim", "selesai"])
def test_batal_pesanan_yang_sudah_lewat_tahap_bayar_ditolak(klien, gateway, status):
    p = _pesan(klien)
    Pesanan.objects.filter(nomor=p["nomor"]).update(status=status)
    awal = _stok()
    assert _batal(klien, p).status_code == 409
    assert _stok() == awal
    assert gateway.calls == []


def test_batal_pesanan_orang_lain_404_dan_tamu_ditolak(klien, gateway):
    p = _pesan(klien)
    lain = APIClient()
    lain.post(
        "/api/v1/auth/daftar/",
        {"email": "lain@email.com", "password": "rahasia-kuat-1", "nama_lengkap": "L"},
        format="json",
    )
    assert _batal(lain, p).status_code == 404
    assert _batal(APIClient(), p).status_code in (401, 403)
    assert Pesanan.objects.get(nomor=p["nomor"]).status == "menunggu_pembayaran"


def test_batal_kasir_tidak_boleh(klien, gateway):
    p = _pesan(klien)
    User.objects.create_user(
        email="kasir@mankota.test", password="rahasia-kuat-1", role="kasir"
    )
    c = APIClient()
    c.post(
        "/api/v1/auth/masuk/",
        {"email": "kasir@mankota.test", "password": "rahasia-kuat-1"},
        format="json",
    )
    assert _batal(c, p).status_code == 403


@pytest.fixture
def seeded_tx(transactional_db):
    call_command("seed_demo")


@pytest.mark.django_db(transaction=True)
def test_batal_bersamaan_mengembalikan_stok_sekali(seeded_tx, gateway):
    if connection.vendor != "postgresql":
        pytest.skip("Tes stok wajib PostgreSQL")
    user = User.objects.get(email="rina.wulandari@email.com")
    awal = _stok()
    pesanan, _ = services.buat_pesanan(user, ALAMAT, idempotency_key="batal-1")
    jumlah_item = pesanan.item.count()
    barrier = threading.Barrier(4)

    def batal(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            services.batalkan_pesanan(Pesanan.objects.get(pk=pesanan.pk))
            return "ok"
        except services.PesananTidakBisaDibatalkan:
            return "ditolak"
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=4) as ex:
        hasil = list(ex.map(batal, range(4)))

    assert hasil.count("ok") == 1 and hasil.count("ditolak") == 3
    assert _stok() == awal
    assert Stock.objects.get(variant__sku=SKU).qty_reserved == 0
    assert (
        StockReservation.objects.filter(
            order_ref=pesanan.nomor, status=StockReservation.Status.RELEASED
        ).count()
        == jumlah_item
    )
    assert (
        StockMovement.objects.filter(ref_id=pesanan.nomor, type="RETURN_IN").count()
        == 0
    )


# ---------- field ulasan pada item pesanan ----------


def test_item_pesanan_membawa_produk_slug_dan_status_diulas(klien, gateway):
    p = _pesan(klien)
    item = p["item"][0]
    assert item["produk_slug"] and item["sudah_diulas"] is False

    Pesanan.objects.filter(nomor=p["nomor"]).update(status="selesai")
    r = klien.post(
        f"/api/v1/katalog/produk/{item['produk_slug']}/ulasan/",
        {"rating": 5, "teks": "Bagus"},
        format="json",
    )
    assert r.status_code == 201, r.content

    detail = klien.get(f"/api/v1/pesanan/{p['nomor']}/").json()
    assert detail["item"][0]["sudah_diulas"] is True
    daftar = klien.get("/api/v1/pesanan/").json()
    assert daftar[0]["item"][0]["sudah_diulas"] is True


# ---------- job terjadwal ----------


def test_command_dilewati_saat_proses_lain_memegang_lock(monkeypatch, capsys, tmp_path):
    import subprocess
    import sys

    from apps.orders.management.commands import batalkan_pesanan_kedaluwarsa as cmd

    path = tmp_path / "job.lock"
    monkeypatch.setattr(cmd, "LOCK_FILE", path)
    penahan = (
        "import os, sys, time\n"
        "f = open(sys.argv[1], 'a+b')\n"
        "if os.name == 'nt':\n"
        "    import msvcrt\n"
        "    f.seek(0)\n"
        "    if f.read(1) == b'':\n"
        "        f.write(b'0'); f.flush()\n"
        "    f.seek(0)\n"
        "    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)\n"
        "else:\n"
        "    import fcntl\n"
        "    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
        "print('locked', flush=True)\n"
        "time.sleep(60)\n"
    )
    proses = subprocess.Popen(
        [sys.executable, "-c", penahan, str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        assert proses.stdout.readline().strip() == "locked"
        dipanggil = []
        monkeypatch.setattr(
            services,
            "kedaluwarsakan_pesanan",
            lambda *a, **k: (
                dipanggil.append(1)
                or {"dibatalkan": 0, "dibayar": 0, "ditunda": 0, "dilewati": 0}
            ),
        )
        call_command("batalkan_pesanan_kedaluwarsa")
        assert dipanggil == []
        assert "proses lain" in capsys.readouterr().out
    finally:
        proses.kill()
        proses.wait(timeout=10)

    # Proses pemegang lock mati: OS melepas lock, command bisa berjalan lagi.
    call_command("batalkan_pesanan_kedaluwarsa")
    assert len(dipanggil) == 1


def test_command_ulangi_berhenti_dengan_ctrl_c_dan_putaran_gagal_tidak_mematikan_job(
    monkeypatch, capsys, db
):
    from apps.orders.management.commands import batalkan_pesanan_kedaluwarsa as cmd

    putaran = []

    def gagal():
        putaran.append(1)
        raise RuntimeError("db putus")

    def tidur(detik):
        assert detik == 7
        if len(putaran) >= 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(services, "kedaluwarsakan_pesanan", gagal)
    monkeypatch.setattr(cmd.time, "sleep", tidur)

    call_command("batalkan_pesanan_kedaluwarsa", "--ulangi", "--interval", "7")
    out = capsys.readouterr()
    assert len(putaran) == 2  # gagal sekali, tetap lanjut ke putaran berikutnya
    assert "Putaran gagal" in out.err and "Dihentikan" in out.out
