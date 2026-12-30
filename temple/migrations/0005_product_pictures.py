"""Product photos are stored on the website now (frontend: public/images/products) instead of on Justdial.

The shipped photos of Triphala Choornam and Navalkottai Powder were interchanged; each gets its own. As in 0003, only
items that still have the shipped picture are changed.
"""
from django.db import migrations

JUSTDIAL, DHOOP = 'https://content.jdmagicbox.com/', 'https://images.unsplash.com/photo-1762541115443-'


def local(url, name):
    return f'/images/products/{name}.webp' if str(url or '').startswith((JUSTDIAL, DHOOP)) else url


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='PRODUCTS'):
        img = local(row.data.get('img'), row.slug)
        if img != row.data.get('img') and row.slug in SHIPPED:
            row.data = {**row.data, 'img': img}
            row.save()


SHIPPED = {
    'kandankathiri-lehyam', 'prasava-lehyam', 'n-pain-cure-oil', 'viralli-ghee', 'k-cure-capsule', 'viralli-liv-capsule',
    'kazhacchikkai-capsule', 'avarampoo-capsule', 'triphala-capsule', 'triphala-choornam', 'nellikkai-powder',
    'navalkottai-powder', 'maruthani-powder', 'mooligai-dhoopam',
}


class Migration(migrations.Migration):
    dependencies = [('temple', '0004_darshan_picture')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
