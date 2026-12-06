from django.urls import path

from . import views

urlpatterns = [
    path("varian/<str:token>/", views.VarianScanView.as_view()),
    path("karyawan/", views.KaryawanListView.as_view()),
    path("karyawan/<int:pk>/", views.KaryawanDetailView.as_view()),
    path("absensi/", views.AbsensiListView.as_view()),
    path("absensi/masuk/", views.AbsenMasukView.as_view()),
    path("absensi/pulang/", views.AbsenPulangView.as_view()),
    path("shift/", views.ShiftListView.as_view()),
    path("shift/<int:pk>/", views.ShiftDetailView.as_view()),
    path("shift/<int:pk>/tutup/", views.ShiftTutupView.as_view()),
    path("shift/<int:pk>/pengeluaran/", views.ShiftPengeluaranView.as_view()),
]
