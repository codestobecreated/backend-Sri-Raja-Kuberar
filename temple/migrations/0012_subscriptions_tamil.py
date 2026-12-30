"""How often each shipped subscription plan is performed, in both languages; texts changed by the temple stay."""
from django.db import migrations

TWICE, ONCE = ('Twice a month', 'Twice a month', 'மாதம் இருமுறை'), ('Monthly', 'Once a month', 'மாதம் ஒருமுறை')
TEXTS = {  # id: (shipped text, new text, Tamil)
    'pradosham': TWICE, 'sashti': TWICE, 'pournami': ONCE, 'amavasai': ONCE,
    'all': ('Monthly', 'Six times a month', 'மாதம் ஆறு முறை'),
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='SUB_PLANS', slug__in=TEXTS):
        shipped, text, tamil = TEXTS[row.slug]
        if row.data.get('per') == shipped and not row.data.get('per_ta'):
            row.data = {**row.data, 'per': text, 'per_ta': tamil}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0011_events_tamil')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
