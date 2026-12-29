from django.urls import path

from . import views

urlpatterns = [
    path("", views.NotificationListView.as_view()),
    path("baca-semua/", views.NotificationBacaSemuaView.as_view()),
    path("<int:pk>/baca/", views.NotificationBacaView.as_view()),
]
