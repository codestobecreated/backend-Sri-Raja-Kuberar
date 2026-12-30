"""Takes the sample content of the first release off the website.

Only items still identical to the shipped samples are touched, and they are hidden (is_active=False), not
deleted, so anything the temple has edited stays. Devotee sign-ins made while the fixed demo OTP was
accepted are ended, because anyone could have made them; bookings and profiles are kept.
"""
from django.contrib.sessions.backends.db import SessionStore
from django.db import migrations

SAMPLE_REVIEWS = {('Lakshmi R.', 'Chennai'), ('Karthik S.', 'Singapore'), ('Meena V.', 'Coimbatore'),
                  ('Arun P.', 'Dubai'), ('Revathi K.', 'Bengaluru')}
SAMPLE_STREAMS = {'Sahasra Chandi Maha Yagna – Day 12', 'Pradosham Abhishekam', 'Karthigai Deepam Maha Aarti'}
FAQS = {
    'No. Guest checkout only needs your name, mobile number and an OTP. You can create an account later to save family profiles.':
        'No. Choose the pooja, enter your details and send the request on WhatsApp. No account or OTP is needed.',
    'Yes. We accept USD, SGD, MYR and AED through Razorpay International / Stripe, in addition to UPI, cards and netbanking.':
        'Please ask us on WhatsApp. The temple office will tell you which payment options are available from your country.',
    'Yes. The temple authorization letter is displayed on every temple page. Payments go directly to the trust account.':
        'You can call or WhatsApp the temple office on the number shown on this website, or visit us at the address on the Contact page, before you pay.',
}


def forwards(apps, schema_editor):
    Item = apps.get_model('temple', 'CatalogItem')
    for row in Item.objects.filter(collection__in=['REVIEWS', 'LIVE', 'FAQS', 'SITE']):
        d = row.data
        if row.collection == 'REVIEWS' and (d.get('name'), d.get('city')) in SAMPLE_REVIEWS:
            row.is_active = False
        elif row.collection == 'LIVE' and d.get('title') in SAMPLE_STREAMS:
            row.is_active = False
        elif row.collection == 'FAQS' and d[1] in FAQS:
            row.data = [d[0], FAQS[d[1]]]
        elif row.collection == 'SITE' and str(d.get('email', '')).endswith('@example.com'):
            row.data = {**d, 'email': ''}
        else:
            continue
        row.save()

    Session = apps.get_model('sessions', 'Session')
    signed_in = [s.pk for s in Session.objects.all() if 'devotee_id' in SessionStore().decode(s.session_data)]
    for pk in signed_in:
        Session.objects.filter(pk=pk).delete()


class Migration(migrations.Migration):
    dependencies = [('temple', '0001_initial'), ('sessions', '0001_initial')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
