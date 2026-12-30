"""The temple's email address, where none has been entered yet."""
from django.db import migrations


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='SITE'):
        if not row.data.get('email') or '@example.' in row.data['email']:
            row.data = {**row.data, 'email': 'navapasanamurugarkoil@gmail.com'}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0020_varahi_picture')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
