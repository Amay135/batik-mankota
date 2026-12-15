from django.urls import path

from . import views

urlpatterns = [
    path("pemasok/", views.PemasokListView.as_view()),
    path("pemasok/<int:pk>/", views.PemasokDetailView.as_view()),
    path("pesanan/", views.PesananListView.as_view()),
    path("pesanan/<int:pk>/", views.PesananDetailView.as_view()),
    path("pesanan/<int:pk>/ajukan/", views.PesananAjukanView.as_view()),
    path("pesanan/<int:pk>/batal/", views.PesananBatalView.as_view()),
    path("pesanan/<int:pk>/tutup/", views.PesananTutupView.as_view()),
    path("pesanan/<int:pk>/terima/", views.PesananTerimaView.as_view()),
    path("pesanan/<int:pk>/penerimaan/", views.PesananPenerimaanView.as_view()),
]
