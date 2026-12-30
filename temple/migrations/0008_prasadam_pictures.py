"""Photos of the three shipped prasadam items (frontend: public/images/products); a photo set by the temple stays."""
from django.db import migrations

PICTURES = {'p-full': 'prasadam-full', 'p-mini': 'prasadam-mini', 'p-laddu': 'prasadam-laddu'}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='PRASADAM', slug__in=PICTURES):
        if not row.data.get('img'):
            row.data = {**row.data, 'img': f'/images/products/{PICTURES[row.slug]}.webp'}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0007_hospital_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
