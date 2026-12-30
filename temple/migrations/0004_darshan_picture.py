"""Gives Special Darshan its own picture, unless the temple has already chosen another photo (see 0003)."""
from django.db import migrations

SHIPPED, PICTURE = '/images/temple/temple-exterior.', '/images/pooja/darshan.webp'


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='POOJAS', slug='special-darshan'):
        if str(row.data.get('img', '')).startswith(SHIPPED):
            row.data = {**row.data, 'img': PICTURE}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0003_pooja_pictures')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
