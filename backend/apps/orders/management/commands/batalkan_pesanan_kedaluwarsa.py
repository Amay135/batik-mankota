import time

from django.core.management.base import BaseCommand, CommandError

from apps.orders import services


class Command(BaseCommand):
    help = (
        "Batalkan pesanan yang lewat batas bayar tanpa dibayar dan kembalikan stoknya. "
        "Jalankan sekali (untuk cron / Task Scheduler) atau terus-menerus dengan --ulangi."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--ulangi",
            action="store_true",
            help="Jalan terus dan ulangi tiap --interval detik (hentikan dengan Ctrl+C).",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=300,
            help="Jeda antar putaran dalam detik saat --ulangi (default 300).",
        )

    def _satu_putaran(self):
        h = services.kedaluwarsakan_pesanan()
        self.stdout.write(
            f"Dibatalkan {h['dibatalkan']}, ternyata sudah dibayar {h['dibayar']}, "
            f"ditunda {h['ditunda']}, dilewati {h['dilewati']}."
        )

    def handle(self, *args, **options):
        if options["interval"] < 1:
            raise CommandError("--interval minimal 1 detik.")
        if not options["ulangi"]:
            self._satu_putaran()
            return
        self.stdout.write(
            f"Berjalan terus tiap {options['interval']} detik. Ctrl+C untuk berhenti."
        )
        try:
            while True:
                try:
                    self._satu_putaran()
                except Exception as exc:  # satu putaran gagal tidak boleh mematikan job
                    self.stderr.write(f"Putaran gagal: {exc!r}; dicoba lagi nanti.")
                time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Dihentikan.")
