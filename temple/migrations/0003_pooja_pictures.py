"""Gives poojas, articles and the annadhanam cause their own pictures (frontend: public/images/pooja).

Only items that still have the picture shipped with the site are changed, so photos chosen by the temple stay.
"""
from django.db import migrations

UNSPLASH = 'https://images.unsplash.com/photo-'
FOOD, FIRE = UNSPLASH + '1767324672758-', UNSPLASH + '1630764883473-'
PICTURES = {  # (collection, id): (start of the shipped picture's address, new picture)
    ('POOJAS', 'kubera-lakshmi'): ('/images/temple/murugan-darshan.', 'kubera-lakshmi'),
    ('POOJAS', 'pradosham-abhishekam'): ('/images/temple/murugan-deepam.', 'pradosham'),
    ('POOJAS', 'annadhanam-archana'): (FOOD, 'annadhanam'),
    ('POOJAS', 'aarti-special'): ('/images/temple/murugan-deepam.', 'deepam'),
    ('POOJAS', 'kanakadhara-homam'): ('/images/temple/golden-vimanam.', 'homam'),
    ('DONATIONS', 'annadhanam'): (FOOD, 'annadhanam'),
    ('ARTICLES', 'why-pradosham'): ('/images/temple/murugan-deepam.', 'pradosham'),
    ('ARTICLES', 'annadhanam'): (FOOD, 'annadhanam'),
    ('ARTICLES', 'kubera-worship'): ('/images/temple/murugan-darshan.', 'kubera-lakshmi'),
    ('EVENTS', 'lakshmi-homam'): (FIRE, 'homam'),
}


def forwards(apps, schema_editor):
    Item = apps.get_model('temple', 'CatalogItem')
    for (collection, slug), (shipped, picture) in PICTURES.items():
        for row in Item.objects.filter(collection=collection, slug=slug):
            if str(row.data.get('img', '')).startswith(shipped):
                row.data = {**row.data, 'img': f'/images/pooja/{picture}.webp'}
                row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0002_remove_demo_content')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
