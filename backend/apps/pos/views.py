from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import serializers as drf_serializers
from rest_framework import status
from rest_framework.generics import ListAPIView, ListCreateAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsKasirOrAdmin
from apps.accounts.serializers import GalatSerializer
from apps.accounts.services import client_ip
from apps.catalog.models import Produk, Varian

from . import selectors, services
from .models import Attendance, CashShift, Employee
from .serializers import (
    AbsenSerializer,
    AbsensiAdminDetailSerializer,
    AbsensiAdminSerializer,
    AbsensiSerializer,
    BuatAbsensiAdminSerializer,
    BukaShiftSerializer,
    BuatTransaksiPosSerializer,
    FilterAbsensiAdminSerializer,
    FilterKaryawanSerializer,
    FilterProdukKasirSerializer,
    FilterRekapAbsensiSerializer,
    FilterTransaksiPosSerializer,
    HalamanTransaksiPosSerializer,
    KaryawanAdminSerializer,
    KaryawanKelolaSerializer,
    KaryawanSerializer,
    KoreksiAbsensiSerializer,
    PengeluaranBaruSerializer,
    ProdukKasirSerializer,
    RekapAbsensiSerializer,
    RingkasanAbsensiSerializer,
    ShiftSerializer,
    StrukSerializer,
    TransaksiPosSerializer,
    TutupShiftSerializer,
    UbahShiftSerializer,
    VarianScanSerializer,
)


class VarianScanView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        responses={
            200: VarianScanSerializer,
            404: GalatSerializer,
            409: GalatSerializer,
        }
    )
    def get(self, request, token):
        varian = Varian.objects.select_related("produk", "stock")
        # Urutan lookup: barcode dulu, lalu token QR lama, lalu SKU mentah.
        hasil = (
            varian.filter(barcode=token).first()
            or varian.filter(qr_token=token).first()
            or varian.filter(sku=token).first()
        )
        if hasil is None:
            return Response(
                {
                    "code": "VARIAN_TIDAK_DITEMUKAN",
                    "message": "Varian tidak ditemukan.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        if not hasil.aktif or not hasil.produk.aktif:
            return Response(
                {
                    "code": "VARIAN_NONAKTIF",
                    "message": "Varian tidak aktif dan tidak bisa dijual.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(VarianScanSerializer(hasil).data)


class ProdukKasirPagination(PageNumberPagination):
    page_size = 24
    page_size_query_param = "per_halaman"
    max_page_size = 100


@extend_schema(parameters=[FilterProdukKasirSerializer])
class ProdukKasirListView(ListAPIView):
    """Katalog jual kasir: produk & varian aktif, harga jual, stok tersedia."""

    permission_classes = [IsKasirOrAdmin]
    serializer_class = ProdukKasirSerializer
    pagination_class = ProdukKasirPagination

    def get_queryset(self):
        f = FilterProdukKasirSerializer(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        varian_aktif = Varian.objects.filter(aktif=True)
        qs = (
            Produk.objects.filter(aktif=True)
            .filter(Exists(varian_aktif.filter(produk=OuterRef("pk"))))
            .select_related("kategori")
            .prefetch_related(
                Prefetch(
                    "varian",
                    queryset=varian_aktif.select_related("stock").order_by("id"),
                ),
                "foto",
            )
        )
        if q := p.get("q", "").strip():
            cocok_sku = varian_aktif.filter(produk=OuterRef("pk")).filter(
                Q(sku__icontains=q) | Q(barcode__icontains=q)
            )
            qs = qs.filter(Q(nama__icontains=q) | Exists(cocok_sku))
        if kategori := p.get("kategori"):
            qs = qs.filter(kategori__slug=kategori)
        return qs.order_by("nama", "id")


class KaryawanListView(APIView):
    # permission_classes tetap dinyatakan agar rute ini terbaca tes registry admin.
    permission_classes = [IsKasirOrAdmin]

    def get_permissions(self):
        # Kasir boleh melihat nama; hanya admin yang boleh menambah.
        return [IsAdmin() if self.request.method == "POST" else IsKasirOrAdmin()]

    @extend_schema(responses=KaryawanSerializer(many=True))
    def get(self, request):
        data = Employee.objects.filter(is_active=True)
        return Response(KaryawanSerializer(data, many=True).data)

    @extend_schema(
        request=KaryawanAdminSerializer, responses={201: KaryawanAdminSerializer}
    )
    def post(self, request):
        serializer = KaryawanAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class KaryawanDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=KaryawanAdminSerializer, responses=KaryawanAdminSerializer)
    def patch(self, request, pk):
        serializer = KaryawanAdminSerializer(
            get_object_or_404(Employee, pk=pk), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class KelolaPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


@extend_schema(parameters=[FilterKaryawanSerializer])
class KaryawanKelolaListView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = KaryawanKelolaSerializer
    pagination_class = KelolaPagination

    def get_queryset(self):
        f = FilterKaryawanSerializer(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        return selectors.daftar_karyawan(
            q=p.get("q", "").strip(),
            status=p.get("status", ""),
            jabatan=p.get("jabatan", ""),
        )


class KaryawanKelolaDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=KaryawanKelolaSerializer)
    def get(self, request, pk):
        karyawan = get_object_or_404(Employee.objects.select_related("user"), pk=pk)
        return Response(KaryawanKelolaSerializer(karyawan).data)

    @extend_schema(request=KaryawanKelolaSerializer, responses=KaryawanKelolaSerializer)
    def patch(self, request, pk):
        karyawan = get_object_or_404(Employee.objects.select_related("user"), pk=pk)
        serializer = KaryawanKelolaSerializer(karyawan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class JabatanKaryawanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        responses={200: drf_serializers.ListField(child=drf_serializers.CharField())}
    )
    def get(self, request):
        return Response(selectors.jabatan_karyawan())


@extend_schema_view(get=extend_schema(parameters=[FilterAbsensiAdminSerializer]))
class AbsensiKelolaListView(ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AbsensiAdminSerializer
    pagination_class = KelolaPagination
    filter_backends = []

    def get_queryset(self):
        f = FilterAbsensiAdminSerializer(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        return selectors.monitoring_absensi(
            q=p.get("q", "").strip(),
            tanggal=p.get("tanggal"),
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            jabatan=p.get("jabatan", ""),
            status=p.get("status", ""),
        )

    @extend_schema(
        request=BuatAbsensiAdminSerializer,
        responses={201: AbsensiAdminDetailSerializer, 409: GalatSerializer},
    )
    def post(self, request):
        s = BuatAbsensiAdminSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        p = s.validated_data
        employee = get_object_or_404(Employee, pk=p["karyawan_id"])
        try:
            absensi = services.catat_absensi_admin(
                employee=employee,
                tanggal=p["tanggal"],
                status=p["status"],
                masuk=p.get("masuk"),
                pulang=p.get("pulang"),
                keterangan=p.get("keterangan", ""),
                actor=request.user,
                ip=client_ip(request),
            )
        except services.PosError as exc:
            return Response(
                {"code": exc.code, "message": exc.message},
                status=status.HTTP_409_CONFLICT,
            )
        lengkap = Attendance.objects.select_related(
            "employee", "employee__user", "recorded_by"
        ).get(pk=absensi.pk)
        return Response(
            AbsensiAdminDetailSerializer(selectors.baris_absensi(lengkap)).data,
            status=status.HTTP_201_CREATED,
        )


class RingkasanAbsensiView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[OpenApiParameter("tanggal", str, description="YYYY-MM-DD")],
        responses={200: RingkasanAbsensiSerializer, 400: GalatSerializer},
    )
    def get(self, request):
        teks = request.query_params.get("tanggal")
        try:
            tanggal = parse_date(teks) if teks else timezone.localdate()
        except ValueError:
            tanggal = None
        if tanggal is None:
            return Response(
                {"code": "TANGGAL_TIDAK_VALID", "message": "Tanggal tidak valid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            RingkasanAbsensiSerializer(selectors.ringkasan_absensi(tanggal)).data
        )


class RekapAbsensiView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterRekapAbsensiSerializer],
        responses=RekapAbsensiSerializer(many=True),
    )
    def get(self, request):
        f = FilterRekapAbsensiSerializer(data=request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        rows = selectors.rekap_absensi(
            dari=p["dari"], sampai=p["sampai"], karyawan_id=p.get("karyawan_id")
        )
        return Response(RekapAbsensiSerializer(rows, many=True).data)


class AbsensiKelolaDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=AbsensiAdminDetailSerializer)
    def get(self, request, pk):
        absensi = get_object_or_404(
            Attendance.objects.select_related(
                "employee", "employee__user", "recorded_by"
            ),
            pk=pk,
        )
        return Response(
            AbsensiAdminDetailSerializer(selectors.baris_absensi(absensi)).data
        )

    @extend_schema(
        request=KoreksiAbsensiSerializer,
        responses={200: AbsensiAdminDetailSerializer, 409: GalatSerializer},
    )
    def patch(self, request, pk):
        absensi = get_object_or_404(Attendance, pk=pk)
        s = KoreksiAbsensiSerializer(absensi, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        p = s.validated_data
        alasan = p.pop("alasan")
        try:
            services.koreksi_absensi(
                pk,
                data=p,
                alasan=alasan,
                actor=request.user,
                ip=client_ip(request),
            )
        except services.PosError as exc:
            return Response(
                {"code": exc.code, "message": exc.message},
                status=status.HTTP_409_CONFLICT,
            )
        lengkap = Attendance.objects.select_related(
            "employee", "employee__user", "recorded_by"
        ).get(pk=pk)
        return Response(
            AbsensiAdminDetailSerializer(selectors.baris_absensi(lengkap)).data
        )


class AbsensiSayaView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(responses=AbsensiAdminSerializer(many=True))
    def get(self, request):
        rows = selectors.riwayat_absensi_saya(request.user)
        return Response(AbsensiAdminSerializer(rows, many=True).data)


class AbsensiListView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        parameters=[OpenApiParameter("tanggal", str, description="YYYY-MM-DD")],
        responses={200: AbsensiSerializer(many=True), 400: GalatSerializer},
    )
    def get(self, request):
        teks = request.query_params.get("tanggal")
        try:
            tanggal = parse_date(teks) if teks else timezone.localdate()
        except ValueError:
            tanggal = None
        if tanggal is None:
            return Response(
                {"code": "TANGGAL_TIDAK_VALID", "message": "Tanggal tidak valid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = Attendance.objects.filter(date=tanggal)
        return Response(AbsensiSerializer(data, many=True).data)


class _AbsenView(APIView):
    permission_classes = [IsKasirOrAdmin]

    def catat(self, request, employee):
        raise NotImplementedError

    def post(self, request):
        serializer = AbsenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employee = get_object_or_404(
            Employee, pk=serializer.validated_data["karyawan_id"], is_active=True
        )
        try:
            attendance = self.catat(request, employee)
        except services.PosError as exc:
            return Response(
                {"code": exc.code, "message": exc.message},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(AbsensiSerializer(attendance).data)


@extend_schema(
    request=AbsenSerializer, responses={200: AbsensiSerializer, 409: GalatSerializer}
)
class AbsenMasukView(_AbsenView):
    def catat(self, request, employee):
        return services.check_in(employee, request.user)


@extend_schema(
    request=AbsenSerializer, responses={200: AbsensiSerializer, 409: GalatSerializer}
)
class AbsenPulangView(_AbsenView):
    def catat(self, request, employee):
        return services.check_out(employee)


def _data(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _jalankan(aksi, kode=status.HTTP_200_OK):
    """Jalankan service shift dan ubah galat bisnis menjadi 409."""
    try:
        shift = aksi()
    except services.PosError as exc:
        return Response(
            {"code": exc.code, "message": exc.message},
            status=exc.status_code,
        )
    return Response(ShiftSerializer(shift).data, status=kode)


class ShiftListView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(responses=ShiftSerializer(many=True))
    def get(self, request):
        # 100 shift terbaru; kasir hanya menerima shift miliknya.
        kasir = request.user if request.user.role == "kasir" else None
        return Response(ShiftSerializer(selectors.daftar_shift(kasir), many=True).data)

    @extend_schema(
        request=BukaShiftSerializer,
        responses={201: ShiftSerializer, 409: GalatSerializer},
    )
    def post(self, request):
        data = _data(BukaShiftSerializer, request)
        employee = get_object_or_404(Employee, pk=data["karyawan_id"], is_active=True)
        return _jalankan(
            lambda: services.open_shift(employee, data["saldo_awal"], request.user),
            status.HTTP_201_CREATED,
        )


class ShiftDetailView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        request=UbahShiftSerializer,
        responses={200: ShiftSerializer, 409: GalatSerializer},
    )
    def patch(self, request, pk):
        get_object_or_404(CashShift, pk=pk)
        data = _data(UbahShiftSerializer, request)
        return _jalankan(
            lambda: services.set_opening_cash(pk, data["saldo_awal"], request.user)
        )


class ShiftTutupView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        request=TutupShiftSerializer,
        responses={200: ShiftSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(CashShift, pk=pk)
        data = _data(TutupShiftSerializer, request)
        return _jalankan(
            lambda: services.close_shift(pk, data["uang_aktual"], request.user)
        )


class ShiftPengeluaranView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        request=PengeluaranBaruSerializer,
        responses={201: ShiftSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(CashShift, pk=pk)
        data = _data(PengeluaranBaruSerializer, request)
        return _jalankan(
            lambda: services.add_expense(
                pk, data["jumlah"], data["keterangan"], request.user
            ),
            status.HTTP_201_CREATED,
        )


# ---------------------------------------------------------------- transaksi POS


class TransaksiPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


def _transaksi_pos(request, nomor):
    qs = selectors.transaksi_pos_qs()
    if request.user.role == "kasir":
        qs = qs.filter(kasir=request.user)
    return get_object_or_404(qs, nomor=nomor)


class TransaksiPosView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(
        parameters=[FilterTransaksiPosSerializer],
        responses=HalamanTransaksiPosSerializer,
    )
    def get(self, request):
        f = FilterTransaksiPosSerializer(data=request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        qs = selectors.daftar_transaksi_pos(
            kasir=request.user if request.user.role == "kasir" else None,
            q=p.get("q", "").strip(),
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            metode_bayar=p.get("metode_bayar", ""),
        )
        paginator = TransaksiPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            TransaksiPosSerializer(page, many=True).data
        )

    @extend_schema(
        request=BuatTransaksiPosSerializer,
        responses={
            200: TransaksiPosSerializer,
            201: TransaksiPosSerializer,
            400: GalatSerializer,
            404: GalatSerializer,
            409: GalatSerializer,
        },
    )
    def post(self, request):
        key = (request.headers.get("Idempotency-Key") or "").strip()
        if not key or len(key) > 64:
            return Response(
                {
                    "code": "IDEMPOTENCY_KEY_TIDAK_VALID",
                    "message": "Header Idempotency-Key wajib diisi (maksimal 64 karakter).",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        s = BuatTransaksiPosSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        p = s.validated_data
        try:
            pesanan, dibuat = services.buat_transaksi_pos(
                request.user,
                items=[(i["varian_id"], i["jumlah"]) for i in p["item"]],
                metode_bayar=p["metode_bayar"],
                uang_diterima=p.get("uang_diterima"),
                idempotency_key=key,
                ip=client_ip(request),
                pelanggan_id=p.get("pelanggan_id"),
            )
        except services.PosError as exc:
            return Response(
                {"code": exc.code, "message": exc.message},
                status=exc.status_code,
            )
        lengkap = selectors.transaksi_pos_qs().get(pk=pesanan.pk)
        return Response(
            TransaksiPosSerializer(lengkap).data,
            status=status.HTTP_201_CREATED if dibuat else status.HTTP_200_OK,
        )


class TransaksiPosDetailView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(responses=TransaksiPosSerializer)
    def get(self, request, nomor):
        pesanan = _transaksi_pos(request, nomor)
        return Response(TransaksiPosSerializer(pesanan).data)


class StrukTransaksiPosView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(responses=StrukSerializer)
    def get(self, request, nomor):
        pesanan = _transaksi_pos(request, nomor)
        return Response(StrukSerializer(pesanan).data)
