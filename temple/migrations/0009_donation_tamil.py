"""Tamil descriptions of the four shipped donation causes; texts changed by the temple stay."""
from django.db import migrations

TEXTS = {  # id: (shipped text, Tamil)
    'annadhanam': ('The provider of food is the provider of life. Sponsor meals for devotees.',
        'உணவு கொடுத்தவர் உயிர் கொடுத்தவர். பக்தர்களுக்கு உணவு வழங்க உதவுங்கள்.'),
    'bricks': ('Each brick you donate becomes part of the temple forever.',
        'நீங்கள் தரும் ஒவ்வொரு செங்கல்லும் என்றென்றும் கோவிலின் ஒரு பகுதியாகும்.'),
    'goshala': ('Feed and care for the temple cows.',
        'கோவில் பசுக்களுக்கு உணவும் பராமரிப்பும்.'),
    'education': ("Support Swamigal's mission of educating poor children.",
        'ஏழைக் குழந்தைகளுக்குக் கல்வி அளிக்கும் சுவாமிகளின் பணிக்கு உதவுங்கள்.'),
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='DONATIONS', slug__in=TEXTS):
        text, tamil = TEXTS[row.slug]
        if row.data.get('desc') == text and not row.data.get('desc_ta'):
            row.data = {**row.data, 'desc_ta': tamil}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0008_prasadam_pictures')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
