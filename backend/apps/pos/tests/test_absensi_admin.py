from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import totp
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.pos import services
from apps.pos.models import Attendance, Employee
from apps.store.models import StoreSettings

PASSWORD = "rahasia-kuat-1"
KELOLA_KARYAWAN = "/api/v1/kasir/kelola/karyawan/"
KELOLA_ABSENSI = "/api/v1/kasir/kelola/absensi/"
ABSENSI = "/api/v1/kasir/absensi/"
JAKARTA = ZoneInfo("Asia/Jakarta")


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()


def _klien(role, nama=None):
    user = User.objects.create_user(
        email=f"{nama or role}@mankota.test", password=PASSWORD, role=role
    )
    client = APIClient()
    client.force_login(user)
    return client, user


@pytest.fixture
def admin(db):
    user = User.objects.create_user(
        email="admin@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    client = APIClient()
    assert (
        client.post(
            "/api/v1/auth/masuk/",
            {"email": user.email, "password": PASSWORD},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/2fa/verify/",
            {"code": totp.code_at(user.otp_secret)},
            format="json",
        ).status_code
        == 200
    )
    return client, user


@pytest.fixture
def kasir(db):
    return _klien("kasir")


@pytest.fixture
def karyawan(db):
    return Employee.objects.create(name="Sari", phone="0812000", position="Kasir")


def _hari():
    return timezone.localdate()


def _waktu(jam, menit=0, tanggal=None):
    tgl = tanggal or _hari()
    return datetime(tgl.year, tgl.month, tgl.day, jam, menit, tzinfo=JAKARTA)


def test_admin_tambah_edit_dan_filter_karyawan(admin, kasir):
    client, _ = admin
    _, akun_kasir = kasir
    _, akun_user = _klien("user")

    body = {
        "nama": "Budi",
        "hp": "0813",
        "jabatan": "Admin Toko",
        "alamat": "Jl. Uji 1",
        "tanggal_mulai_kerja": "2026-01-05",
        "akun_id": akun_kasir.pk,
    }
    r = client.post(KELOLA_KARYAWAN, body, format="json")
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["nama"] == "Budi"
    assert data["jabatan"] == "Admin Toko"
    assert data["akun"] == akun_kasir.email
    pk = data["id"]

    # Akun pelanggan tidak boleh ditautkan; akun yang sudah tertaut ditolak.
    r = client.post(
        KELOLA_KARYAWAN, {"nama": "X", "akun_id": akun_user.pk}, format="json"
    )
    assert r.status_code == 400
    r = client.post(
        KELOLA_KARYAWAN, {"nama": "X", "akun_id": akun_kasir.pk}, format="json"
    )
    assert r.status_code == 400

    r = client.patch(
        f"{KELOLA_KARYAWAN}{pk}/",
        {"jabatan": "Manajer", "aktif": False},
        format="json",
    )
    assert r.status_code == 200, r.content
    assert r.json()["aktif"] is False

    assert client.get(KELOLA_KARYAWAN).json()["count"] == 1
    assert client.get(f"{KELOLA_KARYAWAN}?status=aktif").json()["count"] == 0
    assert client.get(f"{KELOLA_KARYAWAN}?q=budi&jabatan=Manajer").json()["count"] == 1
    detail = client.get(f"{KELOLA_KARYAWAN}{pk}/").json()
    assert detail["alamat"] == "Jl. Uji 1"
    assert detail["tanggal_mulai_kerja"] == "2026-01-05"
    assert client.get(f"{KELOLA_KARYAWAN}jabatan/").json() == ["Manajer"]

    # Karyawan tanpa akun tetap boleh dibuat; akun bisa dilepas lagi.
    r = client.post(
        KELOLA_KARYAWAN, {"nama": "Tanpa Akun", "jabatan": "Gudang"}, format="json"
    )
    assert r.status_code == 201, r.content
    assert r.json()["akun"] is None and r.json()["akun_id"] is None
    assert client.get(f"{KELOLA_KARYAWAN}jabatan/").json() == ["Gudang", "Manajer"]
    r = client.patch(f"{KELOLA_KARYAWAN}{pk}/", {"akun_id": None}, format="json")
    assert r.status_code == 200, r.content
    assert r.json()["akun"] is None


def test_kasir_dan_user_tidak_bisa_akses_endpoint_admin(admin, kasir, karyawan):
    kasir_client, _ = kasir
    user_client, _ = _klien("user")
    tamu = APIClient()
    for url in (
        KELOLA_KARYAWAN,
        f"{KELOLA_KARYAWAN}{karyawan.pk}/",
        f"{KELOLA_KARYAWAN}jabatan/",
        KELOLA_ABSENSI,
        f"{KELOLA_ABSENSI}ringkasan/",
        f"{KELOLA_ABSENSI}rekap/?dari=2026-01-01&sampai=2026-01-02",
    ):
        assert kasir_client.get(url).status_code == 403, url
        assert user_client.get(url).status_code == 403, url
        assert tamu.get(url).status_code == 401, url
    for url in (KELOLA_KARYAWAN, KELOLA_ABSENSI):
        assert kasir_client.post(url, {}, format="json").status_code == 403
    assert (
        kasir_client.get(
            "/api/v1/laporan/absensi/ekspor/?dari=2026-01-01&sampai=2026-01-02"
        ).status_code
        == 403
    )


def test_absen_kasir_terlihat_dan_terupdate_di_admin(admin, kasir, karyawan):
    admin_client, _ = admin
    kasir_client, kasir_user = kasir
    karyawan.user = kasir_user
    karyawan.save(update_fields=["user"])
    body = {"karyawan_id": karyawan.pk}

    assert kasir_client.post(f"{ABSENSI}masuk/", body, format="json").status_code == 200

    daftar = admin_client.get(KELOLA_ABSENSI).json()
    assert daftar["count"] == 1
    baris = daftar["results"][0]
    assert baris["nama"] == "Sari"
    assert baris["jabatan"] == "Kasir"
    assert baris["masuk"] is not None and baris["pulang"] is None
    assert baris["pulang"] is None
    absensi_id = baris["id"]

    assert (
        kasir_client.post(f"{ABSENSI}pulang/", body, format="json").status_code == 200
    )
    detail = admin_client.get(f"{KELOLA_ABSENSI}{absensi_id}/").json()
    assert detail["pulang"] is not None
    assert detail["durasi_menit"] is not None
    assert detail["hp"] == "0812000"
    assert detail["akun"] == kasir_user.email
    assert detail["tercatat_oleh"] == kasir_user.email


def test_status_terlambat_mengikuti_jam_buka(monkeypatch, karyawan):
    def masuk_pada(jam, menit=0):
        saat = _waktu(jam, menit)
        monkeypatch.setattr(services.timezone, "now", lambda: saat)
        Employee.objects.filter(pk=karyawan.pk).update(user=None)
        Attendance.objects.filter(employee=karyawan).delete()
        return services.check_in(
            karyawan,
            User.objects.create_user(
                email=f"k{jam}{menit}@mankota.test", password=PASSWORD, role="kasir"
            ),
        ).status

    # Default 08:00 bila StoreSettings belum diisi.
    assert masuk_pada(7, 59) == Attendance.Status.HADIR
    assert masuk_pada(8, 1) == Attendance.Status.TERLAMBAT

    StoreSettings.objects.update_or_create(pk=1, defaults={"jam_buka": time(9, 0)})
    assert masuk_pada(8, 30) == Attendance.Status.HADIR
    assert masuk_pada(9, 1) == Attendance.Status.TERLAMBAT


def test_filter_tanggal_bulan_status_dan_belum_absen(admin, karyawan):
    client, _ = admin
    lain = Employee.objects.create(name="Andi", position="Gudang")
    Employee.objects.create(name="Nonaktif", is_active=False)
    lalu = date(2026, 11, 10)
    Attendance.objects.create(
        employee=karyawan,
        date=lalu,
        check_in=_waktu(8, 0, lalu),
        status=Attendance.Status.TERLAMBAT,
        recorded_by=User.objects.get(email="admin@mankota.test"),
    )
    Attendance.objects.create(
        employee=karyawan,
        date=_hari(),
        check_in=_waktu(7, 0),
        status=Attendance.Status.HADIR,
        recorded_by=User.objects.get(email="admin@mankota.test"),
    )

    # Tanggal lalu: Andi nonaktif tidak muncul; kira-kira Andi bukan "belum".
    r = client.get(f"{KELOLA_ABSENSI}?tanggal={lalu}")
    rows = r.json()["results"]
    assert {b["nama"] for b in rows} == {"Sari", "Andi"}
    assert next(b for b in rows if b["nama"] == "Andi")["status"] == "belum"

    # Hari ini: Sari hadir, Andi belum absen.
    r = client.get(f"{KELOLA_ABSENSI}?status=belum")
    assert [b["nama"] for b in r.json()["results"]] == ["Andi"]
    r = client.get(f"{KELOLA_ABSENSI}?status=hadir")
    assert [b["nama"] for b in r.json()["results"]] == ["Sari"]
    r = client.get(f"{KELOLA_ABSENSI}?q=and&jabatan=Gudang")
    assert [b["nama"] for b in r.json()["results"]] == ["Andi"]

    # Bulan dan rentang: hanya baris absensi yang ada.
    r = client.get(f"{KELOLA_ABSENSI}?bulan=2026-11")
    assert r.json()["count"] == 1
    assert r.json()["results"][0]["status"] == "terlambat"
    r = client.get(f"{KELOLA_ABSENSI}?dari={lalu}&sampai={_hari()}&status=hadir")
    assert r.json()["count"] == 1
    assert r.json()["results"][0]["nama"] == "Sari"
    assert client.get(f"{KELOLA_ABSENSI}?bulan=2026-13").status_code == 400
    assert client.get(f"{KELOLA_ABSENSI}?bulan=0000-01").status_code == 400
    assert client.get(f"{KELOLA_ABSENSI}?dari=2026-11-10").status_code == 400
    assert (
        client.get(f"{KELOLA_ABSENSI}?dari=2026-11-11&sampai=2026-11-10").status_code
        == 400
    )
    assert lain.pk


def test_ringkasan_absensi(admin, karyawan):
    client, admin_user = admin
    Employee.objects.create(name="Andi", position="Gudang")
    Employee.objects.create(name="Rina", position="Kasir")
    Employee.objects.create(name="Nonaktif", is_active=False)
    Attendance.objects.create(
        employee=karyawan,
        date=_hari(),
        check_in=_waktu(7, 0),
        status=Attendance.Status.HADIR,
        recorded_by=admin_user,
    )
    r = client.get(f"{KELOLA_ABSENSI}ringkasan/")
    assert r.status_code == 200
    assert r.json() == {
        "tanggal": str(_hari()),
        "total_karyawan": 3,
        "hadir": 1,
        "terlambat": 0,
        "izin": 0,
        "sakit": 0,
        "belum_absen": 2,
    }
    assert (
        client.get(f"{KELOLA_ABSENSI}ringkasan/?tanggal=2026-13-40").status_code == 400
    )


def test_rekap_dan_ekspor_csv_sesuai_database(admin, karyawan):
    client, admin_user = admin
    lain = Employee.objects.create(name="Andi", position="Gudang")
    a = date(2026, 12, 1)
    b = date(2026, 12, 3)
    Attendance.objects.create(
        employee=karyawan,
        date=a,
        check_in=_waktu(7, 0, a),
        status=Attendance.Status.HADIR,
        recorded_by=admin_user,
    )
    Attendance.objects.create(
        employee=karyawan,
        date=b,
        check_in=_waktu(9, 0, b),
        status=Attendance.Status.TERLAMBAT,
        recorded_by=admin_user,
    )
    Attendance.objects.create(
        employee=lain,
        date=a,
        status=Attendance.Status.IZIN,
        note="keluarga",
        recorded_by=admin_user,
    )
    Attendance.objects.create(
        employee=lain,
        date=b,
        status=Attendance.Status.SAKIT,
        recorded_by=admin_user,
    )

    r = client.get(f"{KELOLA_ABSENSI}rekap/?dari={a}&sampai={b}")
    assert r.status_code == 200
    rows = {x["nama"]: x for x in r.json()}
    assert rows["Sari"]["hadir"] == 1
    assert rows["Sari"]["terlambat"] == 1
    assert rows["Sari"]["total_hari"] == 2
    assert rows["Andi"]["izin"] == 1
    assert rows["Andi"]["sakit"] == 1

    r = client.get(f"{KELOLA_ABSENSI}rekap/?dari={a}&sampai={b}&karyawan_id={lain.pk}")
    assert [x["nama"] for x in r.json()] == ["Andi"]

    r = client.get(f"/api/v1/laporan/absensi/ekspor/?dari={a}&sampai={b}")
    assert r.status_code == 200
    assert r["Content-Type"].startswith("text/csv")
    teks = r.content.decode()
    assert (
        "Nama Karyawan,Jabatan,Hadir,Terlambat,Izin,Sakit,Total Hari Tercatat" in teks
    )
    assert "Sari,Kasir,1,1,0,0,2" in teks
    assert "Andi,Gudang,0,0,1,1,2" in teks

    # Ekspor mengikuti filter karyawan yang sama dengan rekap.
    r = client.get(
        f"/api/v1/laporan/absensi/ekspor/?dari={a}&sampai={b}&karyawan_id={lain.pk}"
    )
    teks = r.content.decode()
    assert "Andi,Gudang,0,0,1,1,2" in teks
    assert "Sari" not in teks


def test_absensi_izin_tidak_bisa_dipulang_kasir(admin, kasir, karyawan):
    admin_client, _ = admin
    kasir_client, _ = kasir
    r = admin_client.post(
        KELOLA_ABSENSI,
        {
            "karyawan_id": karyawan.pk,
            "tanggal": str(_hari()),
            "status": "izin",
            "keterangan": "cuti",
        },
        format="json",
    )
    assert r.status_code == 201, r.content

    baris = kasir_client.get(ABSENSI).json()
    assert len(baris) == 1
    assert baris[0]["status"] == "izin"
    assert baris[0]["masuk"] is None

    r = kasir_client.post(
        f"{ABSENSI}pulang/", {"karyawan_id": karyawan.pk}, format="json"
    )
    assert r.status_code == 409
    assert r.json()["code"] == "STATUS_TIDAK_BISA_PULANG"
    assert Attendance.objects.get(employee=karyawan).check_out is None


def test_admin_tambah_izin_dan_koreksi_dengan_audit(admin, karyawan):
    client, admin_user = admin
    body = {
        "karyawan_id": karyawan.pk,
        "tanggal": str(_hari()),
        "status": "izin",
        "keterangan": "acara keluarga",
    }
    r = client.post(KELOLA_ABSENSI, body, format="json")
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["status"] == "izin"
    assert data["masuk"] is None
    assert data["keterangan"] == "acara keluarga"
    absensi_id = data["id"]

    # Duplikat tanggal yang sama ditolak.
    r = client.post(KELOLA_ABSENSI, body, format="json")
    assert r.status_code == 409
    assert r.json()["code"] == "ABSENSI_SUDAH_ADA"

    # Validasi backend.
    future = "2099-01-01"
    assert (
        client.post(
            KELOLA_ABSENSI,
            {"karyawan_id": karyawan.pk, "tanggal": future, "status": "izin"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            KELOLA_ABSENSI,
            {"karyawan_id": karyawan.pk, "tanggal": str(_hari()), "status": "hadir"},
            format="json",
        ).status_code
        == 400
    )

    url = f"{KELOLA_ABSENSI}{absensi_id}/"
    masuk = _waktu(7, 30).isoformat()
    pulang = _waktu(16, 0).isoformat()
    koreksi = {
        "status": "hadir",
        "masuk": masuk,
        "pulang": pulang,
        "keterangan": "izin batal",
        "alasan": "salah input admin",
    }
    assert (
        client.patch(url, {**koreksi, "alasan": "  "}, format="json").status_code == 400
    )
    assert client.patch(url, {"status": "sakit"}, format="json").status_code == 400
    assert (
        client.patch(
            url, {"pulang": pulang, "alasan": "uji"}, format="json"
        ).status_code
        == 400
    )  # status izin tanpa jam masuk, pulang tanpa masuk? masuk ada di db null
    r = client.patch(url, koreksi, format="json")
    assert r.status_code == 200, r.content
    assert r.json()["status"] == "hadir"
    assert r.json()["durasi_menit"] == 510

    log = AuditLog.objects.get(
        action=AuditLog.Action.ATTENDANCE_CHANGE, before__status="izin"
    )
    assert log.actor == admin_user
    assert log.entity == "absensi"
    assert log.entity_id == str(absensi_id)
    assert log.before["status"] == "izin"
    assert log.before["keterangan"] == "acara keluarga"
    assert log.after["status"] == "hadir"
    assert log.after["keterangan"] == "izin batal"
    assert log.after["alasan"] == "salah input admin"
    assert log.ip == "127.0.0.1"
    # Baris tidak dihapus; riwayat = satu baris yang sama.
    assert Attendance.objects.filter(pk=absensi_id).exists()


def test_riwayat_absensi_saya_kasir(kasir, karyawan):
    client, user = kasir
    lain_client, _ = _klien("kasir", "kasir2")
    user_client, _ = _klien("user")
    karyawan.user = user
    karyawan.save(update_fields=["user"])

    assert client.get(f"{ABSENSI}saya/").json() == []
    assert (
        client.post(
            f"{ABSENSI}masuk/", {"karyawan_id": karyawan.pk}, format="json"
        ).status_code
        == 200
    )
    rows = client.get(f"{ABSENSI}saya/").json()
    assert len(rows) == 1
    assert rows[0]["nama"] == "Sari"
    assert rows[0]["masuk"] is not None
    assert lain_client.get(f"{ABSENSI}saya/").json() == []
    assert user_client.get(f"{ABSENSI}saya/").status_code == 403
