"""Tamil names and benefits of the shipped memberships. A plan whose benefits were changed gets only the name."""
from django.db import migrations

# id: (benefits as shipped, Tamil name, benefits in Tamil)
PLANS = {
    'devotee': (
        ['Name archana on your birthday', 'Monthly newsletter', '5% off all poojas'],
        'பக்தர்',
        ['உங்கள் பிறந்தநாளில் உங்கள் பெயரில் அர்ச்சனை', 'மாதாந்திர செய்தி மடல்', 'அனைத்துப் பூஜைகளுக்கும் 5% தள்ளுபடி'],
    ),
    'patron': (
        ['Everything in Devotee', 'Pournami archana every month', 'Prasadam by post quarterly', '10% off all poojas'],
        'புரவலர்',
        ['பக்தர் திட்டத்தில் உள்ள அனைத்தும்', 'ஒவ்வொரு மாதமும் பௌர்ணமி அர்ச்சனை', 'மூன்று மாதத்திற்கு ஒருமுறை அஞ்சலில் பிரசாதம்', 'அனைத்துப் பூஜைகளுக்கும் 10% தள்ளுபடி'],
    ),
    'trustee': (
        ['Lifetime archana on family nakshatras', 'Name on donor wall', 'Invitation to Kumbabishekam & festivals', '15% off all poojas'],
        'கௌரவ அறங்காவலர்',
        ['குடும்பத்தினர் நட்சத்திர நாட்களில் வாழ்நாள் அர்ச்சனை', 'நன்கொடையாளர் பலகையில் பெயர்', 'கும்பாபிஷேகம், திருவிழாக்களுக்கு அழைப்பு', 'அனைத்துப் பூஜைகளுக்கும் 15% தள்ளுபடி'],
    ),
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='MEMBERSHIP', slug__in=PLANS):
        perks, name, perks_ta = PLANS[row.slug]
        new = {'ta': name, **({'perks_ta': perks_ta} if row.data.get('perks') == perks else {})}
        row.data = {**new, **row.data}
        row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0023_faqs_by_topic')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
