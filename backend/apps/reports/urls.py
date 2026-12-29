from django.urls import path

from .views import (
    EksporView,
    KeuanganView,
    NilaiStokView,
    PengadaanView,
    PengeluaranView,
    PenjualanGabunganView,
    PenjualanView,
    ProdukTerlarisView,
    RekonsiliasiShiftDetailView,
    RekonsiliasiShiftListView,
    RingkasanView,
    StokMenipisView,
    SupplierView,
)

urlpatterns = [
    path("ringkasan/", RingkasanView.as_view()),
    path("penjualan/", PenjualanView.as_view()),
    path("penjualan-gabungan/", PenjualanGabunganView.as_view()),
    path("produk-terlaris/", ProdukTerlarisView.as_view()),
    path("nilai-stok/", NilaiStokView.as_view()),
    path("stok-menipis/", StokMenipisView.as_view()),
    path("pengadaan/", PengadaanView.as_view()),
    path("supplier/", SupplierView.as_view()),
    path("pengeluaran/", PengeluaranView.as_view()),
    path("keuangan/", KeuanganView.as_view()),
    path("shift/", RekonsiliasiShiftListView.as_view()),
    path("shift/<int:pk>/", RekonsiliasiShiftDetailView.as_view()),
    path("<str:nama>/ekspor/", EksporView.as_view()),
]
