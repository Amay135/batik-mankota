from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin

from . import services
from .serializers import PengaturanPublikSerializer, PengaturanSerializer


class PengaturanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=PengaturanSerializer)
    def get(self, request):
        instance = services.pengaturan_toko()
        return Response(
            PengaturanSerializer(instance, context={"request": request}).data
        )

    @extend_schema(request=PengaturanSerializer, responses=PengaturanSerializer)
    def patch(self, request):
        instance = services.pengaturan_toko()
        serializer = PengaturanSerializer(
            instance, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        # Logo diproses terpisah agar file mentah tidak langsung masuk model.
        logo = serializer.validated_data.pop("logo", serializers.empty)
        with transaction.atomic():
            serializer.save()
            if logo is None:
                services.hapus_logo(instance)
            elif logo is not serializers.empty:
                services.simpan_logo(instance, logo)
        services.segarkan_publik()
        return Response(
            PengaturanSerializer(instance, context={"request": request}).data
        )


class PengaturanLogoView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        services.hapus_logo(services.pengaturan_toko())
        services.segarkan_publik()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PengaturanPublikView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PengaturanPublikSerializer)
    def get(self, request):
        data = services.data_publik()
        logo_path = data.pop("logo_path")
        data["logo_url"] = request.build_absolute_uri(logo_path) if logo_path else None
        return Response(PengaturanPublikSerializer(data).data)
