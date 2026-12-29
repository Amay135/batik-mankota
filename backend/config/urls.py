from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from apps.accounts.permissions import SchemaPermission

from .views import health, health_live, health_ready

urlpatterns = [
    path(
        "api/schema/",
        SpectacularAPIView.as_view(permission_classes=[SchemaPermission]),
        name="schema",
    ),
    path("api/v1/health/", health),
    path("api/v1/health/live/", health_live),
    path("api/v1/health/ready/", health_ready),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
    path("api/v1/katalog/", include("apps.catalog.urls")),
    path("api/v1/stok/", include("apps.inventory.urls")),
    path("api/v1/pelanggan/", include("apps.crm.urls")),
    path("api/v1/kasir/", include("apps.pos.urls")),
    path("api/v1/laporan/", include("apps.reports.urls")),
    path("api/v1/pengaturan/", include("apps.store.urls")),
    path("api/v1/pengadaan/", include("apps.procurement.urls")),
    path("api/v1/keuangan/", include("apps.finance.urls")),
    path("api/v1/notifikasi/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.orders.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
