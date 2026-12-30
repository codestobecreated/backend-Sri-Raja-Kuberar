"""The discount on poojas that the shipped memberships promise, as a number the server can use."""
from django.db import migrations

OFF = {'devotee': ('5% off all poojas', 5), 'patron': ('10% off all poojas', 10), 'trustee': ('15% off all poojas', 15)}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='MEMBERSHIP', slug__in=OFF):
        text, percent = OFF[row.slug]
        if text in (row.data.get('perks') or []) and 'off' not in row.data:
            row.data = {**row.data, 'off': percent}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0024_membership_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
