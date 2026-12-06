from django.core.management.base import BaseCommand, CommandError

from apps.pos.models import Employee


class Command(BaseCommand):
    help = "Menambah karyawan toko, mis. tambah_karyawan 'Sari Dewi' --hp 0812..."

    def add_arguments(self, parser):
        parser.add_argument("nama")
        parser.add_argument("--hp", default="")

    def handle(self, *args, **options):
        nama = options["nama"].strip()
        if not nama:
            raise CommandError("Nama tidak boleh kosong.")
        karyawan = Employee.objects.create(name=nama, phone=options["hp"].strip())
        self.stdout.write(f"Karyawan ditambahkan: {karyawan.name} (id {karyawan.pk})")
