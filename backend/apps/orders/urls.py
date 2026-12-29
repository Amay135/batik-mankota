from django.urls import path

from . import views

urlpatterns = [
    path("keranjang/", views.KeranjangView.as_view()),
    path("keranjang/item/", views.TambahItemView.as_view()),
    path("keranjang/item/<int:pk>/", views.ItemView.as_view()),
    path("keranjang/tujuan/", views.TujuanView.as_view()),
    path("keranjang/voucher/", views.VoucherView.as_view()),
    path("ongkir/opsi/", views.OpsiOngkirView.as_view()),
    path("pengiriman/webhook/", views.PengirimanWebhookView.as_view()),
    path("pembayaran/webhook/", views.WebhookView.as_view()),
    path("pembayaran/<str:nomor>/snap/", views.SnapView.as_view()),
    path("pembayaran/<str:nomor>/sinkron/", views.SinkronView.as_view()),
    path("pesanan/", views.PesananListCreateView.as_view()),
    path("pesanan/<str:nomor>/", views.PesananDetailView.as_view()),
    path("pesanan/<str:nomor>/batalkan/", views.BatalkanView.as_view()),
    path("pesanan/<str:nomor>/lacak/", views.LacakView.as_view()),
    path("pesanan/<str:nomor>/pengiriman/", views.PengirimanView.as_view()),
    path("admin/pesanan/", views.AdminPesananListView.as_view()),
    path("admin/pesanan/ringkasan/", views.AdminPesananRingkasanView.as_view()),
    path("admin/pesanan/<str:nomor>/", views.AdminPesananDetailView.as_view()),
    path("admin/pesanan/<str:nomor>/proses/", views.AdminPesananProsesView.as_view()),
    path("admin/pesanan/<str:nomor>/refund/", views.AdminPesananRefundView.as_view()),
]
