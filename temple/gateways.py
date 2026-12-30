"""Calls to Razorpay (online payment) and Shiprocket (courier). Both stay off until their keys are in .env."""
import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.cache import cache

RAZORPAY = 'https://api.razorpay.com/v1'
SHIPROCKET = 'https://apiv2.shiprocket.in/v1/external'
TOKEN_SECONDS = 8 * 24 * 3600  # Shiprocket's token is valid for about 10 days


class GatewayError(Exception):
    """The payment or courier company refused the request or can't be reached; the message can be shown."""


def _call(method, url, data=None, headers=None):
    req = urllib.request.Request(url, method=method, data=None if data is None else json.dumps(data).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': 'temple-website', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read() or b'{}')
    except urllib.error.HTTPError as e:
        try:
            answer = json.loads(e.read())
        except ValueError:
            answer = {}
        error = answer.get('error') if isinstance(answer.get('error'), dict) else {}
        exc = GatewayError(str(error.get('description') or answer.get('message') or f'HTTP {e.code}')[:300])
        exc.status = e.code
        raise exc from e
    except (OSError, ValueError) as e:
        raise GatewayError('The service did not answer. Please try again.') from e


# ---------------------------------------------------------------- Razorpay
def payments_on():
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _razorpay(method, path, data=None):
    login = base64.b64encode(f'{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}'.encode()).decode()
    return _call(method, RAZORPAY + path, data, {'Authorization': f'Basic {login}'})


def create_payment_order(paise, receipt, notes):
    return _razorpay('POST', '/orders', {'amount': paise, 'currency': 'INR', 'receipt': receipt, 'notes': notes})


def get_payment(payment_id):
    return _razorpay('GET', f'/payments/{payment_id}')


def captured_payment(order_id):
    """The payment that was received for this Razorpay order, or None."""
    tries = _razorpay('GET', f'/orders/{order_id}/payments').get('items') or []
    return next((p for p in tries if p.get('status') == 'captured'), None)


def check_razorpay():
    _razorpay('GET', '/orders?count=1')  # only reads; a wrong key raises GatewayError


def _signed(message, secret, signature):
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), str(signature or '').encode())


def payment_signature_ok(order_id, payment_id, signature):
    return _signed(f'{order_id}|{payment_id}'.encode(), settings.RAZORPAY_KEY_SECRET, signature)


def webhook_signature_ok(raw_body, signature):
    return bool(settings.RAZORPAY_WEBHOOK_SECRET) and _signed(raw_body, settings.RAZORPAY_WEBHOOK_SECRET, signature)


# ---------------------------------------------------------------- Shiprocket
def shipping_on():
    return bool(settings.SHIPROCKET_EMAIL and settings.SHIPROCKET_PASSWORD)


def _shiprocket(path, data=None, retry=True, method='POST'):
    token = cache.get('shiprocket_token')
    if not token:
        token = _call('POST', SHIPROCKET + '/auth/login',
                      {'email': settings.SHIPROCKET_EMAIL, 'password': settings.SHIPROCKET_PASSWORD}).get('token')
        if not token:
            raise GatewayError('Shiprocket login failed. Check SHIPROCKET_EMAIL and SHIPROCKET_PASSWORD.')
        cache.set('shiprocket_token', token, TOKEN_SECONDS)
    try:
        return _call(method, SHIPROCKET + path, data, {'Authorization': f'Bearer {token}'})
    except GatewayError as e:
        if retry and getattr(e, 'status', 0) == 401:  # token ended early
            cache.delete('shiprocket_token')
            return _shiprocket(path, data, retry=False, method=method)
        raise


def create_shipment(order, order_date, kg):
    """order: { id, name, mobile, address, items, amount } of a paid parcel. → Shiprocket's shipment id (the same one if asked again)"""
    a = order['address']
    length, breadth, height = settings.SHIPROCKET_BOX_CM
    answer = _shiprocket('/orders/create/adhoc', {
        'order_id': order['id'], 'order_date': order_date, 'pickup_location': settings.SHIPROCKET_PICKUP,
        'billing_customer_name': order['name'], 'billing_last_name': '', 'billing_address': a['line'],
        'billing_city': a['city'], 'billing_pincode': a['pin'], 'billing_state': a['state'], 'billing_country': 'India',
        'billing_email': settings.SHIPROCKET_ORDER_EMAIL, 'billing_phone': order['mobile'], 'shipping_is_billing': True,
        'order_items': [{'name': i['name'][:200], 'sku': i['id'][:50], 'units': i['qty'], 'selling_price': i['price']}
                        for i in order['items']],
        'payment_method': 'Prepaid', 'sub_total': order['amount'],
        'length': length, 'breadth': breadth, 'height': height, 'weight': kg,
    })
    if not answer.get('shipment_id'):
        raise GatewayError(str(answer.get('message') or 'Shiprocket did not accept this order.')[:300])
    return answer['shipment_id']


def assign_courier(shipment_id):
    """Books the courier (charged to the Shiprocket wallet). → (tracking number, courier name)"""
    answer = _shiprocket('/courier/assign/awb', {'shipment_id': shipment_id, 'is_return': 0})
    data = (answer.get('response') or {}).get('data') if isinstance(answer.get('response'), dict) else None
    if answer.get('awb_assign_status') != 1 or not data or not data.get('awb_code'):
        reason = (data or {}).get('awb_assign_error') or answer.get('message') or 'no courier was assigned'
        raise GatewayError(f'Shiprocket has the order, but {str(reason)[:200]}. Fix it in Shiprocket, then press the button again.')
    return str(data['awb_code']), str(data.get('courier_name') or 'Courier')


def request_pickup(shipment_id):
    """Asks the courier to collect the parcel from the temple. → the day, or '' when Shiprocket does not say"""
    try:
        answer = _shiprocket('/courier/generate/pickup', {'shipment_id': [shipment_id]})
    except GatewayError as e:
        if 'already in pickup queue' in str(e).lower():
            return ''
        raise
    details = answer.get('response') if isinstance(answer.get('response'), dict) else {}
    if answer.get('pickup_status') == 0:
        raise GatewayError(str(answer.get('message') or details.get('data') or 'The pickup was not accepted.')[:200])
    return str(details.get('pickup_scheduled_date') or '')[:10]


def label_url(shipment_id):
    """Address of the PDF label to stick on the parcel."""
    answer = _shiprocket('/courier/generate/label', {'shipment_id': [shipment_id]})
    url = str(answer.get('label_url') or '')
    if answer.get('label_created') != 1 or not url.startswith('https://'):
        raise GatewayError(str(answer.get('response') or answer.get('message') or 'Shiprocket did not make the label.')[:300])
    return url


def pickup_locations():
    data = _shiprocket('/settings/company/pickup', method='GET').get('data') or {}
    return [str(a.get('pickup_location')) for a in data.get('shipping_address') or []]


def wallet_balance():
    data = _shiprocket('/account/details/wallet-balance', method='GET').get('data') or {}
    return float(data.get('balance_amount') or 0)


def courier_token_ok(token):
    """Shiprocket sends the token of its webhook settings unchanged in the x-api-key header."""
    ours = settings.SHIPROCKET_WEBHOOK_TOKEN
    return bool(ours) and hmac.compare_digest(ours.encode(), str(token or '').encode())
