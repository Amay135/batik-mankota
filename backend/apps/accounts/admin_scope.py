"""Registry kapabilitas admin. Dikunci oleh apps/accounts/tests/test_admin_scope.py.

Hanya entri fase yang sedang dikerjakan yang boleh ditambahkan. Endpoint admin
baru tanpa entri di sini akan membuat tes pengunci gagal.

Fase 2: riwayat opname (GET /stok/opname/) dan ringkasan dashboard admin
(GET /laporan/ringkasan/). Ringkasan tidak memuat HPP karena snapshot biaya
belum tersedia.
"""

ADMIN_CAPABILITIES = [
    {
        "id": "ADM-01",
        "rujukan": "PRD F-ADM-01; matriks Kelola akun & role",
        "fase": 0,
        "method": "GET",
        "path": "/api/v1/auth/akun/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "ADM-01",
        "rujukan": "PRD F-ADM-01; matriks Kelola akun & role",
        "fase": 0,
        "method": "POST",
        "path": "/api/v1/auth/akun/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "ADM-01",
        "rujukan": "PRD F-ADM-01; matriks Kelola akun & role",
        "fase": 0,
        "method": "GET",
        "path": "/api/v1/auth/akun/<int:pk>/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "ADM-01",
        "rujukan": "PRD F-ADM-01; matriks Kelola akun & role",
        "fase": 0,
        "method": "PATCH",
        "path": "/api/v1/auth/akun/<int:pk>/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "ADM-01",
        "rujukan": "PRD F-ADM-01; matriks Kelola akun & role",
        "fase": 0,
        "method": "POST",
        "path": "/api/v1/auth/akun/<int:pk>/reset-password/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "SEC-02",
        "rujukan": "ARSITEKTUR 9; pemulihan perangkat TOTP hilang",
        "fase": 0,
        "method": "POST",
        "path": "/api/v1/auth/akun/<int:pk>/reset-2fa/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
    {
        "id": "SEC-01",
        "rujukan": "CLAUDE.md Role; ARSITEKTUR 8.1 butir 6",
        "fase": 0,
        "method": "POST",
        "path": "/api/v1/auth/2fa/setup/",
        "roles": ("admin",),
        "requires_2fa": False,
    },
    {
        "id": "SEC-01",
        "rujukan": "CLAUDE.md Role; ARSITEKTUR 8.1 butir 6",
        "fase": 0,
        "method": "POST",
        "path": "/api/v1/auth/2fa/verify/",
        "roles": ("admin",),
        "requires_2fa": False,
    },
    {
        "id": "ADM-03",
        "rujukan": "PRD F-ADM-03; ARSITEKTUR 9",
        "fase": 0,
        "method": "GET",
        "path": "/api/v1/audit/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
]


def _katalog(path, methods):
    # ADM-10 = kelola katalog (PRD F-INV-01). ADM-31 = pengaturan toko (lihat bawah).
    return [
        {
            "id": "ADM-10",
            "rujukan": "PRD F-INV-01; ARSITEKTUR 7 (Katalog kelola)",
            "fase": 1,
            "method": method,
            "path": f"/api/v1/katalog/kelola/{path}",
            "roles": ("admin",),
            "requires_2fa": True,
        }
        for method in methods
    ]


def _katalog_fitur(path, methods, *, id_, rujukan):
    # ADM-15/16 = fitur katalog lanjutan (ADR-7 Katalog kelola).
    return [
        {
            "id": id_,
            "rujukan": rujukan,
            "fase": 1,
            "method": method,
            "path": f"/api/v1/katalog/kelola/{path}",
            "roles": ("admin",),
            "requires_2fa": True,
        }
        for method in methods
    ]


ADMIN_CAPABILITIES += [
    *_katalog_fitur("ulasan/", ("GET",), id_="ADM-15", rujukan="PRD F-EC-08; F-LP-05"),
    *_katalog_fitur(
        "ulasan/<int:pk>/",
        ("GET", "PUT", "PATCH"),
        id_="ADM-15",
        rujukan="PRD F-EC-08; F-LP-05",
    ),
    *_katalog_fitur(
        "panduan-ukuran/", ("GET", "POST"), id_="ADM-16", rujukan="PRD F-LP-05"
    ),
    *_katalog_fitur(
        "panduan-ukuran/<int:pk>/",
        ("GET", "PUT", "PATCH", "DELETE"),
        id_="ADM-16",
        rujukan="PRD F-LP-05",
    ),
    *_katalog("kategori/", ("GET", "POST")),
    *_katalog("kategori/<int:pk>/", ("GET", "PUT", "PATCH", "DELETE")),
    *_katalog("motif/", ("GET", "POST")),
    *_katalog("motif/<int:pk>/", ("GET", "PUT", "PATCH", "DELETE")),
    *_katalog("atribut/", ("GET", "POST")),
    *_katalog("produk/", ("GET", "POST")),
    *_katalog("produk/<int:pk>/", ("GET", "PUT", "PATCH", "DELETE")),
    *_katalog("produk/<int:pk>/varian/", ("GET", "POST")),
    *_katalog("produk/<int:pk>/foto/", ("POST",)),
    *_katalog("varian/<int:pk>/", ("GET", "PUT", "PATCH", "DELETE")),
    *_katalog("foto/<int:pk>/", ("GET", "PUT", "PATCH", "DELETE")),
]


def _stok(path, method, *, id_, rujukan, roles, fase=1):
    return {
        "id": id_,
        "rujukan": rujukan,
        "fase": fase,
        "method": method,
        "path": f"/api/v1/stok/{path}",
        "roles": roles,
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _stok(
        "",
        "GET",
        id_="ADM-12",
        rujukan="PRD F-INV-03; F-INV-05; F-INV-06",
        roles=("admin", "kasir"),
    ),
    _stok(
        "mutasi/",
        "GET",
        id_="ADM-12",
        rujukan="PRD F-INV-03",
        roles=("admin",),
    ),
    _stok(
        "penyesuaian/",
        "POST",
        id_="ADM-13",
        rujukan="PRD F-INV-04",
        roles=("admin",),
    ),
    _stok(
        "opname/",
        "POST",
        id_="ADM-13",
        rujukan="PRD F-INV-04",
        roles=("admin",),
    ),
    _stok(
        "opname/",
        "GET",
        id_="ADM-13",
        rujukan="PRD F-INV-04; riwayat opname",
        roles=("admin",),
        fase=2,
    ),
    _stok(
        "opname/<int:pk>/",
        "GET",
        id_="ADM-13",
        rujukan="PRD F-INV-04",
        roles=("admin",),
    ),
    _stok(
        "opname/<int:pk>/terapkan/",
        "POST",
        id_="ADM-13",
        rujukan="PRD F-INV-04",
        roles=("admin",),
    ),
    _stok(
        "menipis/",
        "GET",
        id_="ADM-14",
        rujukan="PRD F-INV-05",
        roles=("admin", "kasir"),
    ),
    _stok(
        "<int:pk>/minimum/",
        "PATCH",
        id_="ADM-14",
        rujukan="PRD F-INV-05",
        roles=("admin",),
    ),
]


def _label_barcode(path, method, *, roles):
    # ADM-11 = Label barcode Code 128 (PRD F-INV-02; ARSITEKTUR 6.5), termasuk lookup scan.
    return {
        "id": "ADM-11",
        "rujukan": "PRD F-INV-02; ARSITEKTUR 6.5",
        "fase": 1,
        "method": method,
        "path": path,
        "roles": roles,
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _label_barcode("/api/v1/katalog/varian/<int:pk>/qr/", "GET", roles=("admin",)),
    _label_barcode("/api/v1/katalog/varian/<int:pk>/barcode/", "GET", roles=("admin",)),
    _label_barcode("/api/v1/katalog/label/", "POST", roles=("admin",)),
    _label_barcode(
        "/api/v1/kasir/varian/<str:token>/", "GET", roles=("admin", "kasir")
    ),
    {
        "id": "ADM-17",
        "rujukan": "PRD 1 tujuan 4; F-FIN-05 (penjualan harian, stok menipis); ARSITEKTUR 8.3",
        "fase": 2,
        "method": "GET",
        "path": "/api/v1/laporan/ringkasan/",
        "roles": ("admin",),
        "requires_2fa": True,
    },
]


def _laporan(path, rujukan):
    # ADM-17 = laporan bisnis F-FIN-05 (penjualan, produk terlaris, nilai stok,
    # stok menipis). Read-only, hanya GET.
    return {
        "id": "ADM-17",
        "rujukan": rujukan,
        "fase": 4,
        "method": "GET",
        "path": f"/api/v1/laporan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _laporan("penjualan/", "PRD F-FIN-05 (laporan penjualan online)"),
    _laporan(
        "penjualan-gabungan/",
        "PRD F-FIN-05 (laporan penjualan POS + online, HPP & laba kotor)",
    ),
    _laporan("produk-terlaris/", "PRD F-FIN-05 (produk terlaris)"),
    _laporan("nilai-stok/", "PRD F-FIN-05 (nilai persediaan)"),
    _laporan("stok-menipis/", "PRD F-FIN-05 (stok menipis)"),
    _laporan("shift/", "PRD F-FIN-03; F-POS-04 (rekonsiliasi shift kasir)"),
    _laporan("shift/<int:pk>/", "PRD F-FIN-03; F-POS-04 (detail rekonsiliasi shift)"),
    _laporan("<str:nama>/ekspor/", "PRD F-FIN-06 (ekspor laporan)"),
]


def _pelanggan(path, methods, *, roles):
    # ADM-18 = kelola pelanggan & riwayat pembelian (PRD F-CRM-01; F-CRM-04),
    # tahap 3 dan belum termasuk member/poin.
    return [
        {
            "id": "ADM-18",
            "rujukan": "PRD F-CRM-01; F-CRM-04; matriks Kelola pelanggan",
            "fase": 3,
            "method": method,
            "path": f"/api/v1/pelanggan/{path}",
            "roles": roles,
            "requires_2fa": True,
        }
        for method in methods
    ]


ADMIN_CAPABILITIES += [
    # Kasir boleh cari & daftar pelanggan untuk alur POS; detail/hapus tetap admin.
    *_pelanggan("", ("GET", "POST"), roles=("admin", "kasir")),
    *_pelanggan("ringkasan/", ("GET",), roles=("admin",)),
    *_pelanggan("<int:pk>/", ("GET", "PUT", "PATCH", "DELETE"), roles=("admin",)),
    *_pelanggan("<int:pk>/pesanan/", ("GET",), roles=("admin",)),
]


def _pengaturan(method, path=""):
    # ADM-31 = pengaturan toko (PRD F-ADM-02). Public read-only /publik/ tidak
    # masuk registry karena bukan route admin.
    return {
        "id": "ADM-31",
        "rujukan": "PRD F-ADM-02",
        "fase": 5,
        "method": method,
        "path": f"/api/v1/pengaturan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _pengaturan("GET"),
    _pengaturan("PATCH"),
    _pengaturan("DELETE", "logo/"),
]


def _karyawan(path, method, *, roles):
    # ADM-19 = data karyawan dan absensi di layar kasir.
    return {
        "id": "ADM-19",
        "rujukan": "PRD F-ADM-19 (karyawan dan absensi)",
        "fase": 2,
        "method": method,
        "path": f"/api/v1/kasir/{path}",
        "roles": roles,
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _karyawan("karyawan/", "GET", roles=("admin", "kasir")),
    _karyawan("karyawan/", "POST", roles=("admin",)),
    _karyawan("karyawan/<int:pk>/", "PATCH", roles=("admin",)),
    _karyawan("absensi/", "GET", roles=("admin", "kasir")),
    _karyawan("absensi/saya/", "GET", roles=("admin", "kasir")),
    _karyawan("absensi/masuk/", "POST", roles=("admin", "kasir")),
    _karyawan("absensi/pulang/", "POST", roles=("admin", "kasir")),
    # Manajemen karyawan & monitoring absensi khusus admin (dashboard).
    _karyawan("kelola/karyawan/", "GET", roles=("admin",)),
    _karyawan("kelola/karyawan/", "POST", roles=("admin",)),
    _karyawan("kelola/karyawan/jabatan/", "GET", roles=("admin",)),
    _karyawan("kelola/karyawan/<int:pk>/", "GET", roles=("admin",)),
    _karyawan("kelola/karyawan/<int:pk>/", "PATCH", roles=("admin",)),
    _karyawan("kelola/absensi/", "GET", roles=("admin",)),
    _karyawan("kelola/absensi/", "POST", roles=("admin",)),
    _karyawan("kelola/absensi/ringkasan/", "GET", roles=("admin",)),
    _karyawan("kelola/absensi/rekap/", "GET", roles=("admin",)),
    _karyawan("kelola/absensi/<int:pk>/", "GET", roles=("admin",)),
    _karyawan("kelola/absensi/<int:pk>/", "PATCH", roles=("admin",)),
]


def _shift(path, method):
    # ADM-20 = shift kasir (PRD F-POS-04) dan pengeluaran dari laci kas.
    return {
        "id": "ADM-20",
        "rujukan": "PRD F-POS-04",
        "fase": 2,
        "method": method,
        "path": f"/api/v1/kasir/{path}",
        "roles": ("admin", "kasir"),
        "requires_2fa": True,
    }


def _transaksi_pos(path, method):
    # ADM-20: transaksi POS (PRD F-POS-01, F-POS-02, F-POS-03, F-POS-06).
    return {
        "id": "ADM-20",
        "rujukan": "PRD F-POS-01; F-POS-02; F-POS-03; F-POS-06",
        "fase": 2,
        "method": method,
        "path": f"/api/v1/kasir/{path}",
        "roles": ("admin", "kasir"),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _transaksi_pos("produk/", "GET"),
    _transaksi_pos("transaksi/", "GET"),
    _transaksi_pos("transaksi/", "POST"),
    _transaksi_pos("transaksi/<str:nomor>/", "GET"),
    _transaksi_pos("transaksi/<str:nomor>/struk/", "GET"),
    _shift("shift/", "GET"),
    _shift("shift/", "POST"),
    _shift("shift/<int:pk>/", "PATCH"),
    _shift("shift/<int:pk>/tutup/", "POST"),
    _shift("shift/<int:pk>/pengeluaran/", "POST"),
]


def _pengadaan(path, method, *, id_, rujukan):
    # Tahap 7: pemasok, pesanan pengadaan, dan penerimaan barang.
    return {
        "id": id_,
        "rujukan": rujukan,
        "fase": 6,
        "method": method,
        "path": f"/api/v1/pengadaan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _pengadaan("pemasok/", "GET", id_="ADM-21", rujukan="PRD F-PRC-01"),
    _pengadaan("pemasok/", "POST", id_="ADM-21", rujukan="PRD F-PRC-01"),
    _pengadaan("pemasok/<int:pk>/", "GET", id_="ADM-21", rujukan="PRD F-PRC-01"),
    _pengadaan("pemasok/<int:pk>/", "PATCH", id_="ADM-21", rujukan="PRD F-PRC-01"),
    _pengadaan("pesanan/", "GET", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan("pesanan/", "POST", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan("pesanan/<int:pk>/", "GET", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan("pesanan/<int:pk>/", "PATCH", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan(
        "pesanan/<int:pk>/ajukan/", "POST", id_="ADM-22", rujukan="PRD F-PRC-02"
    ),
    _pengadaan("pesanan/<int:pk>/batal/", "POST", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan("pesanan/<int:pk>/tutup/", "POST", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _pengadaan(
        "pesanan/<int:pk>/terima/", "POST", id_="ADM-22", rujukan="PRD F-PRC-03"
    ),
    _pengadaan(
        "pesanan/<int:pk>/penerimaan/", "GET", id_="ADM-22", rujukan="PRD F-PRC-03"
    ),
]


def _keuangan(path, method, *, id_, rujukan):
    return {
        "id": id_,
        "rujukan": rujukan,
        "fase": 6,
        "method": method,
        "path": f"/api/v1/keuangan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _keuangan("pengeluaran/", "GET", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _keuangan("pengeluaran/", "POST", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _keuangan("pengeluaran/<int:pk>/", "GET", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _keuangan("pengeluaran/<int:pk>/", "PATCH", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _keuangan("pengeluaran/<int:pk>/", "DELETE", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _keuangan(
        "pengeluaran/<int:pk>/konfirmasi/",
        "POST",
        id_="ADM-23",
        rujukan="PRD F-FIN-02",
    ),
]


def _laporan_baru(path, *, id_, rujukan):
    return {
        "id": id_,
        "rujukan": rujukan,
        "fase": 6,
        "method": "GET",
        "path": f"/api/v1/laporan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _laporan_baru("pengadaan/", id_="ADM-22", rujukan="PRD F-PRC-02"),
    _laporan_baru("supplier/", id_="ADM-21", rujukan="PRD F-PRC-05"),
    _laporan_baru("pengeluaran/", id_="ADM-23", rujukan="PRD F-FIN-02"),
    _laporan_baru("keuangan/", id_="ADM-24", rujukan="PRD F-FIN-01; F-FIN-05"),
]


ADMIN_CAPABILITIES += [
    {
        # Kasir/admin membuat order kurir Biteship (resi otomatis) untuk pesanan online yang sudah dibayar.
        # ADM-32: kemampuan lintas-fitur pesanan online, belum punya nomor F-ADM di PRD.
        "id": "ADM-32",
        "rujukan": "Pengiriman pesanan online via Biteship (docs/MARKETPLACE.md)",
        "fase": 1,
        "method": "POST",
        "path": "/api/v1/pesanan/<str:nomor>/pengiriman/",
        "roles": ("admin", "kasir"),
        "requires_2fa": True,
    }
]


def _pesanan_admin(path, method):
    # ADM-33: dashboard pesanan marketplace (daftar, detail, ringkasan, proses).
    return {
        "id": "ADM-33",
        "rujukan": "PRD F-EC-05; dashboard pesanan marketplace",
        "fase": 2,
        "method": method,
        "path": f"/api/v1/admin/pesanan/{path}",
        "roles": ("admin",),
        "requires_2fa": True,
    }


ADMIN_CAPABILITIES += [
    _pesanan_admin("", "GET"),
    _pesanan_admin("ringkasan/", "GET"),
    _pesanan_admin("<str:nomor>/", "GET"),
    _pesanan_admin("<str:nomor>/proses/", "POST"),
    _pesanan_admin("<str:nomor>/refund/", "POST"),
]
