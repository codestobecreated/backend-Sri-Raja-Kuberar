"""Online payment of saved requests (Razorpay) and courier booking of paid shop orders and prasadam parcels (Shiprocket)."""
import json
import re
import secrets
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import gateways, mails, rules
from .models import RECORD_MODELS
from .views import body, current_devotee, is_staff, may_edit, norm_mobile

PAYABLE = ('bookings', 'orders', 'donations', 'darshan', 'eventRegs', 'subs', 'members')  # subscriptions: one month at a time


def fail(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def own_record(request, data):
    model = RECORD_MODELS.get(data.get('key')) if data.get('key') in PAYABLE else None
    rec = model.objects.filter(ref=str(data.get('id') or '')).first() if model else None
    return rec if rec and may_edit(request, rec) else None


def mark_refund(refund, state):
    """Notes a refund on the record its payment belongs to. A payment the website never counted has no record to change."""
    payment, at = str(refund.get('payment_id') or ''), timezone.now().isoformat()
    if not payment or not refund.get('id'):
        return
    with transaction.atomic():
        for key in PAYABLE:
            rows = RECORD_MODELS[key].objects.select_for_update()
            if key == 'subs':
                rec = next((r for r in rows if any(p['id'] == payment for p in r.data.get('payments') or [])), None)
            else:
                rec = rows.filter(data__paymentId=payment).first()
            if rec:
                rec.data = rules.after_refund(key, rec.data, refund, state, at)
                rec.save()
                return


def paise(amount):
    return round(float(amount or 0) * 100)


def mark_paid(key, order_id, payment):
    """Marks the record of this Razorpay order paid, once. `payment` is Razorpay's own payment object."""
    if payment.get('status') != 'captured' or payment.get('order_id') != order_id:
        return None
    with transaction.atomic():
        rec = RECORD_MODELS[key].objects.select_for_update().filter(data__payOrder=order_id).first()
        if not rec or payment.get('currency') != 'INR' or payment.get('amount') != rec.data.get('payPaise'):
            return None
        first = not rec.data.get('paymentId')
        rec.data = rules.after_payment(key, rec.data, order_id, payment, timezone.now().isoformat())
        rec.save()
        if key == 'orders' and first:
            rules.take_from_stock(rec.data)
    if key == 'donations' and first:
        mails.donation_paid(rec)
    return rec


@require_POST
def pay_start(request):
    """Creates the Razorpay order for a saved request. The amount is the server's own, never the browser's."""
    if not gateways.payments_on():
        return fail('Online payment is not available right now.', 503)
    data = body(request)
    rec = own_record(request, data)
    if not rec:
        return fail('This request was not found.', 404)
    d = rec.data
    if not rules.payment_due(data['key'], d):
        return fail('This request is already paid or cancelled.')
    if d.get('date') and str(d['date']) < rules.today().isoformat():
        return fail('That date has already passed. Please contact the temple office.')
    amount = paise(rules.amount_due(data['key'], d))
    if amount < 100:
        return fail('There is nothing to pay for this request.')
    paid_orders = [p['order'] for p in d.get('payments') or []]  # earlier months of a subscription
    if d.get('payOrder') and d.get('payPaise') == amount and d['payOrder'] not in paid_orders:
        order_id = d['payOrder']  # an earlier try that was not finished, or paid without the website hearing of it
        try:
            payment = gateways.captured_payment(order_id)
        except gateways.GatewayError:
            return fail('The payment could not be started. Please try again, or send the request on WhatsApp.', 502)
        paid = payment and mark_paid(data['key'], order_id, payment)
        if paid:
            return JsonResponse({'ok': True, 'paid': True, 'item': paid.data})
    else:
        try:
            order_id = gateways.create_payment_order(amount, f'{rec.ref[:30]}-{secrets.token_hex(4)}', {'type': data['key'], 'ref': rec.ref})['id']
        except (gateways.GatewayError, KeyError):
            return fail('The payment could not be started. Please try again, or send the request on WhatsApp.', 502)
        with transaction.atomic():
            rec.refresh_from_db()
            if rec.data.get('payOrder') and rec.data.get('payPaise') == amount and rec.data['payOrder'] not in paid_orders:
                order_id = rec.data['payOrder']  # started in another tab meanwhile
            else:
                rec.data = {**rec.data, 'payOrder': order_id, 'payPaise': amount}
                rec.save()
    return JsonResponse({'ok': True, 'keyId': settings.RAZORPAY_KEY_ID, 'orderId': order_id, 'amount': amount, 'item': rec.data})


@require_POST
def pay_finish(request):
    """After checkout: checks Razorpay's signature and asks Razorpay whether the money was really received."""
    data = body(request)
    rec = own_record(request, data)
    if not rec or not gateways.payments_on():
        return fail('This request was not found.', 404)
    order_id, payment_id = rec.data.get('payOrder'), str(data.get('paymentId') or '')
    if not order_id or not re.fullmatch(r'pay_\w+', payment_id) or not gateways.payment_signature_ok(order_id, payment_id, data.get('signature')):
        return fail('The payment could not be verified.')
    try:
        paid = mark_paid(data['key'], order_id, gateways.get_payment(payment_id))
    except gateways.GatewayError:
        paid = None
    if not paid:  # the webhook confirms it as soon as Razorpay has captured the money
        return JsonResponse({'ok': True, 'pending': True, 'item': rec.data})
    request.session.modified = True  # a subscriber without login keeps this browser's session until the next months
    return JsonResponse({'ok': True, 'item': paid.data})


@csrf_exempt
@require_POST
def pay_webhook(request):
    """Razorpay → website, so a payment counts even when the devotee closes the page right after paying."""
    if not gateways.webhook_signature_ok(request.body, request.headers.get('X-Razorpay-Signature')):
        return fail('Invalid signature')
    event = json.loads(request.body)
    if event.get('event') == 'payment.captured':
        payment = event['payload']['payment']['entity']
        if payment.get('order_id'):
            for key in PAYABLE:
                if mark_paid(key, payment['order_id'], payment):
                    break
    elif event.get('event') in rules.REFUND_EVENTS:
        mark_refund(event['payload']['refund']['entity'], rules.REFUND_EVENTS[event['event']])
    return JsonResponse({'ok': True})


def parcel_of(key, d):
    """What is in the parcel of a saved record: (receiver's name, items, declared value)"""
    if key == 'orders':
        return d.get('name'), d['items'], d['amount']
    name = 'Yagam prasadam and dakshinai' if d.get('dakshinai') else 'Temple prasadam'
    return d.get('contact'), [{'id': 'PRASADAM', 'name': name, 'qty': 1, 'price': rules.PRASADAM_FEE}], rules.PRASADAM_FEE


def parcel_record(data):
    key = data.get('key', 'orders')
    return key, RECORD_MODELS[key].objects.filter(ref=str(data.get('id') or '')).first() if key in ('orders', 'bookings') else None


def save_data(rec, **changes):
    with transaction.atomic():
        rec.refresh_from_db()
        rec.data = {**rec.data, **changes}
        rec.save()


def ask_pickup(rec):
    """→ '' once the courier is asked to collect the parcel, or why not"""
    try:
        save_data(rec, pickup=gateways.request_pickup(rec.data['shipmentId']) or 'asked')
        return ''
    except gateways.GatewayError as e:
        return str(e)


@require_POST
def ship(request):
    """Staff: sends the parcel of a paid shop order, or the prasadam of a paid pooja, to Shiprocket, books the courier and its pickup.
    Safe to press again after an error."""
    if not is_staff(current_devotee(request)):
        return fail('Staff only', 403)
    if not gateways.shipping_on():
        return fail('Shiprocket is not set up. Add its login to the backend .env file.', 503)
    data = body(request)
    key, rec = parcel_record(data)
    if not rec:
        return fail('This order was not found.', 404)
    d, a = rec.data, dict(rec.data.get('address') or {})
    if not d.get('paid') or d.get('cancelled'):
        return fail('Only paid orders can be shipped.')
    if key == 'bookings' and not d.get('prasadam'):
        return fail('No prasadam was asked for with this booking.')
    if (d.get('tracking') or d.get('courier')) and d.get('courierStatus') != 'Cancelled':  # cancelled in Shiprocket: book again
        return fail('This order already has a tracking number.')
    if not a.get('state') and data.get('state'):
        a['state'] = str(data['state']).strip()[:50]  # bookings saved before the form asked for the state
    try:
        kg = float(data.get('kg'))
    except (TypeError, ValueError):
        kg = 0
    if not 0 < kg <= 50:
        return fail('Enter the parcel weight in kg (up to 50).')
    mobile = norm_mobile(d.get('mobile'))
    if a.get('country', 'India') != 'India' or not (a.get('line') and a.get('city') and a.get('state') and mobile and re.fullmatch(r'\d{6}', str(a.get('pin') or ''))):
        return fail('Shiprocket needs a full Indian address: street, city, state, 6-digit PIN code and mobile. Add this order in Shiprocket by hand.')
    try:
        if not d.get('shipmentId'):
            created = timezone.localtime(rec.created_at, rules.IST).strftime('%Y-%m-%d %H:%M')
            name, items, value = parcel_of(key, d)
            parcel = {'id': rec.ref, 'name': name, 'mobile': mobile, 'address': a, 'items': items, 'amount': value}
            save_data(rec, shipmentId=gateways.create_shipment(parcel, created, kg), address=a)
        awb, courier = gateways.assign_courier(rec.data['shipmentId'])
    except gateways.GatewayError as e:
        return fail(str(e), 502)
    if key == 'orders':
        save_data(rec, tracking=awb, courierName=courier, status='Packed', pickup='', courierStatus='', courierAt='')
    else:
        save_data(rec, courier={'name': courier, 'no': awb}, status=max(int(rec.data.get('status') or 0), rules.DISPATCHED),
                  pickup='', courierStatus='', courierAt='')
    problem = ask_pickup(rec)
    return JsonResponse({'ok': True, 'item': rec.data, 'pickupError': problem})


@require_POST
def ship_label(request):
    """Staff: the PDF label of a parcel booked here. Asks for the pickup again if that failed before, Shiprocket wants it first."""
    if not is_staff(current_devotee(request)):
        return fail('Staff only', 403)
    if not gateways.shipping_on():
        return fail('Shiprocket is not set up. Add its login to the backend .env file.', 503)
    _, rec = parcel_record(body(request))
    if not rec or not rec.data.get('shipmentId') or not (rec.data.get('tracking') or rec.data.get('courier')):
        return fail('This parcel was not booked with Shiprocket.', 404)
    problem = '' if rec.data.get('pickup') else ask_pickup(rec)
    if problem:
        return fail(f'The courier could not be asked to collect the parcel: {problem}', 502)
    try:
        return JsonResponse({'ok': True, 'url': gateways.label_url(rec.data['shipmentId']), 'item': rec.data})
    except gateways.GatewayError as e:
        return fail(str(e), 502)


@csrf_exempt
@require_POST
def courier_webhook(request):
    """Shiprocket → website: where the parcel is. Its address must not contain 'shiprocket', 'sr' or 'kr' (Shiprocket's rule)."""
    if not gateways.courier_token_ok(request.headers.get('X-Api-Key')):
        return fail('Invalid token', 403)
    news = body(request)
    awb = str(news.get('awb') or '')
    try:
        code = int(news.get('shipment_status_id'))
    except (TypeError, ValueError):
        code = 0
    try:
        at = datetime.strptime(str(news.get('current_timestamp')), '%d %m %Y %H:%M:%S').isoformat()
    except ValueError:
        at = ''
    if awb and code:
        with transaction.atomic():
            for key, field in (('orders', 'data__tracking'), ('bookings', 'data__courier__no')):
                rec = RECORD_MODELS[key].objects.select_for_update().filter(**{field: awb}, data__has_key='shipmentId').first()
                if rec:
                    rec.data = rules.after_courier_status(key, rec.data, code, news.get('shipment_status'), at)
                    rec.save()
                    break
    return JsonResponse({'ok': True})  # also for a parcel that was not sent from this website
