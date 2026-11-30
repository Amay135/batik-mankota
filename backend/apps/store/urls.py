from django.urls import path

from . import views

urlpatterns = [
    path("", views.PengaturanView.as_view()),
    path("publik/", views.PengaturanPublikView.as_view()),
    path("logo/", views.PengaturanLogoView.as_view()),
]
