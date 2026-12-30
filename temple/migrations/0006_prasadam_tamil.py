"""Tamil names and contents of the three shipped prasadam items; texts changed by the temple stay."""
from django.db import migrations

TEXTS = {  # id: ((shipped name, Tamil), (shipped contents, Tamil))
    'p-full': (('Full Prasadam Kit', 'முழு பிரசாதத் தொகுப்பு'),
               ('Vibhuti, kumkum, raksha, dry fruit prasadam, photo of deity', 'விபூதி, குங்குமம், ரட்சை, உலர் பழ பிரசாதம், சுவாமி படம்')),
    'p-mini': (('Mini Prasadam', 'சிறிய பிரசாதம்'), ('Vibhuti, kumkum, raksha', 'விபூதி, குங்குமம், ரட்சை')),
    'p-laddu': (('Laddu Prasadam (4 pcs)', 'லட்டு பிரசாதம் (4)'),
                ('Ghee laddu prepared in temple kitchen', 'கோவில் மடப்பள்ளியில் செய்த நெய் லட்டு')),
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='PRASADAM', slug__in=TEXTS):
        (name, name_ta), (items, items_ta) = TEXTS[row.slug]
        data = dict(row.data)
        if data.get('name') == name:
            data.setdefault('ta', name_ta)
        if data.get('items') == items:
            data.setdefault('items_ta', items_ta)
        if data != row.data:
            row.data = data
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0005_product_pictures')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
