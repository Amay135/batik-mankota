import secrets

import apps.catalog.models
from django.core.validators import RegexValidator
from django.db import migrations, models

BARCODE_PANJANG = 10


def isi_barcode(apps, schema_editor):
    Varian = apps.get_model("catalog", "Varian")
    dipakai = set(
        Varian.objects.exclude(barcode=None).values_list("barcode", flat=True)
    )
    for varian in Varian.objects.filter(barcode=None):
        nilai = f"{secrets.randbelow(10**BARCODE_PANJANG):0{BARCODE_PANJANG}d}"
        while nilai in dipakai:
            nilai = f"{secrets.randbelow(10**BARCODE_PANJANG):0{BARCODE_PANJANG}d}"
        dipakai.add(nilai)
        varian.barcode = nilai
        varian.save(update_fields=["barcode"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0005_panduanukuran_ulasan")]

    operations = [
        migrations.AddField(
            model_name="varian",
            name="barcode",
            field=models.CharField(editable=False, max_length=10, null=True),
        ),
        migrations.RunPython(isi_barcode, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="varian",
            name="barcode",
            field=models.CharField(
                default=apps.catalog.models.generate_barcode,
                editable=False,
                max_length=10,
                unique=True,
                validators=[
                    RegexValidator(r"^\d{10}$", "Barcode harus berupa 10 digit angka.")
                ],
            ),
        ),
    ]
