"""Place and deity of the shipped temples in Tamil too, where the temple has not changed them."""
from django.db import migrations

TEXTS = {
    'poonamallee': [('city', 'Poonamallee, Chennai', 'பூந்தமல்லி, சென்னை'), ('deity', 'Murugan', 'முருகப்பெருமான்')],
    'varahi-salem': [('city', 'Salem', 'சேலம்'), ('deity', 'Varahi', 'வாராஹி அம்மன்')],
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='TEMPLES', slug__in=TEXTS):
        new = {f'{key}_ta': tamil for key, english, tamil in TEXTS[row.slug] if row.data.get(key) == english}
        row.data = {**new, **row.data}
        row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0018_temple_history_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
