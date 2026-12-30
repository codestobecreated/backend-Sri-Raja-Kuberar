"""Tamil names and descriptions of the three shipped events; texts written by the temple stay.

The pooja "Special Darshan (VIP)" is hidden: darshan is booked on its own page, with one count of places.
"""
from django.db import migrations

TEXTS = {  # id: added fields
    'brahmotsavam': {'ta': 'பிரம்மோற்சவம் 2027',
        'desc': 'The great yearly festival of the temple, held for Lord Murugan. Come with your family.',
        'desc_ta': 'முருகப்பெருமானுக்கு ஆண்டுதோறும் நடக்கும் பெருவிழா. குடும்பத்துடன் வாருங்கள்.'},
    'kumbabishekam': {'ta': 'மகா கும்பாபிஷேகம்',
        'desc': 'The consecration of the temple. Holy water from the yagasala is poured over the kalasams of the gopuram.',
        'desc_ta': 'கோவிலின் குடமுழுக்கு. யாகசாலையில் பூஜித்த புனித நீர் கோபுரக் கலசங்களுக்கு ஊற்றப்படும்.'},
    'lakshmi-homam': {'ta': 'ஸ்ரீ மகாலட்சுமி குபேர ஹோமம்',
        'desc': 'Sit at the homam yourself; the sankalpam is made in your name.',
        'desc_ta': 'நீங்களே ஹோமத்தில் அமரலாம்; உங்கள் பெயரில் சங்கல்பம் செய்யப்படும்.'},
}
ITEMS_TA = ['ருத்ராட்ச மாலை', 'திருநீறு', 'யாக பிரசாதம், ரட்சை']


def forwards(apps, schema_editor):
    Item = apps.get_model('temple', 'CatalogItem')
    for row in Item.objects.filter(collection='EVENTS', slug__in=TEXTS):
        if not row.data.get('desc'):
            row.data = {**TEXTS[row.slug], **row.data}
            row.save()
    for row in Item.objects.filter(collection='DAKSHINAI'):
        if len(row.data.get('items') or []) == len(ITEMS_TA):
            row.data = {'items_ta': ITEMS_TA, **row.data}
            row.save()
    Item.objects.filter(collection='POOJAS', slug='special-darshan').update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [('temple', '0010_donation_pictures')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
