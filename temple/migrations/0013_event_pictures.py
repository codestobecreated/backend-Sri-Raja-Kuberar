"""Photos of two shipped events (frontend: public/images/events); a photo set by the temple stays."""
from django.db import migrations

PICTURES = {'brahmotsavam': 'brahmotsavam-ther', 'kumbabishekam': 'kumbabishekam'}
SHIPPED = {  # id: the photo it had
    'brahmotsavam': '/images/temple/golden-vimanam.jpg',
    'kumbabishekam': '/images/temple/gopuram.jpg',
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='EVENTS', slug__in=SHIPPED):
        if row.data.get('img') == SHIPPED[row.slug]:
            row.data = {**row.data, 'img': f'/images/events/{PICTURES[row.slug]}.webp'}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0012_subscriptions_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
