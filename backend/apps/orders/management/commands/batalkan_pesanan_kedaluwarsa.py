import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.orders import services

# Lock OS pada berkas: otomatis dilepas saat proses selesai/mati sehingga tidak ada lock basi.
LOCK_FILE = Path(tempfile.gettempdir()) / "mankota-batalkan-pesanan-kedaluwarsa.lock"


@contextmanager
def kunci_proses():
    """Pegang lock eksklusif non-blocking satu putaran; hasil False bila proses lain jalan."""
    berkas = open(LOCK_FILE, "a+b")
    dapat = False
    try:
        if os.name == "nt":
            import msvcrt

            berkas.seek(0)
            try:
                msvcrt.locking(berkas.fileno(), msvcrt.LK_NBLCK, 1)
                dapat = True
            except OSError:
                pass
        else:
            import fcntl

            try:
                fcntl.flock(berkas.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                dapat = True
            except OSError:
                pass
        yield dapat
    finally:
        if dapat:
            if os.name == "nt":
                import msvcrt

                try:
                    msvcrt.locking(berkas.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            else:
                import fcntl

                try:
                    fcntl.flock(berkas.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
        berkas.close()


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
        with kunci_proses() as dapat:
            if not dapat:
                self.stdout.write(
                    f"Mulai {timezone.localtime().isoformat(timespec='seconds')} | "
                    "status dilewati: proses lain masih berjalan."
                )
                return
            mulai = timezone.localtime()
            jam = time.monotonic()
            try:
                h = services.kedaluwarsakan_pesanan()
            except Exception:
                self.stdout.write(
                    f"Mulai {mulai.isoformat(timespec='seconds')} | status gagal | "
                    f"durasi {time.monotonic() - jam:.2f}s."
                )
                raise
            selesai = timezone.localtime()
            self.stdout.write(
                f"Mulai {mulai.isoformat(timespec='seconds')} | "
                f"Selesai {selesai.isoformat(timespec='seconds')} | status selesai | "
                f"diperiksa {sum(h.values())} | "
                f"Dibatalkan {h['dibatalkan']}, ternyata sudah dibayar {h['dibayar']}, "
                f"ditunda {h['ditunda']}, dilewati {h['dilewati']} | "
                f"durasi {time.monotonic() - jam:.2f}s."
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
                    # Hanya nama jenis galat: pesan exception bisa memuat data sensitif.
                    self.stderr.write(
                        f"Putaran gagal ({type(exc).__name__}); dicoba lagi nanti."
                    )
                time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Dihentikan.")
