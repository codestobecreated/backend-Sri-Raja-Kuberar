"""Photo of the shipped Navagraha pooja (frontend: public/images/pooja); a photo set by the temple stays."""
from django.db import migrations

BEFORE, AFTER = '/images/temple/temple-name-board.jpg', '/images/pooja/navagraha.webp'


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='POOJAS', slug='navagraha-shanti'):
        if row.data.get('img') == BEFORE:
            row.data = {**row.data, 'img': AFTER}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0014_membership')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
