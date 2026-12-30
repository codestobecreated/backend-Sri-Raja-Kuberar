"""The questions get a topic and Tamil, and answers that match online payment. A question changed or added by the temple stays, after the new ones."""
import json
from pathlib import Path

from django.db import migrations

SEED = Path(__file__).resolve().parents[1] / 'seed' / 'catalog.json'
SHIPPED = {
    "No. Choose the pooja, enter your details and send the request on WhatsApp. No account or OTP is needed.",
    "A video and photos of the pooja with your sankalpam are sent on WhatsApp. You can also track every stage on the Track Booking page.",
    "Select \"Shiva Gothram\" – it is the traditional default for devotees who do not know their gothram.",
    "Please ask us on WhatsApp. The temple office will tell you which payment options are available from your country.",
    "Prasadam is dispatched within 2 days after the pooja. You will get a courier tracking number on WhatsApp and SMS.",
    "Bookings can be cancelled before the booking cutoff date for a full refund. Please see the Refund & Cancellation Policy.",
    "You can call or WhatsApp the temple office on the number shown on this website, or visit us at the address on the Contact page, before you pay.",
}


def forwards(apps, schema_editor):
    CatalogItem = apps.get_model('temple', 'CatalogItem')
    rows = CatalogItem.objects.filter(collection='FAQS')
    old = [r.pk for r in rows if isinstance(r.data, list) and r.data[1] in SHIPPED]
    if not old:  # an empty database gets them from seed_catalog
        return
    rows.filter(pk__in=old).delete()
    questions = json.loads(SEED.read_text(encoding='utf-8'))['FAQS']
    for i, row in enumerate(rows.order_by('position', 'id')):
        row.position = len(questions) + i
        row.save()
    for i, item in enumerate(questions):
        CatalogItem.objects.get_or_create(collection='FAQS', slug=item['id'], defaults={'data': item, 'position': i})


class Migration(migrations.Migration):
    dependencies = [('temple', '0022_enquiry_mail')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
