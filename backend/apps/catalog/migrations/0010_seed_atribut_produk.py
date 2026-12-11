from django.db import migrations

# Nilai bawaan yang sudah dipakai produk lama; admin bisa menambah lewat form.
SEED = {
    "teknik": [
        ("Batik Tulis", "tulis"),
        ("Batik Cap", "cap"),
        ("Kombinasi", "kombinasi"),
    ],
    "bentuk": [
        ("Kemeja", "kemeja"),
        ("Blus", "blus"),
        ("Dress", "dress"),
        ("Rok", "rok"),
        ("Outer", "outer"),
        ("Kain", "kain"),
        ("Selendang", "selendang"),
        ("Pouch", "pouch"),
    ],
    "warna": [
        ("Indigo", "indigo"),
        ("Soga", "soga"),
        ("Krem", "krem"),
        ("Hitam", "hitam"),
    ],
}


def isi(apps, schema_editor):
    AtributProduk = apps.get_model("catalog", "AtributProduk")
    for jenis, baris in SEED.items():
        for urutan, (nama, slug) in enumerate(baris):
            AtributProduk.objects.update_or_create(
                jenis=jenis,
                slug=slug,
                defaults={"nama": nama, "urutan": urutan, "aktif": True},
            )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0009_atribut_produk")]

    operations = [migrations.RunPython(isi, migrations.RunPython.noop)]
