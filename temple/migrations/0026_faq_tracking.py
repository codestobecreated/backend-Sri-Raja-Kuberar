"""A booking can now be tracked on any device: the answer in the FAQ says so."""
from django.db import migrations

OLD = 'Enter your request ID or mobile number on the tracking page, on the phone or computer you booked with. On another device, send us the request ID on WhatsApp.'
NEW = {
    'a': 'On the tracking page. The phone or computer you booked with shows it at once. On another one, enter the request ID and the mobile number you booked with.',
    'a_ta': 'பதிவின் நிலை பக்கத்தில். பதிவு செய்த மொபைல் அல்லது கணினியில் உடனே தெரியும். வேறு சாதனத்தில் கோரிக்கை எண்ணையும், பதிவு செய்த மொபைல் எண்ணையும் கொடுங்கள்.',
}


def forwards(apps, schema_editor):
    for row in apps.get_model('temple', 'CatalogItem').objects.filter(collection='FAQS', slug='track'):
        if row.data.get('a') == OLD:
            row.data = {**row.data, **NEW}
            row.save()


class Migration(migrations.Migration):
    dependencies = [('temple', '0025_membership_discount')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
