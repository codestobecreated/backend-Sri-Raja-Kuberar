"""Rules a visitor's browser must not be able to get around. Run: python manage.py test"""
import hashlib
import hmac
import json
from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.core import mail
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from . import gateways, mails, rules
from .models import RECORD_MODELS, CatalogItem, ContactMessage, Devotee, OtpCode, SiteSetting

LIVE = {'DEBUG': False, 'RK_DEMO_OTP': '', 'RK_STAFF_MOBILES': ['9000000001']}


@override_settings(**LIVE)
class RulesTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_catalog', stdout=StringIO())

    def setUp(self):
        self.day = (rules.today() + timedelta(days=5)).isoformat()

    def post(self, path, data):
        return self.client.post('/api/' + path, json.dumps(data), content_type='application/json')

    def save(self, key, **item):
        return self.post('records/' + key, {'upsert': [item]}).json()

    def booking(self, ref='RK1', **extra):
        return self.save('bookings', **{'id': ref, 'pooja': 'sashti-abhishekam', 'pkg': 'Single', 'date': self.day,
                                        'prasadam': True, 'mobile': '9000000009', **extra})

    def sign_in_staff(self):
        self.post('auth/otp', {'mobile': '9000000001'})
        code = OtpCode.objects.filter(mobile='9000000001').first().code
        return self.post('auth/verify', {'mobile': '9000000001', 'code': code})

    # ---- what the Next.js site reads
    def test_catalog(self):
        data = self.client.get('/api/catalog').json()
        self.assertTrue(any(p['id'] == 'sashti-abhishekam' for p in data['lists']['POOJAS']))
        self.assertIn('phoneRaw', data['objects']['SITE'])

    def test_article_keeps_its_earlier_titles(self):
        item = CatalogItem.objects.get(collection='ARTICLES', slug='annadhanam')
        first = item.data['title']
        for title in ('Second', 'Second', 'Third'):
            # saved from the admin: the whole JSON is typed in, without old_titles
            item.data = {'id': 'annadhanam', 'title': title}
            item.save()
        self.assertEqual(item.data['old_titles'], [first, 'Second'])
        item.data = {**item.data, 'title': first}
        item.save()
        self.assertEqual(CatalogItem.objects.get(pk=item.pk).data['old_titles'], ['Second', 'Third'])

    def test_poojas_products_and_temples_keep_their_earlier_names(self):
        for collection in ('POOJAS', 'PRODUCTS', 'TEMPLES'):
            item = CatalogItem.objects.filter(collection=collection).first()
            first = item.data['name']
            item.data = {**item.data, 'name': 'New name'}
            item.save()
            self.assertEqual(item.data['old_titles'], [first])

    def test_enquiry_needs_a_message_and_a_way_to_reply(self):
        def send(**data):
            return self.client.post('/api/contact', data, content_type='application/json').status_code
        self.assertEqual(send(name='Devi', mobile='9000000009'), 400)
        self.assertEqual(send(name='Devi', message='Vanakkam'), 400)
        self.assertEqual(send(name='Devi', message='Vanakkam', mobile='90000 00009', subject='Donation'), 200)
        self.assertEqual(ContactMessage.objects.get().subject, 'Donation')

    @override_settings(EMAIL_HOST_PASSWORD='x', ENQUIRY_EMAIL='office@temple.test')
    @patch('temple.mails.in_background', lambda work, *args: work(*args))
    def test_enquiry_mails(self):
        def send(**data):
            mail.outbox.clear()
            return self.post('contact', {'name': 'S. Devi', 'mobile': '9000000009', 'subject': 'Donation', 'message': 'Cheap <b>pills</b> at spam.test', **data}).json()['thanks']
        self.assertTrue(send(email='devi@home.test'))
        alert, thanks = mail.outbox
        self.assertEqual((alert.to, alert.reply_to, thanks.to), (['office@temple.test'], ['devi@home.test'], ['devi@home.test']))
        html, thanks_html = alert.alternatives[0][0], thanks.alternatives[0][0]
        self.assertIn('Cheap &lt;b&gt;pills', html)
        self.assertIn('wa.me/919000000009?text=Vanakkam%20S.%20Devi', html)
        self.assertIn('Vanakkam S. Devi', thanks_html)
        self.assertNotIn('pills', thanks_html + thanks.body)  # nothing typed freely goes to an address that may be a stranger's
        self.assertEqual(ContactMessage.objects.first().mail, 'alert sent, thank-you sent')
        self.assertTrue(send(email='devi@home.test', lang='ta', name='Win at spam.test'))
        self.assertIn('வணக்கம்,', mail.outbox[1].body)
        self.assertIn('நன்கொடை', mail.outbox[1].body)
        self.assertFalse(send(email='devi@home.test'))  # the third one on the same day
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(send(email='not an address', name='A\nBcc: x@y.test'))
        self.assertEqual((len(mail.outbox), mail.outbox[0].reply_to), (1, []))

    def test_no_enquiry_mails_without_the_app_password(self):
        with override_settings(EMAIL_HOST_PASSWORD=''):
            got = self.post('contact', {'message': 'Vanakkam', 'email': 'devi@home.test'}).json()
        self.assertEqual((got, len(mail.outbox)), ({'ok': True, 'thanks': False}, 0))

    @override_settings(EMAIL_HOST_PASSWORD='x')
    @patch('temple.mails.in_background', lambda work, *args: work(*args))
    def test_enquiry_is_kept_when_a_mail_fails(self):
        with patch('temple.mails.EmailMultiAlternatives.send', side_effect=OSError), self.assertLogs('temple.mails'):
            self.assertTrue(self.post('contact', {'message': 'Vanakkam', 'mobile': '9000000009'}).json()['ok'])
        self.assertEqual(ContactMessage.objects.get().mail, 'alert failed: OSError')

    def test_tracking_needs_the_id_and_the_mobile_number(self):
        cache.clear()
        self.booking(contact='Devi', members=[{'name': 'Devi'}], address={'line': '1 Car St'})
        self.save('orders', id='OD1', mobile='9000000009', items=[{'id': 'triphala-choornam', 'qty': 2}])
        other = self.client_class()

        def track(ref, mobile='+91 90000 00009'):
            return other.post('/api/track', {'id': ref, 'mobile': mobile}, content_type='application/json')
        got = track('rk1 ').json()
        self.assertEqual((got['kind'], got['item']['id'], got['item']['paid'], got['item']['status']), ('bookings', 'RK1', False, 0))
        self.assertFalse({'mobile', 'contact', 'members', 'address', 'amount', 'email'} & set(got['item']))
        self.assertEqual(track('OD1').json()['item']['items'], [{'id': 'triphala-choornam', 'name': 'Triphala Choornam', 'qty': 2}])
        self.assertEqual((track('RK1', '9000000008').status_code, track('RK1', '').status_code), (404, 404))
        self.assertEqual([track(f'RK{n}').status_code for n in range(10, 21)], [404] * 10 + [429])
        self.assertEqual(track('RK1').status_code, 429)  # guessing does not go on after a hit
        cache.clear()

    def test_state_shows_a_visitor_only_their_own_records(self):
        self.booking()
        mine = self.client.get('/api/state')
        self.assertIn('no-store', mine['Cache-Control'])
        self.assertEqual([b['id'] for b in mine.json()['records']['bookings']], ['RK1'])
        other = self.client_class().get('/api/state').json()
        self.assertEqual(other['records']['bookings'], [])
        self.assertEqual(other['seats']['bookings'], {f'sashti-abhishekam|{self.day}': 1})

    # ---- price and status
    def test_server_sets_price_and_unpaid_status(self):
        got = self.booking(amount=1, paid=True, status=5, courier={'no': 'X'})['items']['RK1']
        self.assertEqual((got['amount'], got['paid'], got['status'], 'courier' in got), (451 + 99, False, 0, False))

    def test_coupon(self):
        self.assertEqual(self.booking(coupon='first15')['items']['RK1']['amount'], 451 + 99 - 68)
        self.assertIn('not valid', self.booking('RK2', coupon='RKREF9999')['errors']['RK2'])

    def test_visitor_cannot_change_or_delete_a_saved_booking(self):
        self.booking()
        self.booking(paid=True, amount=1, status=5)
        self.post('records/bookings', {'delete': ['RK1']})
        data = RECORD_MODELS['bookings'].objects.get(ref='RK1').data
        self.assertEqual((data['paid'], data['amount'], data['status']), (False, 550, 0))

    def test_order_total_comes_from_the_catalog(self):
        got = self.save('orders', id='OD1', amount=1, items=[{'id': 'triphala-choornam', 'qty': 2, 'price': 1}])
        self.assertEqual(got['items']['OD1']['amount'], 240 + 79)
        self.assertIn('OD2', self.save('orders', id='OD2', items=[{'id': 'triphala-choornam', 'qty': -5}])['errors'])

    def test_subscription_starts_only_after_staff_confirm(self):
        got = self.save('subs', id='SB1', plan='Sashti Archana', price=1, active=True)['items']['SB1']
        self.assertEqual((got['price'], got['active']), (201, False))
        got = self.save('subs', id='SB1', plan='Sashti Archana', active=True)['items']['SB1']
        self.assertFalse(got['active'])

    # ---- seats
    def test_full_date_and_cancelled_seat(self):
        CatalogItem.objects.filter(slug='sashti-abhishekam').update(
            data={**CatalogItem.objects.get(slug='sashti-abhishekam').data, 'capacity': 1})
        self.booking()
        self.assertIn('full', self.booking('RK2')['errors']['RK2'])
        self.assertIn(f'"sashti-abhishekam|{self.day}": 1', self.client.get('/api/state.js').content.decode())
        row = RECORD_MODELS['bookings'].objects.get(ref='RK1')
        row.data = {**row.data, 'cancelled': True}
        row.save()
        self.assertEqual(self.booking('RK2')['saved'], ['RK2'])

    def test_past_date(self):
        self.assertIn('passed', self.booking(date='2020-01-01')['errors']['RK1'])

    def test_darshan_slot_counts_persons(self):
        t = {'date': self.day, 'slot': '06:30 AM', 'type': 'vip', 'persons': 10}
        self.assertEqual(self.save('darshan', id='DS1', **t)['items']['DS1']['amount'], 5000)
        self.save('darshan', id='DS2', **t)
        self.save('darshan', id='DS3', **t)
        self.assertIn('DS4', self.save('darshan', id='DS4', **{**t, 'persons': 1})['errors'])

    def test_darshan_closed_date_and_unknown_slot(self):
        t = {'date': self.day, 'slot': '06:30 AM', 'type': 'special', 'persons': 1}
        self.assertIn('DS1', self.save('darshan', id='DS1', **{**t, 'slot': '03:00 AM'})['errors'])
        SiteSetting.objects.create(key='darshanClosed', value=[self.day])
        self.assertIn('no special darshan', self.save('darshan', id='DS1', **t)['errors']['DS1'])
        SiteSetting.objects.all().delete()
        self.assertIn('DS1', self.save('darshan', id='DS1', **t)['items'])

    def test_appointment_slot_taken_once(self):
        self.save('appointments', id='AP1', date=self.day, time='9:00 AM')
        self.assertIn('AP2', self.save('appointments', id='AP2', date=self.day, time='9:00 AM')['errors'])

    # ---- sign-in
    def test_public_otp_is_refused_without_a_gateway(self):
        self.assertEqual(self.post('auth/otp', {'mobile': '9876500000'}).status_code, 503)
        self.assertEqual(self.post('auth/verify', {'mobile': '9876500000', 'code': '1234'}).status_code, 400)

    def test_published_demo_staff_number_is_never_staff_on_a_live_site(self):
        Devotee.objects.create(mobile='9876543210', is_staff=True)
        with override_settings(RK_STAFF_MOBILES=['9876543210']):
            self.assertEqual(self.post('auth/otp', {'mobile': '9876543210'}).status_code, 503)

    def test_staff_can_sign_in_and_mark_paid(self):
        self.booking()
        self.assertEqual(self.client.get('/api/admin/state').status_code, 403)
        r = self.sign_in_staff()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get('/api/admin/state').status_code, 200)
        self.booking(paid=True, amount=550, status=1)
        self.assertTrue(RECORD_MODELS['bookings'].objects.get(ref='RK1').data['paid'])

    def test_otp_requests_are_limited(self):
        codes = [self.post('auth/otp', {'mobile': '9000000001'}).status_code for _ in range(6)]
        self.assertEqual(codes, [200] * 5 + [429])

    def test_visitor_cannot_give_themselves_a_membership(self):
        self.sign_in_staff()
        self.post('profile', {'key': 'user', 'value': {'name': 'A', 'membership': {'plan': 'Patron'}}})
        self.assertNotIn('membership', Devotee.objects.get(mobile='9000000001').profile)


@override_settings(RAZORPAY_KEY_ID='rzp_test', RAZORPAY_KEY_SECRET='s3cret', RAZORPAY_WEBHOOK_SECRET='hook',
                   SHIPROCKET_EMAIL='api@temple.test', SHIPROCKET_PASSWORD='x', **LIVE)
class PaymentTest(TestCase):
    """Razorpay and Shiprocket are replaced by fake answers in the shape of their documentation."""
    post, save, booking, sign_in_staff = RulesTest.post, RulesTest.save, RulesTest.booking, RulesTest.sign_in_staff
    setUp = RulesTest.setUp

    @classmethod
    def setUpTestData(cls):
        call_command('seed_catalog', stdout=StringIO())

    def sign(self, secret, message):
        return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()

    def start(self, **extra):
        with patch.object(gateways, 'create_payment_order', return_value={'id': 'order_1'}) as call, \
                patch.object(gateways, 'captured_payment', return_value=None):
            answer = self.post('pay/start', {'key': 'bookings', 'id': 'RK1', **extra})
        return answer, call

    def payment(self, **extra):
        return {'id': 'pay_1', 'order_id': 'order_1', 'status': 'captured', 'currency': 'INR', 'amount': 55000, **extra}

    def finish(self, signature=None, **payment):
        good = self.sign('s3cret', b'order_1|pay_1')
        with patch.object(gateways, 'get_payment', return_value=self.payment(**payment)):
            return self.post('pay/finish', {'key': 'bookings', 'id': 'RK1', 'paymentId': 'pay_1', 'signature': signature or good}).json()

    def data(self, key='bookings', ref='RK1'):
        return RECORD_MODELS[key].objects.get(ref=ref).data

    def test_amount_is_the_servers_and_an_unfinished_order_is_reused(self):
        self.booking(payOrder='order_mine', paymentId='pay_fake')
        self.assertNotIn('paymentId', self.data())
        answer, call = self.start(amount=1)
        self.assertEqual((answer.json()['amount'], call.call_args[0][0]), (55000, 55000))
        self.assertFalse(self.start()[1].called)

    def test_paying_again_finds_the_payment_the_website_missed(self):
        self.booking()
        self.start()
        ask = {'key': 'bookings', 'id': 'RK1'}
        with patch.object(gateways, 'captured_payment', side_effect=gateways.GatewayError('x')):
            self.assertEqual(self.post('pay/start', ask).status_code, 502)
        with patch.object(gateways, '_call', return_value={'items': [self.payment(id='pay_0', status='failed'), self.payment()]}):
            answer = self.post('pay/start', ask).json()
        self.assertEqual((answer['paid'], answer['item']['paid'], self.data()['paymentId']), (True, True, 'pay_1'))

    DONATION = {'id': 'DN1', 'cause': 'Annadhanam', 'amount': 1001, 'name': 'Kumar', 'mobile': '9000000009', 'email': 'kumar@temple.test',
                'pan': 'abcde1234f', 'address': '1 Car Street, Salem 636001'}

    def test_a_donation_needs_pan_name_and_address(self):
        for wrong in ({'pan': ''}, {'pan': 'ABCDE12345'}, {'address': ' '}, {'name': ''}):
            self.assertEqual(self.save('donations', **{**self.DONATION, **wrong})['rejected'], ['DN1'], wrong)
        self.assertEqual(self.save('donations', **self.DONATION)['items']['DN1']['pan'], 'ABCDE1234F')

    @override_settings(EMAIL_HOST_PASSWORD='x')
    @patch('temple.mails.in_background', lambda work, *args: work(*args))
    def test_the_receipt_is_mailed_once_after_the_payment(self):
        self.save('donations', **self.DONATION)
        with patch.object(gateways, 'create_payment_order', return_value={'id': 'order_1'}), patch.object(gateways, 'captured_payment', return_value=None):
            self.post('pay/start', {'key': 'donations', 'id': 'DN1'})
        self.assertEqual(len(mail.outbox), 0)
        self.hook(secret='hook', amount=100100)
        self.hook(secret='hook', amount=100100)
        self.assertEqual([m.to for m in mail.outbox], [['kumar@temple.test']])
        text = mail.outbox[0].body
        for part in ('DN1', 'ABCDE1234F', '1,001', 'Salem', 'pay_1'):
            self.assertIn(part, text)
        self.assertNotIn('80G', text)  # the trust's approval has not been entered

    def test_receipt_names_the_80g_approval_once_it_is_entered(self):
        SiteSetting.objects.create(key='trust', value={'pan': 'AAATT1234F', 'approval': 'AAATT1234FF20261'})
        paid = {**self.DONATION, 'paidAt': '2027-03-31T20:00:00+00:00', 'paymentId': 'pay_1'}  # 1 April in India
        for lang, day in (('en', '31 May 2028'), ('ta', '31.05.2028')):
            text = mails.receipt_mail({**paid, 'lang': lang}).body
            self.assertIn('AAATT1234FF20261', text)
            self.assertIn(day, text)

    def test_only_the_owner_can_start_a_payment(self):
        self.booking()
        self.client = self.client_class()
        self.assertEqual(self.start()[0].status_code, 404)

    def test_paid_only_with_signature_and_captured_full_amount(self):
        self.booking()
        self.start()
        self.assertFalse(self.finish(signature='bad')['ok'])
        self.assertTrue(self.finish(status='authorized')['pending'])
        self.assertTrue(self.finish(amount=100)['pending'])
        self.assertFalse(self.data()['paid'])
        self.assertTrue(self.finish()['item']['paid'])
        self.assertFalse(self.start()[0].json()['ok'])

    def hook(self, secret='hook', **payment):
        raw = json.dumps({'event': 'payment.captured', 'payload': {'payment': {'entity': self.payment(**payment)}}}).encode()
        client = self.client_class(enforce_csrf_checks=True)
        return client.post('/api/pay/webhook', raw, content_type='application/json',
                           headers={'X-Razorpay-Signature': self.sign(secret, raw)})

    def test_webhook(self):
        self.booking()
        self.start()
        self.assertEqual(self.hook(secret='wrong').status_code, 400)
        self.assertFalse(self.data()['paid'])
        self.assertEqual(self.hook().status_code, 200)
        self.assertEqual((self.data()['paid'], self.data()['paymentId']), (True, 'pay_1'))
        self.assertEqual(self.hook().status_code, 200)

    def refund(self, amount, state='processed', ref='rfnd_1', payment='pay_1'):
        entity = {'id': ref, 'payment_id': payment, 'amount': amount, 'currency': 'INR', 'status': state}
        raw = json.dumps({'event': f'refund.{state}', 'payload': {'refund': {'entity': entity}, 'payment': {'entity': self.payment()}}}).encode()
        return self.client.post('/api/pay/webhook', raw, content_type='application/json',
                                headers={'X-Razorpay-Signature': self.sign('hook', raw)}).status_code

    def test_refund(self):
        self.booking()
        self.start()
        self.hook()
        old = self.data()
        self.assertEqual(self.refund(5000, 'created'), 200)
        self.assertEqual((self.data()['refunded'], self.data()['refunds'][0]['state']), (0, 'pending'))
        for state in ('processed', 'processed', 'created', 'failed'):  # twice, and late ones
            self.refund(5000, state)
        self.assertEqual((self.data()['refunded'], len(self.data()['refunds'])), (50, 1))
        self.assertFalse(self.data().get('cancelled'))
        self.refund(50000, 'failed', 'rfnd_2')
        self.assertFalse(self.data().get('cancelled'))
        self.refund(50000, 'processed', 'rfnd_3')
        self.assertEqual((self.data()['refunded'], self.data()['cancelled'], self.data()['paid']), (550, True, True))
        self.sign_in_staff()
        self.save('bookings', **old)  # an admin page opened before the refund
        self.assertEqual((self.data()['cancelled'], self.data()['refunded']), (True, 550))
        self.assertEqual(self.refund(100, payment='pay_unknown'), 200)

    def test_refund_of_one_month_of_a_subscription(self):
        self.save('subs', id='SB1', plan='Sashti Archana', name='Devi', mobile='9000000009')
        price = round(self.data('subs', 'SB1')['price'] * 100)
        with self.on('2027-01-10'):
            first = self.pay('subs', 'SB1', 1, price)['paidUntil']
        with self.on('2027-02-08'):
            second = self.pay('subs', 'SB1', 2, price)['paidUntil']
        self.assertGreater(second, first)
        self.refund(price, payment='pay_2')
        self.assertEqual((self.data('subs', 'SB1')['paidUntil'], self.data('subs', 'SB1').get('cancelled')), (first, None))
        self.refund(price, ref='rfnd_2', payment='pay_1')
        self.assertTrue(self.data('subs', 'SB1')['cancelled'])

    def test_old_admin_page_cannot_undo_an_online_payment(self):
        self.booking()
        old = self.data()
        self.start()
        self.hook()
        self.sign_in_staff()
        self.save('bookings', **{**old, 'status': 1})
        self.assertEqual((self.data()['paid'], self.data()['paymentId'], self.data()['status']), (True, 'pay_1', 1))

    def pay(self, key, ref, n, paise, hook=False):
        """One full payment, number n. Returns the saved data."""
        order, pay = f'order_{n}', f'pay_{n}'
        with patch.object(gateways, 'create_payment_order', return_value={'id': order}):
            started = self.post('pay/start', {'key': key, 'id': ref}).json()
        self.assertEqual((started.get('orderId'), started.get('amount')), (order, paise), started)
        payment = self.payment(id=pay, order_id=order, amount=paise)
        with patch.object(gateways, 'get_payment', return_value=payment):
            for _ in range(2):  # the browser may ask twice
                self.post('pay/finish', {'key': key, 'id': ref, 'paymentId': pay, 'signature': self.sign('s3cret', f'{order}|{pay}'.encode())})
        self.hook(id=pay, order_id=order, amount=paise)
        return self.data(key, ref)

    def on(self, day):
        return patch.object(rules, 'today', return_value=date.fromisoformat(day))

    def test_subscription_is_paid_month_by_month(self):
        with self.on('2027-01-31'):
            self.save('subs', id='SB1', plan='Sashti Archana', price=1, paidUntil='2099-01-01', payments=[{'order': 'x'}])
            self.assertNotIn('paidUntil', self.data('subs', 'SB1'))
            d = self.pay('subs', 'SB1', 1, 20100)
            self.assertEqual((d['paid'], d['active'], d['paidUntil'], len(d['payments'])), (True, True, '2027-02-28', 1))
            self.assertFalse(self.post('pay/start', {'key': 'subs', 'id': 'SB1'}).json()['ok'])  # not due yet
        with self.on('2027-02-20'):  # paid early: no day is lost
            d = self.pay('subs', 'SB1', 2, 20100)
            self.assertEqual((d['paidUntil'], len(d['payments'])), ('2027-03-28', 2))
        with self.on('2027-05-10'):  # paid late: the month starts today
            self.assertEqual(self.pay('subs', 'SB1', 3, 20100)['paidUntil'], '2027-06-10')

    def test_old_admin_page_cannot_shorten_a_subscription(self):
        with self.on('2027-01-05'):
            self.save('subs', id='SB1', plan='Sashti Archana')
            old = self.data('subs', 'SB1')
            self.pay('subs', 'SB1', 1, 20100)
            self.sign_in_staff()
            self.save('subs', **{**old, 'name': 'Devi'})
            d = self.data('subs', 'SB1')
            self.assertEqual((d['paid'], d['active'], d['paidUntil'], d['name']), (True, True, '2027-02-05', 'Devi'))
            self.save('subs', **{**d, 'paidUntil': '2027-03-05'})  # the next month was paid at the office
            self.assertEqual(self.data('subs', 'SB1')['paidUntil'], '2027-03-05')

    def test_office_payment_starts_a_subscription(self):
        with self.on('2027-01-05'):
            self.sign_in_staff()
            self.save('subs', id='SB1', plan='Sashti Archana')
            self.save('subs', **{**self.data('subs', 'SB1'), 'paid': True, 'active': True})
            self.assertEqual(self.data('subs', 'SB1')['paidUntil'], '2027-02-05')
            self.save('subs', **{**self.data('subs', 'SB1'), 'paid': False, 'active': False})
            self.assertNotIn('paidUntil', self.data('subs', 'SB1'))

    def test_membership(self):
        self.sign_in_staff()
        self.post('profile', {'key': 'user', 'value': {'name': 'A'}})
        self.assertIn('ME0', self.save('members', id='ME0', plan='King')['errors'])
        member = lambda: self.client.get('/api/state').json()['profile']['user']['membership']
        with self.on('2027-01-05'):
            self.save('members', id='ME1', plan='Patron', amount=1, name='A', mobile='9000000001')
            self.assertIsNone(member())
            self.assertEqual(self.pay('members', 'ME1', 1, 500100)['paidUntil'], '2028-01-05')
            self.assertEqual(member(), {'plan': 'Patron', 'until': '2028-01-05'})
        with self.on('2028-01-06'):
            self.assertIsNone(member())
            self.save('members', id='ME2', plan='Honorary Trustee', name='A', mobile='9000000001')
            self.pay('members', 'ME2', 2, 2500100)
        with self.on('2040-01-01'):
            self.assertEqual(member(), {'plan': 'Honorary Trustee', 'until': ''})

    def test_member_discount(self):
        # booked for five days later: 451 for the pooja, 99 for the parcel
        price = lambda ref, **extra: self.booking(ref, date='2027-01-20', **extra)['items'][ref]
        offer = lambda: self.client.get('/api/state').json()['member']
        with self.on('2027-01-05'):
            self.save('members', id='ME1', plan='Patron', name='A', mobile='9000000009')
            self.assertIsNone(offer())  # not paid yet
            self.assertEqual(price('RK1', member={'plan': 'Patron', 'off': 90})['amount'], 550)
            self.pay('members', 'ME1', 1, 500100)
            self.assertEqual(offer(), {'plan': 'Patron', 'off': 10})
            got = price('RK2', member={'plan': 'Patron', 'off': 90})
            self.assertEqual((got['amount'], got['member']), (451 + 99 - 45, {'plan': 'Patron', 'off': 10}))
            got = price('RK3', coupon='FIRST15')  # larger than the member's 10%
            self.assertEqual((got['amount'], got['coupon'], 'member' in got), (451 + 99 - 68, 'FIRST15', False))
            # somebody else who only types the member's number pays the full price
            mine, self.client = self.client, self.client_class()
            self.assertEqual((offer(), price('RK4')['amount']), (None, 550))
            self.client = mine
            self.sign_in_staff()  # the membership goes along to the account
            self.assertEqual(price('RK5')['amount'], 505)
        with self.on('2028-01-06'):
            self.assertIsNone(offer())

    def test_shipping(self):
        self.save('orders', id='OD1', name='Devi', mobile='+91 90000 00009', items=[{'id': 'triphala-choornam', 'qty': 2}],
                  address={'line': '1 Car St', 'city': 'Chennai', 'state': 'Tamil Nadu', 'pin': '600123'})
        ask = {'id': 'OD1', 'kg': 0.5}
        self.assertEqual(self.post('ship', ask).status_code, 403)
        self.sign_in_staff()
        self.assertIn('paid', self.post('ship', ask).json()['error'])
        self.save('orders', **{**self.data('orders', 'OD1'), 'paid': True})
        calls, awb = [], {'awb_assign_status': 0, 'message': 'wallet is empty'}
        pickup = {'pickup_status': 1, 'response': {'pickup_scheduled_date': '2027-01-04 10:00:00'}}

        def answer(method, url, data=None, headers=None):
            calls.append((url.split('external')[1], data))
            return {'token': 't'} if 'login' in url else {'shipment_id': 77} if 'adhoc' in url else pickup if 'pickup' in url else awb
        with patch.object(gateways, '_call', side_effect=answer):
            self.assertIn('wallet is empty', self.post('ship', ask).json()['error'])
            awb = {'awb_assign_status': 1, 'response': {'data': {'awb_code': 'AWB9', 'courier_name': 'Delhivery'}}}
            item = self.post('ship', ask).json()['item']
        self.assertEqual((item['tracking'], item['pickup']), ('AWB9', '2027-01-04'))
        self.assertEqual([c[0] for c in calls if 'login' not in c[0]],
                         ['/orders/create/adhoc'] + ['/courier/assign/awb'] * 2 + ['/courier/generate/pickup'])
        sent = next(c[1] for c in calls if 'adhoc' in c[0])
        self.assertEqual((sent['billing_phone'], sent['payment_method'], sent['weight'], sent['sub_total']), ('9000000009', 'Prepaid', 0.5, 319))

    def test_prasadam_parcel(self):
        self.booking(contact='Devi', address={'line': '1 Car St', 'city': 'Chennai', 'pin': '600123', 'country': 'India'})
        self.booking(ref='RK2', prasadam=False)
        self.booking(ref='RK3', address={'line': '1 Orchard Rd', 'city': 'Singapore', 'state': 'SG', 'pin': '238801', 'country': 'Singapore'})
        ask = {'key': 'bookings', 'id': 'RK1', 'kg': 0.3}
        self.assertEqual(self.post('ship', ask).status_code, 403)
        self.sign_in_staff()
        self.assertIn('paid', self.post('ship', ask).json()['error'])
        for ref in ('RK1', 'RK2', 'RK3'):
            self.save('bookings', **{**self.data(ref=ref), 'paid': True})
        before = self.data()
        self.assertIn('No prasadam', self.post('ship', {**ask, 'id': 'RK2'}).json()['error'])
        with patch.object(gateways, 'create_shipment', return_value=88) as create, \
                patch.object(gateways, 'assign_courier', return_value=('AWB7', 'DTDC')), \
                patch.object(gateways, 'request_pickup', return_value=''):
            self.assertIn('Indian address', self.post('ship', {**ask, 'id': 'RK3'}).json()['error'])
            self.assertIn('state', self.post('ship', ask).json()['error'])
            self.assertFalse(create.called)
            item = self.post('ship', {**ask, 'state': 'Tamil Nadu'}).json()['item']
        parcel, _, kg = create.call_args[0]
        self.assertEqual((parcel['name'], parcel['amount'], parcel['address']['state'], kg), ('Devi', 99, 'Tamil Nadu', 0.3))
        self.assertEqual((item['courier'], item['status'], item['amount']), ({'name': 'DTDC', 'no': 'AWB7'}, 4, before['amount']))
        self.assertIn('already', self.post('ship', ask).json()['error'])
        self.save('bookings', **before)  # an admin page opened earlier must not lose the tracking number
        self.assertEqual(self.data()['courier']['no'], 'AWB7')

    def parcel(self, key, ref, **data):
        self.booking() if key == 'bookings' else self.save(
            'orders', id=ref, name='Devi', mobile='+91 90000 00009', items=[{'id': 'triphala-choornam', 'qty': 1}],
            address={'line': '1 Car St', 'city': 'Chennai', 'state': 'Tamil Nadu', 'pin': '600123'})
        rec = RECORD_MODELS[key].objects.get(ref=ref)
        rec.data = {**rec.data, 'paid': True, 'shipmentId': 77, **data}
        rec.save()

    def test_label(self):
        self.parcel('orders', 'OD1', tracking='AWB9')
        self.assertEqual(self.post('ship/label', {'id': 'OD1'}).status_code, 403)
        self.sign_in_staff()
        ask = {'key': 'orders', 'id': 'OD1'}
        with patch.object(gateways, '_call', return_value={'token': 't', 'pickup_status': 0, 'message': 'no pickup today'}):
            self.assertIn('no pickup today', self.post('ship/label', ask).json()['error'])
        queued = gateways.GatewayError('Already in Pickup Queue.')
        label = {'label_created': 1, 'label_url': 'https://x/l.pdf'}
        with patch.object(gateways, '_call', side_effect=[queued, label, label]) as call:
            for _ in range(2):  # the pickup is asked for only once
                self.assertEqual(self.post('ship/label', ask).json()['url'], 'https://x/l.pdf')
        self.assertEqual(call.call_count, 3)

    def news(self, awb, code, at='04 01 2027 10:00:00', token='tok', words='X'):
        client = self.client_class(enforce_csrf_checks=True)
        return client.post('/api/courier/status', json.dumps({
            'awb': awb, 'shipment_status_id': code, 'shipment_status': words, 'current_timestamp': at,
        }), content_type='application/json', headers={'X-Api-Key': token}).status_code

    def test_courier_status(self):
        self.parcel('orders', 'OD1', tracking='AWB9', status='Packed')
        self.assertEqual(self.news('AWB9', 7), 403)  # no token in .env
        with override_settings(SHIPROCKET_WEBHOOK_TOKEN='tok'):
            self.assertEqual(self.news('AWB9', 7, token='wrong'), 403)
            self.assertEqual(self.data('orders', 'OD1')['status'], 'Packed')
            self.assertEqual(self.news('123456', 7), 200)  # Shiprocket's own test
            seen = []
            for code, at in ((3, '04 01 2027 09:00:00'), (18, '05 01 2027 09:00:00'), (42, '04 01 2027 18:00:00'),
                             (7, '06 01 2027 09:00:00'), (17, '07 01 2027 08:00:00')):
                self.news('AWB9', code, at, words='PICKUP GENERATED')
                d = self.data('orders', 'OD1')
                seen.append((d['status'], d['courierStatus']))
            self.assertEqual(seen, [('Packed', 'Pickup generated'), ('Shipped', 'In transit'), ('Shipped', 'In transit'),
                                    ('Delivered', 'Delivered'), ('Delivered', 'Delivered')])
            self.parcel('bookings', 'RK1', courier={'name': 'DTDC', 'no': 'AWB7'}, status=4)
            self.news('AWB7', 17)
            self.assertEqual(self.data()['status'], 4)
            self.news('AWB7', 7)
            self.assertEqual((self.data()['status'], self.data()['courierStatus']), (5, 'Delivered'))

    def test_courier_cancelled_in_shiprocket_can_be_booked_again(self):
        self.parcel('orders', 'OD1', tracking='AWB9', status='Packed')
        self.sign_in_staff()
        ask = {'id': 'OD1', 'kg': 1}
        self.assertIn('already', self.post('ship', ask).json()['error'])
        with override_settings(SHIPROCKET_WEBHOOK_TOKEN='tok'):
            self.news('AWB9', 8)
        with patch.object(gateways, 'assign_courier', return_value=('AWB10', 'DTDC')), \
                patch.object(gateways, 'request_pickup', side_effect=gateways.GatewayError('closed')):
            answer = self.post('ship', ask).json()
        self.assertEqual((answer['item']['tracking'], answer['item']['courierStatus'], answer['pickupError']), ('AWB10', '', 'closed'))

    def check(self):
        out = StringIO()
        try:
            call_command('check_gateways', stdout=out)
        except CommandError as e:
            out.write(str(e))
        return out.getvalue()

    def test_check_gateways(self):
        def answer(method, url, data=None, headers=None):
            self.assertTrue(method == 'GET' or 'login' in url)  # nothing is made
            return {'token': 't', 'data': {'shipping_address': [{'pickup_location': 'Temple'}], 'balance_amount': '0.00'}}
        with patch.object(gateways, '_call', side_effect=answer):
            with override_settings(RAZORPAY_KEY_ID='rzp_test_1', SHIPROCKET_PICKUP='Primary'):
                text = self.check()
                self.assertIn('TEST keys work', text)
                self.assertIn('Shiprocket has: Temple', text)
                self.assertIn('1 thing(s)', text)
                self.assertNotIn('s3cret', text)
            with override_settings(RAZORPAY_KEY_ID='rzp_live_1', SHIPROCKET_PICKUP='Temple'):
                self.assertIn('Everything that is set works', self.check())
        with override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET='', SHIPROCKET_EMAIL='', SHIPROCKET_PASSWORD=''):
            self.assertEqual(self.check().count('Off:'), 2)


@override_settings(EMAIL_HOST_PASSWORD='x', PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'], **LIVE)
@patch('temple.mails.in_background', lambda work, *args: work(*args))
class AccountTest(TestCase):
    PASSWORD = 'vel-mayil-2611'

    def setUp(self):
        cache.clear()

    def post(self, path, client=None, **data):
        return (client or self.client).post('/api/' + path, json.dumps(data), content_type='application/json')

    def sign_up(self, client=None, **extra):
        return self.post('auth/signup', client, **{'name': 'Kumar', 'mobile': '+91 90000 00009', 'email': 'Kumar@Temple.test',
                                                  'password': self.PASSWORD, **extra})

    def log_in(self, login='9000000009', password=PASSWORD, client=None, **extra):
        return self.post('auth/login', client, login=login, password=password, **extra)

    def otp_login(self, mobile, client=None):
        code = OtpCode.objects.create(mobile=mobile, code='4321').code
        return self.post('auth/verify', client, mobile=mobile, code=code)

    def signed_in(self, client=None):
        return (client or self.client).get('/api/state').json()['auth']['devotee']

    def test_sign_up_and_log_in(self):
        user = self.sign_up(dob='1980-02-03', gender='Male', idProof='Aadhaar', idLast4='1234').json()['state']['profile']['user']
        self.assertEqual((user['email'], user['dob'], user['idLast4'], user['hasPassword']), ('kumar@temple.test', '1980-02-03', '1234', True))
        self.assertRegex(user['refCode'], r'^RKREF\d{4}$')
        self.assertNotIn(self.PASSWORD, Devotee.objects.get().password)
        self.post('auth/logout')
        self.assertFalse(self.signed_in())
        for login in ('9000000009', '+91 9000000009', 'KUMAR@temple.test'):
            self.assertTrue(self.log_in(login).json()['ok'], login)
        self.assertTrue(self.signed_in())

    def test_sign_up_is_checked(self):
        for extra, error in (({'name': ' '}, 'name'), ({'mobile': '12'}, 'mobile'), ({'email': 'x@'}, 'email'),
                             ({'password': 'short1'}, 'password_too_short'), ({'password': '4826159370'}, 'password_entirely_numeric'),
                             ({'password': 'password123'}, 'password_too_common'), ({'password': 'kumar@temple'}, 'password_too_similar'),
                             ({'password': 'a1' * 100}, 'password'), ({'password': None}, 'password'), ({'dob': '2999-01-01'}, 'dob'),
                             ({'idProof': 'Aadhaar', 'idLast4': '123412341234'}, 'id')):
            self.assertEqual(self.sign_up(**extra).json()['error'], error, extra)
        self.assertEqual(Devotee.objects.count(), 0)

    def test_known_and_staff_numbers_cannot_be_taken(self):
        self.assertEqual(self.sign_up(mobile='9000000001').json()['error'], 'mobile_taken')
        self.sign_up()
        other = self.client_class()
        self.assertEqual(self.sign_up(other, email='b@temple.test').json()['error'], 'mobile_taken')
        self.assertEqual(self.sign_up(other, mobile='9000000008').json()['error'], 'email_taken')
        self.assertFalse(self.signed_in(other))
        self.assertTrue(self.sign_up(other, mobile='9000000007', email='').json()['ok'])
        self.assertTrue(self.sign_up(self.client_class(), mobile='9000000006', email='').json()['ok'])

    def test_staff_rights_need_the_otp(self):
        self.sign_up()
        with override_settings(RK_STAFF_MOBILES=['9000000009']):  # the number becomes a staff number later
            self.assertEqual(self.client.get('/api/admin/state').status_code, 403)
            staff = self.client_class()
            self.assertEqual(self.otp_login('9000000009', staff).status_code, 200)
            self.assertEqual(staff.get('/api/admin/state').status_code, 200)
            self.assertFalse(self.signed_in())  # who signed up without proving the number is out
            self.assertEqual(self.log_in(client=self.client_class()).json()['error'], 'wrong')
            self.assertEqual(self.post('auth/credentials', staff, password=self.PASSWORD).json()['error'], 'staff')
        Devotee.objects.update(password=make_password(self.PASSWORD))
        with override_settings(RK_STAFF_MOBILES=['9000000009']):
            self.assertEqual(self.log_in(client=self.client_class()).json()['error'], 'staff')

    def test_otp_takes_an_unproven_number_back(self):
        self.sign_up()
        owner = self.client_class()
        self.otp_login('9000000009', owner)
        self.assertFalse(self.signed_in())
        self.assertIsNone(Devotee.objects.get().email)  # else a new password could be asked for with it
        self.assertTrue(self.signed_in(owner))
        self.post('auth/credentials', owner, password=self.PASSWORD)
        self.otp_login('9000000009', self.client_class())
        self.assertTrue(self.signed_in(owner))  # proven now: a later OTP leaves the password alone

    def test_wrong_passwords_are_counted(self):
        self.sign_up()
        other = self.client_class()
        errors = [self.log_in(login, 'nope', other).json()['error'] for login in ['9000000009', 'kumar@temple.test'] * 5 + ['9000000009']]
        self.assertEqual(errors, ['wrong'] * 10 + ['wait'])
        self.assertEqual(self.log_in(client=other).status_code, 429)
        self.assertEqual(self.log_in('9111111111', 'nope', other).json()['error'], 'wrong')

    def test_remember_me(self):
        self.sign_up()
        self.assertEqual(self.log_in(remember=False).cookies['rk_session']['max-age'], '')
        self.assertEqual(self.log_in(remember=True).cookies['rk_session']['max-age'], 60 * 60 * 24 * 90)

    def test_bookings_of_this_browser_move_into_the_account(self):
        for client, ref in ((self.client, 'DN1'), (self.client_class(), 'DN2')):
            saved = self.post('records/donations', client, upsert=[{'id': ref, 'cause': 'x', 'amount': 100, 'mobile': '9000000009', 'pan': 'ABCDE1234F', 'name': 'K', 'address': '1 Car St, Salem 636001'}])
            self.assertEqual(saved.json()['saved'], [ref])
        records = self.sign_up().json()['state']['records']['donations']
        self.assertEqual([r['id'] for r in records], ['DN1'])  # not the other browser's with the same mobile number

    def test_forgotten_password(self):
        self.sign_up()
        other = self.client_class()
        self.assertEqual(self.post('auth/forgot', other, login='9111111111').json(), {'ok': True})
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(self.post('auth/forgot', other, login='9000000009', lang='ta').json(), {'ok': True})
        code = OtpCode.objects.get(purpose='reset').code
        self.assertEqual(mail.outbox[0].to, ['kumar@temple.test'])
        self.assertIn(code, mail.outbox[0].body)
        self.assertEqual(self.post('auth/verify', other, mobile='9000000009', code=code).status_code, 400)  # not an OTP for logging in
        self.assertEqual(self.post('auth/reset', other, login='9000000009', code=code, password='short').json()['error'], 'password_too_short')
        self.assertTrue(self.post('auth/reset', other, login='9000000009', code=code, password='new-vel-2612').json()['ok'])
        self.assertTrue(self.signed_in(other))
        self.assertFalse(self.signed_in())  # the other device is signed out
        self.assertEqual(self.post('auth/reset', other, login='9000000009', code=code, password='new-vel-2613').json()['error'], 'code')
        self.assertEqual(self.log_in().json()['error'], 'wrong')

    def test_reset_codes_are_limited(self):
        self.sign_up()
        for _ in range(5):
            self.post('auth/forgot', login='kumar@temple.test')
        self.assertEqual(len(mail.outbox), 3)
        code = OtpCode.objects.filter(purpose='reset', used=False).get().code
        wrong = '000000' if code != '000000' else '000001'
        for _ in range(5):
            self.assertEqual(self.post('auth/reset', login='9000000009', code=wrong, password='new-vel-2612').json()['error'], 'code')
        self.assertEqual(self.post('auth/reset', login='9000000009', code=code, password='new-vel-2612').json()['error'], 'code')

    def test_forgotten_password_without_mail(self):
        with override_settings(EMAIL_HOST_PASSWORD=''):
            self.assertEqual(self.post('auth/forgot', login='9000000009').json()['error'], 'mail')

    def test_change_password_and_email(self):
        self.assertEqual(self.post('auth/credentials', password=self.PASSWORD).status_code, 403)
        self.sign_up()
        other = self.client_class()
        self.log_in(client=other)
        self.assertEqual(self.post('auth/credentials', current='nope', password='new-vel-2612').json()['error'], 'current')
        self.assertEqual(self.post('auth/credentials', current='nope', email='x@temple.test').json()['error'], 'current')
        self.assertTrue(self.post('auth/credentials', current=self.PASSWORD, email='X@temple.test').json()['ok'])
        self.assertTrue(self.post('auth/credentials', current=self.PASSWORD, password='new-vel-2612').json()['ok'])
        self.assertTrue(self.signed_in())
        self.assertFalse(self.signed_in(other))
        self.assertTrue(self.log_in('x@temple.test', 'new-vel-2612', other).json()['ok'])

    def test_profile_cannot_change_the_login(self):
        self.sign_up()
        self.post('profile', key='user', value={'name': 'K', 'email': 'evil@temple.test', 'login': '9000000001', 'hasPassword': False})
        user = self.client.get('/api/state').json()['profile']['user']
        self.assertEqual((user['name'], user['email'], user['login'], user['hasPassword']), ('K', 'kumar@temple.test', '9000000009', True))


@override_settings(**LIVE)
class ReviewTest(TestCase):
    post, save, booking, sign_in_staff = RulesTest.post, RulesTest.save, RulesTest.booking, RulesTest.sign_in_staff
    setUp = RulesTest.setUp
    WORDS = {'id': 'RK1', 'name': 'Kumar', 'city': 'Salem', 'rating': 5, 'text': 'Nalla pooja'}

    @classmethod
    def setUpTestData(cls):
        call_command('seed_catalog', stdout=StringIO())

    def change(self, key='bookings', ref='RK1', **data):
        rec = RECORD_MODELS[key].objects.get(ref=ref)
        rec.data = {**rec.data, **data}
        rec.save()

    def write(self, **extra):
        return self.post('reviews/write', {**self.WORDS, **extra})

    def public(self):
        return self.client.get('/api/catalog').json()['lists']['REVIEWS']

    def mine(self):
        return self.client.get('/api/state').json()['reviews']

    def test_only_after_a_paid_pooja_that_is_over(self):
        self.booking()
        for data in ({}, {'paid': True}, {'paid': True, 'status': 3, 'cancelled': True}, {'paid': False, 'status': 3}):
            self.change(**data)
            self.assertEqual(self.write().json()['error'], 'early', data)
        self.assertEqual(self.mine()['open'], [])
        self.change(paid=True, cancelled=False, status=0, date='2020-01-01')
        self.assertEqual(self.mine()['open'][0]['id'], 'RK1')
        self.assertTrue(self.write().json()['ok'])
        self.assertEqual((self.mine()['open'], self.mine()['mine'][0]['state']), ([], 'waiting'))
        self.assertEqual(self.write().json()['error'], 'done')

    def test_words_and_stars_are_needed(self):
        self.booking()
        self.change(paid=True, status=3)
        for wrong in ({'rating': 0}, {'rating': 6}, {'rating': True}, {'rating': '5'}, {'text': ' '}, {'name': ''}, {'text': 'x' * 1001}):
            self.assertEqual(self.write(**wrong).json()['error'], 'incomplete', wrong)

    def test_from_another_phone_the_mobile_number_is_needed(self):
        self.booking()
        self.change(paid=True, status=3)
        mobile = RECORD_MODELS['bookings'].objects.get(ref='RK1').data['mobile']
        self.client = self.client_class()
        self.assertEqual(self.write().status_code, 404)
        self.assertEqual(self.write(mobile='9111111111').status_code, 404)
        found = self.post('reviews/find', {'id': 'rk1', 'mobile': mobile}).json()
        self.assertEqual(set(found['item']), {'id', 'kind', 'pooja', 'title', 'date'})
        self.assertTrue(self.write(mobile=mobile).json()['ok'])
        for _ in range(12):
            last = self.post('reviews/find', {'id': 'RK9', 'mobile': '9222222222'})
        self.assertEqual(last.status_code, 429)

    def test_on_the_website_only_after_the_office_approves(self):
        self.booking()
        self.change(paid=True, status=3)
        self.write()
        self.assertEqual(self.public(), [])
        self.assertEqual(self.client.get('/api/admin/reviews').status_code, 403)
        self.assertEqual(self.post('admin/reviews/change', {'id': 1, 'state': 'approved'}).status_code, 403)
        self.sign_in_staff()
        row = self.client.get('/api/admin/reviews').json()['reviews'][0]
        self.assertEqual(self.post('admin/reviews/change', {'id': row['id'], 'state': 'x'}).status_code, 400)
        self.post('admin/reviews/change', {'id': row['id'], 'state': 'approved', 'reply': 'Nandri', 'text': 'changed', 'rating': 1})
        shown = self.public()[0]
        self.assertEqual((shown['text'], shown['rating'], shown['reply'], shown['name']), ('Nalla pooja', 5, 'Nandri', 'Kumar'))
        self.assertFalse({'ref', 'mobile'} & set(shown))
        self.assertNotIn('RK1', json.dumps(shown))
        self.post('admin/reviews/change', {'id': row['id'], 'state': 'hidden'})
        self.assertEqual(self.public(), [])

    def test_staff_cannot_write_for_a_devotee(self):
        self.booking()
        self.change(paid=True, status=3)
        self.client = self.client_class()
        self.sign_in_staff()
        self.assertEqual(self.write().status_code, 404)


@override_settings(**LIVE)
class OfficeTest(TestCase):
    post, save, booking, sign_in_staff = RulesTest.post, RulesTest.save, RulesTest.booking, RulesTest.sign_in_staff
    setUp = RulesTest.setUp

    @classmethod
    def setUpTestData(cls):
        call_command('seed_catalog', stdout=StringIO())

    def change(self, collection, slug, **patch):
        return self.post('admin/catalog/change', {'collection': collection, 'id': slug, 'patch': patch})

    def test_only_staff(self):
        for path in ('admin/catalog', 'admin/enquiries'):
            self.assertEqual(self.client.get('/api/' + path).status_code, 403)
        self.assertEqual(self.change('PRODUCTS', 'viralli-ghee', price=1).status_code, 403)
        self.assertEqual(self.post('admin/enquiries/change', {'id': 1, 'answered': True}).status_code, 403)

    def test_pooja(self):
        self.sign_in_staff()
        slug = 'sashti-abhishekam'
        self.assertEqual(self.change('POOJAS', slug, prices={'single': 777}).json()['item']['pkgs'][-1]['price'], 777)
        self.assertEqual(self.booking()['items']['RK1']['amount'], 777 + rules.PRASADAM_FEE)
        self.assertEqual(self.change('POOJAS', slug, prices={'single': 0}).status_code, 400)
        self.assertEqual(self.change('POOJAS', slug, date='2027-02-01', cutoff='2027-02-02').status_code, 400)
        self.assertEqual(self.change('POOJAS', slug, date='2027-02-01', cutoff='2027-01-31').json()['item']['date'], '2027-02-01')
        self.change('POOJAS', slug, stopped=True)
        self.assertIn('closed', self.booking('RK2')['errors']['RK2'])
        self.change('POOJAS', slug, stopped=False)
        self.assertEqual(self.booking('RK3')['saved'], ['RK3'])

    def test_product_and_stock(self):
        self.sign_in_staff()
        slug = 'viralli-ghee'
        self.assertEqual(self.change('PRODUCTS', slug, price=400, mrp=350).status_code, 400)
        self.assertEqual(self.change('PRODUCTS', slug, stock='3').status_code, 400)
        item = self.change('PRODUCTS', slug, price=310, mrp=350, stock=3).json()['item']
        self.assertEqual((item['price'], item['stock']), (310, 3))
        order = lambda ref, qty: self.save('orders', id=ref, mobile='9000000009', items=[{'id': slug, 'qty': qty}])
        self.assertIn('only 3', order('OD1', 4)['errors']['OD1'])
        self.assertEqual(order('OD2', 2)['items']['OD2']['items'][0]['price'], 310)
        rules.take_from_stock(RECORD_MODELS['orders'].objects.get(ref='OD2').data)
        self.assertEqual(CatalogItem.objects.get(collection='PRODUCTS', slug=slug).data['stock'], 1)
        self.change('PRODUCTS', slug, shown=False)
        self.assertNotIn(slug, [p['id'] for p in self.client.get('/api/catalog').json()['lists']['PRODUCTS']])
        self.assertFalse(next(p for p in self.client.get('/api/admin/catalog').json()['PRODUCTS'] if p['id'] == slug)['shown'])

    def test_enquiries(self):
        self.post('contact', {'name': 'Devi', 'mobile': '9000000009', 'message': 'Vanakkam', 'answered': True})
        self.sign_in_staff()
        first = self.client.get('/api/admin/enquiries').json()['enquiries'][0]
        self.assertFalse(first['answered'])
        self.assertTrue(self.post('admin/enquiries/change', {'id': first['id'], 'answered': True}).json()['enquiry']['answered'])
