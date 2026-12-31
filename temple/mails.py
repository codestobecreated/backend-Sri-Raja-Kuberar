"""Mails about an enquiry (an alert to the temple office, a thank-you to the devotee), the code for a new password and the receipt of a donation. Off until GMAIL_APP_PASSWORD is in .env.

The texts are in temple/templates/mail. The address in the form can be anybody's, so the thank-you repeats nothing
that was typed freely (a stranger could send advertising in the temple's name), and only a few go out per address.
"""
import logging
import re
import smtplib
import threading
from datetime import date, datetime, timedelta
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import connection as database
from django.template.loader import render_to_string
from django.utils import timezone

from .models import CatalogItem, ContactMessage, SiteSetting

from .rules import IST

log = logging.getLogger(__name__)
LOGO = Path(__file__).parent / 'templates' / 'mail' / 'logo.png'
THANKS_PER_DAY = 2     # to one address
MAILS_PER_HOUR = 60    # more enquiries than this in an hour are not real; they are still saved
# What can be chosen in the form (frontend: src/features/contact/EnquiryForm.jsx)
TOPICS = {
    'Pooja booking': 'பூஜை பதிவு', 'Prasadam and orders': 'பிரசாதம், ஆர்டர்', 'Donation': 'நன்கொடை',
    'Payment and refund': 'கட்டணம், பணம் திரும்ப', 'Membership': 'உறுப்பினர்', 'Something else': 'வேறு',
}


def mails_on():
    return bool(settings.EMAIL_HOST_PASSWORD)


def is_email(value):
    try:
        validate_email(value)
    except ValidationError:
        return False
    return True


def enquiry_received(enquiry):
    """Sends the mails in the background, so that nobody waits for Gmail. Returns whether the devotee gets one."""
    if not mails_on():
        return False
    now = timezone.now()
    if ContactMessage.objects.filter(created_at__gte=now - timedelta(hours=1)).count() > MAILS_PER_HOUR:
        return False
    same = ContactMessage.objects.filter(email__iexact=enquiry.email, created_at__gte=now - timedelta(days=1)).count()
    thanks = is_email(enquiry.email) and same <= THANKS_PER_DAY
    in_background(send_enquiry_mails, enquiry, thanks)
    return thanks


def in_background(work, *args):
    def run():
        try:
            work(*args)
        except Exception:
            log.exception('Mail')
        finally:
            database.close()
    threading.Thread(target=run).start()


def send_enquiry_mails(enquiry, thanks):
    """What happened is written on the enquiry (Django admin → Contact messages → Mail)."""
    notes = []
    jobs = [('alert', alert_mail)] + ([('thank-you', thanks_mail)] if thanks else [])
    for label, build in jobs:
        try:
            build(enquiry).send()
            notes.append(f'{label} sent')
        except smtplib.SMTPAuthenticationError:
            log.error('Gmail refused GMAIL_ADDRESS / GMAIL_APP_PASSWORD')
            notes = ['Gmail refused the App Password']
            break
        except Exception as e:  # the enquiry is saved; a mail that fails must not lose the other one
            log.exception('Enquiry mail: %s', label)
            notes.append(f'{label} failed: {type(e).__name__}')
    ContactMessage.objects.filter(pk=enquiry.pk).update(mail=', '.join(notes)[:200])


# ---------------------------------------------------------------- the two mails
def one_line(text):
    return ' '.join(str(text or '').split())


def greeting_name(name):
    """The name as typed, or '' if it is not just a name (a link, a phone number …)."""
    name = one_line(name)
    return '' if len(name) > 50 or re.search(r'\d|[/@:<>]|www|\w{2,}\.\w{2,}', name) else name


def whatsapp_number(mobile):
    digits = re.sub(r'\D', '', mobile)
    return f'91{digits}' if len(digits) == 10 else digits


def is_tamil(enquiry):
    return enquiry.data.get('lang') == 'ta'


def site():
    row = CatalogItem.objects.filter(collection='SITE').first()
    return row.data if row else {}


def thanks_mail(enquiry):
    ta, temple = is_tamil(enquiry), site()
    topic = enquiry.subject if enquiry.subject in TOPICS else ''
    name = temple.get('name_ta' if ta else 'name', '')
    subject = f'உங்கள் செய்தி கிடைத்தது | {name}' if ta else f'We have received your message | {name}'
    return build('thanks', subject, [enquiry.email], [settings.ENQUIRY_EMAIL], {
        'ta': ta, 'site': temple, 'temple': name, 'name': greeting_name(enquiry.name),
        'mobile': re.sub(r'[^\d+ ]', '', enquiry.mobile), 'topic': TOPICS.get(topic) if ta else topic, 'at': enquiry.created_at})


def alert_mail(enquiry):
    ta, temple = is_tamil(enquiry), site()
    reply_to = [enquiry.email] if is_email(enquiry.email) else []
    if ta:
        reply = f'வணக்கம் {one_line(enquiry.name)}, {temple.get("name_ta", "")}. எங்களுக்கு எழுதியதற்கு நன்றி. உங்கள் செய்தி கிடைத்தது.'
    else:
        reply = f'Vanakkam {one_line(enquiry.name)}, this is {temple.get("name", "")}. Thank you for writing to us. We have received your message.'
    subject = f'New enquiry: {one_line(enquiry.subject) or "Website"} | {one_line(enquiry.name) or enquiry.mobile}'
    return build('alert', subject[:200], [settings.ENQUIRY_EMAIL], reply_to, {
        'site': temple, 'temple': temple.get('name', ''), 'enquiry': enquiry, 'whatsapp': whatsapp_number(enquiry.mobile), 'reply': reply, 'can_mail': bool(reply_to)})


def password_code(devotee, code, lang):
    in_background(lambda: password_mail(devotee, code, lang).send())


def password_mail(devotee, code, lang):
    ta, temple = lang == 'ta', site()
    name = temple.get('name_ta' if ta else 'name', '')
    subject = f'புதிய கடவுச்சொல்லுக்கான குறியீடு | {name}' if ta else f'Your code for a new password | {name}'
    return build('password', subject, [devotee.email], [settings.ENQUIRY_EMAIL], {
        'ta': ta, 'site': temple, 'temple': name, 'name': greeting_name(devotee.name), 'code': code})


def donation_paid(rec):
    """The receipt, to the address given with the donation. The devotee can open the same receipt on the website."""
    if mails_on() and is_email(str(rec.data.get('email') or '').strip()):
        in_background(lambda: receipt_mail(rec.data).send())


def certificate_date(paid_at):
    """By when the trust gives the certificate (Form 114): 31 May after the financial year of the donation"""
    day = timezone.localtime(datetime.fromisoformat(paid_at), IST)
    return date(day.year + (day.month >= 4), 5, 31)


def receipt_mail(d):
    ta, temple = d.get('lang') == 'ta', site()
    row = SiteSetting.objects.filter(key='trust').first()
    trust, name = (row.value if row and isinstance(row.value, dict) else {}), temple.get('name_ta' if ta else 'name', '')
    subject = f'நன்கொடை ரசீது {d["id"]} | {name}' if ta else f'Donation receipt {d["id"]} | {name}'
    paid = d.get('paidAt') or d.get('created')
    return build('receipt', subject, [d['email'].strip()], [settings.ENQUIRY_EMAIL], {
        'ta': ta, 'site': temple, 'temple': name, 'name': greeting_name(d.get('name')), 'd': d, 'amount': f'{d["amount"]:,}', 'trust': trust,
        'approved': bool(trust.get('approval') and trust.get('pan')), 'at': timezone.localtime(datetime.fromisoformat(paid), IST), 'certificate': certificate_date(paid)})


def build(template, subject, to, reply_to, context):
    mail = EmailMultiAlternatives(subject, render_to_string(f'mail/{template}.txt', context).strip(), settings.DEFAULT_FROM_EMAIL,
                                  to, reply_to=reply_to, connection=get_connection(), headers={'Auto-Submitted': 'auto-generated'})
    mail.mixed_subtype = 'related'  # the logo belongs to the text, it is not an attachment
    mail.attach_alternative(render_to_string(f'mail/{template}.html', context), 'text/html')
    logo = MIMEImage(LOGO.read_bytes())
    logo.add_header('Content-ID', '<logo>')
    logo.add_header('Content-Disposition', 'inline', filename='logo.png')
    mail.attach(logo)
    return mail
