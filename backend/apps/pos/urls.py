from django.urls import path

from . import views

urlpatterns = [
    path("varian/<str:token>/", views.VarianScanView.as_view()),
    path("produk/", views.ProdukKasirListView.as_view()),
    path("karyawan/", views.KaryawanListView.as_view()),
    path("karyawan/<int:pk>/", views.KaryawanDetailView.as_view()),
    path("kelola/karyawan/", views.KaryawanKelolaListView.as_view()),
    path("kelola/karyawan/jabatan/", views.JabatanKaryawanView.as_view()),
    path("kelola/karyawan/<int:pk>/", views.KaryawanKelolaDetailView.as_view()),
    path("kelola/absensi/", views.AbsensiKelolaListView.as_view()),
    path("kelola/absensi/ringkasan/", views.RingkasanAbsensiView.as_view()),
    path("kelola/absensi/rekap/", views.RekapAbsensiView.as_view()),
    path("kelola/absensi/<int:pk>/", views.AbsensiKelolaDetailView.as_view()),
    path("absensi/", views.AbsensiListView.as_view()),
    path("absensi/saya/", views.AbsensiSayaView.as_view()),
    path("absensi/masuk/", views.AbsenMasukView.as_view()),
    path("absensi/pulang/", views.AbsenPulangView.as_view()),
    path("transaksi/", views.TransaksiPosView.as_view()),
    path("transaksi/<str:nomor>/", views.TransaksiPosDetailView.as_view()),
    path("transaksi/<str:nomor>/struk/", views.StrukTransaksiPosView.as_view()),
    path("shift/", views.ShiftListView.as_view()),
    path("shift/<int:pk>/", views.ShiftDetailView.as_view()),
    path("shift/<int:pk>/tutup/", views.ShiftTutupView.as_view()),
    path("shift/<int:pk>/pengeluaran/", views.ShiftPengeluaranView.as_view()),
]
