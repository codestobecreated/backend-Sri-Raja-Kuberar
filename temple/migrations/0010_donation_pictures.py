"""Photos of three shipped donation causes (frontend: public/images/donate); a photo set by the temple stays."""
from django.db import migrations

SHIPPED = {  # id: the photo it had
    'bricks': '/images/temple/temple-exterior.jpg',
    'goshala': 'https://images.unsplash.com/photo-1546722228-7baeca4bd0b3?auto=format&fit=crop&w=800&q=70',
    'education': '/images/temple/temple-street.jpg',
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='DONATIONS', slug__in=SHIPPED):
        if row.data.get('img') == SHIPPED[row.slug]:
            row.data = {**row.data, 'img': f'/images/donate/{row.slug}.webp'}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0009_donation_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
