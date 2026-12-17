from django.core.management.base import BaseCommand

from apps.orders import services


class Command(BaseCommand):
    help = (
        "Batalkan pesanan yang lewat batas bayar tanpa dibayar dan kembalikan stoknya. "
        "Jadwalkan tiap 5-10 menit (cron / Task Scheduler)."
    )

    def handle(self, *args, **options):
        h = services.kedaluwarsakan_pesanan()
        self.stdout.write(
            f"Dibatalkan {h['dibatalkan']}, ternyata sudah dibayar {h['dibayar']}, "
            f"ditunda {h['ditunda']}, dilewati {h['dilewati']}."
        )
