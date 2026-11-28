from django.urls import path

from .views import (
    EksporView,
    NilaiStokView,
    PenjualanView,
    ProdukTerlarisView,
    RingkasanView,
    StokMenipisView,
)

urlpatterns = [
    path("ringkasan/", RingkasanView.as_view()),
    path("penjualan/", PenjualanView.as_view()),
    path("produk-terlaris/", ProdukTerlarisView.as_view()),
    path("nilai-stok/", NilaiStokView.as_view()),
    path("stok-menipis/", StokMenipisView.as_view()),
    path("<str:nama>/ekspor/", EksporView.as_view()),
]
