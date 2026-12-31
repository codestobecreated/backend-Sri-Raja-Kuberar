"""Photos that were still loaded from Google Maps, whose links stop working after a while, become the ones on our own server.

The live site was set up with those links, so the earlier picture migrations did not recognise them. Any other photo stays.
"""
from django.db import migrations

EXPIRED = ('https://lh3.googleusercontent.com/gps-cs-s/', 'https://lh3.googleusercontent.com/grass-cs/')
PICTURES = {  # (collection, id): the picture shipped with the site, in frontend/public/images
    ('ARTICLES', 'sthala-puranam'): 'temple/gopuram.jpg',
    ('ARTICLES', 'why-pradosham'): 'pooja/pradosham.webp',
    ('ARTICLES', 'kubera-worship'): 'pooja/kubera-lakshmi.webp',
    ('DONATIONS', 'bricks'): 'donate/bricks.webp',
    ('DONATIONS', 'education'): 'donate/education.webp',
    ('EVENTS', 'brahmotsavam'): 'events/brahmotsavam-ther.webp',
    ('EVENTS', 'kumbabishekam'): 'events/kumbabishekam.webp',
    ('POOJAS', 'sashti-abhishekam'): 'temple/murugan-darshan.jpg',
    ('POOJAS', 'kubera-lakshmi'): 'pooja/kubera-lakshmi.webp',
    ('POOJAS', 'pradosham-abhishekam'): 'pooja/pradosham.webp',
    ('POOJAS', 'navagraha-shanti'): 'pooja/navagraha.webp',
    ('POOJAS', 'aarti-special'): 'pooja/deepam.webp',
    ('POOJAS', 'kanakadhara-homam'): 'pooja/homam.webp',
    ('PRODUCTS', 'navapashana-vel'): 'temple/murugan-darshan.jpg',
    ('PRODUCTS', 'navapashana-pendant'): 'temple/golden-vimanam.jpg',
    ('TEMPLES', 'poonamallee'): 'temple/gopuram.jpg',
    ('TEMPLES', 'varahi-salem'): 'temple/varahi.webp',
}


def forwards(apps, schema_editor):
    Item = apps.get_model('temple', 'CatalogItem')
    for (collection, slug), picture in PICTURES.items():
        for row in Item.objects.filter(collection=collection, slug=slug):
            if str(row.data.get('img', '')).startswith(EXPIRED):
                row.data = {**row.data, 'img': f'/images/{picture}'}
                row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0028_reviews')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
