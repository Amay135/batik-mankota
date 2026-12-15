from django.urls import path

from . import views

urlpatterns = [
    path("pengeluaran/", views.PengeluaranListView.as_view()),
    path("pengeluaran/<int:pk>/", views.PengeluaranDetailView.as_view()),
    path(
        "pengeluaran/<int:pk>/konfirmasi/",
        views.PengeluaranKonfirmasiView.as_view(),
    ),
]
