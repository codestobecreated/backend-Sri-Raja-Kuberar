"""Picture of Goddess Varahi for the Salem temple, where it still has the drawing."""
from django.db import migrations


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='TEMPLES', slug='varahi-salem'):
        if row.data.get('img') == '/assets/temple-fallback.svg':
            row.data = {**row.data, 'img': '/images/temple/varahi.webp'}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0019_temple_place_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
