from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .serializers import HalamanNotificationSerializer, NotificationSerializer


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "per_halaman"
    max_page_size = 100


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            {"name": "page", "in": "query", "schema": {"type": "integer"}},
            {"name": "per_halaman", "in": "query", "schema": {"type": "integer"}},
        ],
        responses=HalamanNotificationSerializer,
    )
    def get(self, request):
        qs = Notification.objects.filter(user=request.user)
        belum = qs.filter(is_read=False).count()
        paginator = NotificationPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        response = paginator.get_paginated_response(
            NotificationSerializer(page, many=True).data
        )
        response.data["jumlah_belum_dibaca"] = belum
        return response


class NotificationBacaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request, pk):
        notif = get_object_or_404(Notification, pk=pk, user=request.user)
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notif).data)


class NotificationBacaSemuaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: {"type": "object"}})
    def post(self, request):
        jumlah = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True
        )
        return Response({"jumlah_dibaca": jumlah}, status=status.HTTP_200_OK)
