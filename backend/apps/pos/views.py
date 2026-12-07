from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsKasirOrAdmin
from apps.accounts.serializers import GalatSerializer
from apps.catalog.models import Varian

from . import services
from .models import Attendance, CashShift, Employee
from .serializers import (
    AbsenSerializer,
    AbsensiSerializer,
    BukaShiftSerializer,
    KaryawanAdminSerializer,
    KaryawanSerializer,
    PengeluaranBaruSerializer,
    ShiftSerializer,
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
            status=status.HTTP_409_CONFLICT,
        )
    return Response(ShiftSerializer(shift).data, status=kode)


class ShiftListView(APIView):
    permission_classes = [IsKasirOrAdmin]

    @extend_schema(responses=ShiftSerializer(many=True))
    def get(self, request):
        # 100 shift terbaru; paginasi menyusul bersama laporan.
        data = CashShift.objects.prefetch_related("expenses")[:100]
        return Response(ShiftSerializer(data, many=True).data)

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
        return _jalankan(lambda: services.set_opening_cash(pk, data["saldo_awal"]))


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
