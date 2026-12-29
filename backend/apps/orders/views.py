import logging

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsKasirOrAdmin, IsUser
from apps.accounts.services import client_ip
from apps.accounts.throttling import CacheWajibScopedRateThrottle
from apps.catalog.models import Varian
from apps.inventory.selectors import available_for_variant

from . import biteship, midtrans, selectors, services
from .models import ItemKeranjang, Pesanan, Voucher
from .serializers import (
    AdminPesananDetailSerializer,
    AdminPesananListSerializer,
    BuatPesananSerializer,
    FilterPesananAdminSerializer,
    ItemKeranjangSerializer,
    KodeVoucherSerializer,
    KeranjangSerializer,
    LacakSerializer,
    OpsiPengirimanSerializer,
    PesananSerializer,
    RingkasanPesananAdminSerializer,
    SnapSerializer,
    TambahItemSerializer,
    TandaiRefundSerializer,
    TujuanKeranjangSerializer,
    UbahJumlahSerializer,
)


logger = logging.getLogger(__name__)


def respons_keranjang(request):
    k = services.keranjang_user(request.user)
    k.refresh_from_db()
    items = services.item_keranjang(k)
    return Response(
        {
            "item": ItemKeranjangSerializer(
                items, many=True, context={"request": request}
            ).data,
            "ringkasan": services.hitung_ringkasan(
                items, k.voucher, services.pengiriman_keranjang(k, items)
            ),
            "tujuan": {
                "kode_pos": k.tujuan_kode_pos,
                "kurir_kode": k.kurir_kode,
                "layanan_kode": k.layanan_kode,
            },
        }
    )


class KeranjangView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "keranjang"

    @extend_schema(responses=KeranjangSerializer)
    def get(self, request):
        return respons_keranjang(request)


class TambahItemView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "keranjang"

    @extend_schema(request=TambahItemSerializer, responses=KeranjangSerializer)
    @transaction.atomic
    def post(self, request):
        try:
            varian = Varian.objects.select_related("produk", "stock").get(
                pk=request.data.get("varian_id")
            )
            jumlah = int(request.data.get("jumlah", 1))
        except (Varian.DoesNotExist, TypeError, ValueError):
            raise ValidationError({"detail": "Varian produk tidak ditemukan."})
        services.pastikan_varian_bisa_dibeli(varian)
        if jumlah < 1:
            raise ValidationError({"detail": "Jumlah minimal 1."})

        k = services.keranjang_user(request.user)
        item, _ = ItemKeranjang.objects.get_or_create(
            keranjang=k, varian=varian, defaults={"jumlah": 0}
        )
        tersedia = available_for_variant(varian)
        if item.jumlah + jumlah > tersedia:
            raise ValidationError(
                {
                    "detail": "Stok habis."
                    if tersedia < 1
                    else "Jumlah melebihi stok yang tersedia."
                }
            )
        item.jumlah += jumlah
        item.save(update_fields=["jumlah"])
        return respons_keranjang(request)


class ItemView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "keranjang"

    def _item(self, request, pk):
        k = services.keranjang_user(request.user)
        try:
            return k.item.select_related("varian__produk", "varian__stock").get(pk=pk)
        except ItemKeranjang.DoesNotExist:
            raise ValidationError({"detail": "Item tidak ditemukan."})

    @extend_schema(request=UbahJumlahSerializer, responses=KeranjangSerializer)
    def patch(self, request, pk):
        item = self._item(request, pk)
        services.pastikan_varian_bisa_dibeli(item.varian)
        try:
            jumlah = int(request.data.get("jumlah"))
        except (TypeError, ValueError):
            raise ValidationError({"detail": "Jumlah tidak valid."})
        if jumlah < 1:
            raise ValidationError({"detail": "Jumlah minimal 1."})
        tersedia = available_for_variant(item.varian)
        if jumlah > tersedia:
            raise ValidationError(
                {
                    "detail": "Stok habis."
                    if tersedia < 1
                    else "Jumlah melebihi stok yang tersedia."
                }
            )
        item.jumlah = jumlah
        item.save(update_fields=["jumlah"])
        return respons_keranjang(request)

    @extend_schema(request=None, responses=KeranjangSerializer)
    def delete(self, request, pk):
        self._item(request, pk).delete()
        return respons_keranjang(request)


class VoucherView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "keranjang"

    @extend_schema(request=KodeVoucherSerializer, responses=KeranjangSerializer)
    def post(self, request):
        kode = str(request.data.get("kode", "")).strip().upper()
        try:
            voucher = Voucher.objects.get(kode__iexact=kode)
        except Voucher.DoesNotExist:
            raise ValidationError({"detail": "Kode voucher tidak ditemukan."})
        k = services.keranjang_user(request.user)
        items = services.item_keranjang(k)
        galat = voucher.cek(services.hitung_ringkasan(items)["subtotal"])
        if galat:
            raise ValidationError({"detail": galat})
        k.voucher = voucher
        k.save(update_fields=["voucher"])
        return respons_keranjang(request)

    @extend_schema(request=None, responses=KeranjangSerializer)
    def delete(self, request):
        k = services.keranjang_user(request.user)
        k.voucher = None
        k.save(update_fields=["voucher"])
        return respons_keranjang(request)


class PesananListCreateView(APIView):
    permission_classes = [IsUser]

    def get_throttles(self):
        # Hanya checkout (POST) yang memanggil Biteship; daftar pesanan bebas throttle.
        if self.request.method == "POST":
            self.throttle_scope = "checkout"
            return [CacheWajibScopedRateThrottle()]
        return []

    @extend_schema(responses=PesananSerializer(many=True))
    def get(self, request):
        qs = Pesanan.objects.filter(user=request.user).prefetch_related(
            "item__varian__produk"
        )
        ctx = {"produk_diulas": services.produk_diulas_user(request.user)}
        return Response(PesananSerializer(qs, many=True, context=ctx).data)

    @extend_schema(
        request=BuatPesananSerializer,
        responses={200: PesananSerializer, 201: PesananSerializer},
    )
    def post(self, request):
        key = (request.headers.get("Idempotency-Key") or "").strip()
        if not key or len(key) > 64:
            return Response(
                {
                    "code": "IDEMPOTENCY_KEY_TIDAK_VALID",
                    "message": "Header Idempotency-Key wajib diisi (maksimal 64 karakter).",
                    "details": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        s = BuatPesananSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            pesanan, dibuat = services.buat_pesanan(
                request.user, s.validated_data, idempotency_key=key
            )
        except services.PesananError as exc:
            return Response(
                {"code": exc.code, "message": exc.message, "details": {}},
                status=exc.status_code,
            )
        return Response(
            PesananSerializer(pesanan).data,
            status=status.HTTP_201_CREATED if dibuat else status.HTTP_200_OK,
        )


class PesananDetailView(RetrieveAPIView):
    permission_classes = [IsUser]
    serializer_class = PesananSerializer
    lookup_field = "nomor"

    def get_queryset(self):
        return Pesanan.objects.filter(user=self.request.user).prefetch_related(
            "item__varian__produk"
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["produk_diulas"] = services.produk_diulas_user(self.request.user)
        return ctx


class TujuanView(APIView):
    """Simpan kode pos tujuan + kurir pilihan untuk pratinjau ongkir di keranjang."""

    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "ongkir"

    @extend_schema(request=TujuanKeranjangSerializer, responses=KeranjangSerializer)
    def put(self, request):
        s = TujuanKeranjangSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        services.set_tujuan(
            services.keranjang_user(request.user),
            d["kode_pos"],
            d["kurir_kode"],
            d["layanan_kode"],
        )
        return respons_keranjang(request)


class OpsiOngkirView(APIView):
    """Daftar kurir + tarif dari Biteship untuk isi keranjang -> kode pos tujuan."""

    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "ongkir"

    @extend_schema(
        parameters=[OpenApiParameter("kode_pos", str, required=True)],
        responses=OpsiPengirimanSerializer(many=True),
    )
    def get(self, request):
        kode_pos = str(request.query_params.get("kode_pos", ""))
        if not (kode_pos.isdigit() and len(kode_pos) == 5):
            raise ValidationError({"kode_pos": "Kode pos harus 5 digit."})
        items = services.item_keranjang(services.keranjang_user(request.user))
        if not items:
            raise ValidationError({"detail": "Keranjang masih kosong."})
        return Response(
            OpsiPengirimanSerializer(
                services.opsi_pengiriman(items, kode_pos), many=True
            ).data
        )


def _pesanan_milik(request, nomor):
    return get_object_or_404(
        Pesanan.objects.prefetch_related("item"), user=request.user, nomor=nomor
    )


class SnapView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "snap"

    @extend_schema(request=None, responses=SnapSerializer)
    def post(self, request, nomor):
        pesanan = _pesanan_milik(request, nomor)
        # Validasi konfigurasi Midtrans sebelum memanggil layanan.
        client_key = midtrans.client_key()
        token = services.snap_token(pesanan)
        return Response(
            {
                "snap_token": token,
                "client_key": client_key,
                "snap_js_url": midtrans.snap_js_url(),
            }
        )


class SinkronView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "sinkron"

    @extend_schema(request=None, responses=PesananSerializer)
    def post(self, request, nomor):
        pesanan = services.sinkron_status(_pesanan_milik(request, nomor))
        pesanan.refresh_from_db()
        return Response(PesananSerializer(pesanan).data)


class WebhookView(APIView):
    """Notifikasi Midtrans. Tanpa sesi/CSRF; keamanan = signature + cek ulang status ke Midtrans."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses={200: None})
    def post(self, request):
        notif = request.data if isinstance(request.data, dict) else {}
        if not midtrans.signature_valid(notif):
            logger.warning("Webhook Midtrans ditolak: signature tidak valid")
            return Response(
                {"detail": "Signature tidak valid."}, status=status.HTTP_403_FORBIDDEN
            )
        try:
            services.proses_webhook(notif)
        except Pesanan.DoesNotExist:
            # 200 agar Midtrans berhenti mengulang untuk order yang bukan milik kita.
            return Response(status=status.HTTP_200_OK)
        return Response(status=status.HTTP_200_OK)


class BatalkanView(APIView):
    """Pembeli membatalkan pesanannya sendiri selama belum dibayar."""

    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "pembatalan"

    @extend_schema(request=None, responses=PesananSerializer)
    def post(self, request, nomor):
        pesanan = _pesanan_milik(request, nomor)
        try:
            hasil = services.batalkan_pesanan(pesanan)
        except services.PesananTidakBisaDibatalkan as exc:
            return Response(
                {"code": "PESANAN_TIDAK_BISA_DIBATALKAN", "message": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )
        hasil.refresh_from_db()
        return Response(PesananSerializer(hasil).data)


class LacakView(APIView):
    permission_classes = [IsUser]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "lacak"

    @extend_schema(responses=LacakSerializer)
    def get(self, request, nomor):
        return Response(services.lacak_pesanan(_pesanan_milik(request, nomor)))


class PengirimanView(APIView):
    """Kasir/admin membuat order kurir (resi otomatis) untuk pesanan yang sudah dibayar."""

    permission_classes = [IsKasirOrAdmin]
    throttle_classes = [CacheWajibScopedRateThrottle]
    throttle_scope = "pengiriman"

    @extend_schema(request=None, responses=PesananSerializer)
    def post(self, request, nomor):
        get_object_or_404(Pesanan, nomor=nomor, channel=Pesanan.Channel.ONLINE)
        pesanan = services.buat_pengiriman(
            nomor, actor=request.user, ip=client_ip(request)
        )
        return Response(PesananSerializer(pesanan).data)


class PengirimanWebhookView(APIView):
    """Notifikasi Biteship (status/resi). Tanpa sesi/CSRF; keamanan = secret di header + cek ulang
    status `delivered` ke Biteship. Body kosong (ping uji registrasi, tanpa data) dijawab 200
    tanpa secret karena tidak mengubah apa pun; payload berisi data tetap wajib secret."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses={200: None})
    def post(self, request):
        payload = request.data if isinstance(request.data, dict) else {}
        if not payload:
            return Response(status=status.HTTP_200_OK)
        if not biteship.webhook_valid(request.headers):
            logger.warning("Webhook Biteship ditolak: secret tidak valid")
            return Response(
                {"detail": "Secret tidak valid."}, status=status.HTTP_403_FORBIDDEN
            )
        services.proses_notifikasi_pengiriman(payload)
        return Response(status=status.HTTP_200_OK)


# ---------------------------------------------------------------- dashboard admin


class AdminPesananPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


@extend_schema(parameters=[FilterPesananAdminSerializer])
class AdminPesananListView(ListAPIView):
    """Daftar pesanan marketplace (hanya channel ONLINE)."""

    permission_classes = [IsAdmin]
    serializer_class = AdminPesananListSerializer
    pagination_class = AdminPesananPagination

    def get_queryset(self):
        f = FilterPesananAdminSerializer(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        return selectors.daftar_pesanan_online(**f.validated_data)


class AdminPesananDetailView(RetrieveAPIView):
    """Detail pesanan marketplace beserta item, pengiriman, dan riwayat status."""

    permission_classes = [IsAdmin]
    serializer_class = AdminPesananDetailSerializer
    lookup_field = "nomor"

    def get_queryset(self):
        return selectors.detail_pesanan_online()


class AdminPesananRingkasanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=RingkasanPesananAdminSerializer)
    def get(self, request):
        return Response(
            RingkasanPesananAdminSerializer(selectors.ringkasan_pesanan_online()).data
        )


class AdminPesananRefundView(APIView):
    """Admin menandai refund manual untuk pembayaran terlambat sudah diproses (idempoten)."""

    permission_classes = [IsAdmin]

    @extend_schema(
        request=TandaiRefundSerializer, responses=AdminPesananDetailSerializer
    )
    def post(self, request, nomor):
        get_object_or_404(Pesanan, nomor=nomor, channel=Pesanan.Channel.ONLINE)
        s = TandaiRefundSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            services.tandai_refund_selesai(
                nomor,
                actor=request.user,
                catatan=s.validated_data["catatan"],
                ip=client_ip(request),
            )
        except services.PesananError as exc:
            return Response(
                {"code": exc.code, "message": exc.message, "details": {}},
                status=exc.status_code,
            )
        detail = selectors.detail_pesanan_online().get(nomor=nomor)
        return Response(AdminPesananDetailSerializer(detail).data)


class AdminPesananProsesView(APIView):
    """Admin memproses pesanan yang sudah dibayar (dibayar -> diproses)."""

    permission_classes = [IsAdmin]

    @extend_schema(request=None, responses=AdminPesananDetailSerializer)
    def post(self, request, nomor):
        get_object_or_404(Pesanan, nomor=nomor, channel=Pesanan.Channel.ONLINE)
        pesanan = services.proses_pesanan(
            nomor, actor=request.user, ip=client_ip(request)
        )
        detail = selectors.detail_pesanan_online().get(pk=pesanan.pk)
        return Response(AdminPesananDetailSerializer(detail).data)
