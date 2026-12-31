"""Server-side rules for what visitors send: prices, seats, and fields only staff may set.

The website calculates totals and seats too, but only to show them. What is saved is decided here,
so a changed page or an old browser tab cannot set its own price, overbook a date or mark itself paid.
"""
import calendar
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .models import RECORD_MODELS, CatalogItem, Devotee, SiteSetting

IST = ZoneInfo('Asia/Kolkata')

# Keep these in step with the website (legacy/pooja.html, cart.html, darshan.html)
PRASADAM_FEE = 99
SHIPPING_FEE, FREE_SHIPPING_FROM = 79, 999
POOJA_CAPACITY = 50       # bookings per pooja date, unless the pooja has its own `capacity`
DARSHAN_CAPACITY = 30     # persons per darshan slot (admin panel: "Default capacity per slot")
DARSHAN_PRICES = {'special': 250, 'vip': 500}
DARSHAN_SLOTS = ('06:30 AM', '07:30 AM', '08:30 AM', '09:30 AM', '10:30 AM', '11:30 AM',
                 '04:30 PM', '05:30 PM', '06:30 PM', '07:30 PM', '08:30 PM')  # frontend: src/data/darshan.js
DEFAULT_COUPONS = [{'code': 'PRADOSHAM10', 'off': 10, 'until': '2026-12-31', 'on': True},
                   {'code': 'FIRST15', 'off': 15, 'until': '2027-03-31', 'on': True}]

# First status of a new record. Nothing is paid or confirmed until staff say so.
FIRST_STATUS = {'bookings': 0, 'orders': 'Requested', 'appointments': 'booked'}
DISPATCHED = 4  # booking status "Prasadam dispatched" (frontend: src/lib/stages.js)
STAFF_FIELDS = ('courier', 'tracking', 'video', 'cancelled')
# Written only by temple/payments.py, after Razorpay or Shiprocket has answered
PAYMENT_FIELDS = ('payOrder', 'payPaise', 'paymentId', 'paidAt')
SERVER_FIELDS = (*PAYMENT_FIELDS, 'payments', 'shipmentId', 'courierName', 'pickup', 'courierStatus', 'courierAt',
                 'refunds', 'refunded', 'fullyRefunded')
RENEW_DAYS = 10  # a subscription can be paid again this many days before its month ends (frontend: src/lib/plans.js)


# Shiprocket's shipment_status_id → what staff read. Any other status is shown in Shiprocket's own words.
COURIER_STATUS = {
    6: 'Shipped', 7: 'Delivered', 8: 'Cancelled', 9: 'Coming back', 10: 'Returned', 12: 'Lost', 13: 'Pickup failed', 14: 'Coming back',
    17: 'Out for delivery', 18: 'In transit', 20: 'Pickup failed', 21: 'Not delivered', 25: 'Damaged', 40: 'Coming back',
    41: 'Coming back', 42: 'Picked up', 46: 'Coming back',
}
ORDER_STATUS = ('Requested', 'Processing', 'Packed', 'Shipped', 'Delivered')  # in this order; 'Returned' ends it
ON_THE_WAY = (6, 17, 18, 21, 42)
DELIVERED = 5  # booking status


class Refused(Exception):
    """The request can't be accepted; the message is shown to the visitor."""


def today():
    return datetime.now(IST).date()


def _future_date(value, label='date'):
    try:
        day = date.fromisoformat(str(value or ''))
    except ValueError:
        raise Refused(f'Please choose a valid {label}.')
    if day < today():
        raise Refused('That date has already passed. Please choose another date.')
    return day.isoformat()


def _count(value, low, high, label):
    try:
        n = int(value)
    except (TypeError, ValueError):
        n = 0
    if not low <= n <= high:
        raise Refused(f'{label} must be between {low} and {high}.')
    return n


def _item(collection, slug):
    row = CatalogItem.objects.filter(collection=collection, slug=str(slug or ''), is_active=True).first()
    if not row:
        raise Refused('This item is no longer available. Please refresh the page.')
    return row.data


def _setting(key, default):
    row = SiteSetting.objects.filter(key=key).first()
    return row.value if row and row.value not in (None, '') else default


def _int_setting(key, default):
    try:
        return int(_setting(key, default))
    except (TypeError, ValueError):
        return default


def coupon_percent(code):
    code = str(code or '').strip().upper()
    if not code:
        return 0
    for c in _setting('coupons', DEFAULT_COUPONS):
        if str(c.get('code', '')).upper() == code and c.get('on') and str(c.get('until') or '9999') >= today().isoformat():
            return max(0, min(100, int(c.get('off') or 0)))
    if re.fullmatch(r'RKREF\d{4}', code) and Devotee.objects.filter(profile__refCode=code).exists():
        return 10
    raise Refused('This coupon or referral code is not valid.')


# ---------------------------------------------------------------- one function per record type
def _booking(d):
    pooja = _item('POOJAS', d.get('pooja'))
    pkg = next((p for p in pooja.get('pkgs', []) if d.get('pkg') in (p.get('id'), p.get('name'))), None)
    if not pkg:
        raise Refused('Please choose a package.')
    if pooja.get('stopped'):  # admin panel: "Stop booking"
        raise Refused('Booking for this pooja is closed at the moment.')
    d['date'] = _future_date(d.get('date'))
    if seats_taken('bookings', d['date'], pooja['id']) >= int(pooja.get('capacity') or POOJA_CAPACITY):
        raise Refused('Sorry, this date is now full. Please choose another date.')
    fee = PRASADAM_FEE if d.get('prasadam') and not pooja.get('yagam') else 0
    # half-up like the website's Math.round, so both show the same total
    percent, member = coupon_percent(d.get('coupon')), d.pop('member', None)
    if member and member['off'] >= percent:  # a member's discount and a coupon are not added up, the larger one counts
        percent = member['off']
        d.update(member=member, coupon='')
    discount = (pkg['price'] * percent + 50) // 100
    d.update(name=pooja['name'], pkg=pkg['name'], amount=pkg['price'] + fee - discount, currency='INR')


def _order(d):
    lines, total = [], 0
    for line in d.get('items') or []:
        slug = line.get('id') if isinstance(line, dict) else None
        product = _item('PRASADAM' if str(slug or '').startswith('p-') else 'PRODUCTS', slug)
        qty = _count(line.get('qty'), 1, 100, 'Quantity')
        left = product.get('stock')  # prasadam is not counted
        if left is not None and qty > left:
            raise Refused(f"Sorry, only {left} of {product['name']} left." if left else f"Sorry, {product['name']} is out of stock.")
        lines.append({'id': product['id'], 'name': product['name'], 'qty': qty, 'price': product['price']})
        total += product['price'] * qty
    if not lines:
        raise Refused('Your cart is empty.')
    d.update(items=lines, amount=total + (0 if total >= FREE_SHIPPING_FROM else SHIPPING_FEE))


def take_from_stock(d):
    """After an order is paid. Never below 0: two people can pay for the last one at the same moment."""
    for line in d.get('items') or []:
        item = CatalogItem.objects.select_for_update().filter(collection='PRODUCTS', slug=line['id']).first()
        if item and item.data.get('stock') is not None:
            item.data = {**item.data, 'stock': max(0, item.data['stock'] - line['qty'])}
            item.save()


def _donation(d):
    d['amount'] = _count(d.get('amount'), 11, 10_000_000, 'Donation amount')
    d['pan'] = re.sub(r'\s', '', str(d.get('pan') or '')).upper()
    if not re.fullmatch(r'[A-Z]{5}\d{4}[A-Z]', d['pan']):
        raise Refused('Please enter the PAN: 10 characters, like ABCDE1234F.')
    # both are part of the yearly donation statement to the Income Tax Department (Form 113)
    if not str(d.get('name') or '').strip() or not str(d.get('address') or '').strip():
        raise Refused('Please enter your name and address.')
    d['address'] = str(d['address']).strip()[:300]


def _subscription(d):
    plan = next((r.data for r in CatalogItem.objects.filter(collection='SUB_PLANS', is_active=True)
                 if r.data.get('name') == d.get('plan')), None)
    if not plan:
        raise Refused('This plan is no longer available. Please refresh the page.')
    d.update(price=plan['price'], amount=plan['price'], active=False)


def _membership(d):
    plan = next((r.data for r in CatalogItem.objects.filter(collection='MEMBERSHIP', is_active=True)
                 if r.data.get('name') == d.get('plan')), None)
    if not plan:
        raise Refused('This membership is no longer available. Please refresh the page.')
    d.update(amount=plan['price'], per=plan.get('per'))


def _appointment(d):
    d['date'] = _future_date(d.get('date'))
    same_day = _on_day('appointments', d['date'])
    if len(same_day) >= _int_setting('apptLimit', 5) or any(a.get('time') == d.get('time') for a in same_day):
        raise Refused('Sorry, that slot was just taken. Please pick another time.')


def _darshan(d):
    d['date'] = _future_date(d.get('date'))
    if d['date'] in (_setting('darshanClosed', None) or []):  # admin panel: "Block a date"
        raise Refused('There is no special darshan on that date. Please choose another date.')
    if d.get('slot') not in DARSHAN_SLOTS:
        raise Refused('Please choose a time slot.')
    now = datetime.now(IST)
    if d['date'] == now.date().isoformat() and datetime.strptime(d['slot'], '%I:%M %p').time() <= now.time():
        raise Refused('That time has already passed. Please choose another time.')
    price = DARSHAN_PRICES.get(d.get('type'))
    if not price:
        raise Refused('Please choose a ticket type.')
    d['persons'] = _count(d.get('persons'), 1, 10, 'Persons')
    if seats_taken('darshan', d['date'], d.get('slot')) + d['persons'] > _int_setting('slotcap', DARSHAN_CAPACITY):
        raise Refused('Sorry, this slot does not have enough places left. Please choose another time.')
    d['amount'] = price * d['persons']


def _event(d):
    event = next((r.data for r in CatalogItem.objects.filter(collection='EVENTS', is_active=True)
                  if r.data.get('name') == d.get('event')), None)
    if not event:
        raise Refused('This event is no longer open. Please refresh the page.')
    _future_date(event.get('date'))
    d['seats'] = _count(d.get('seats'), 1, 5, 'Seats')
    taken = sum(int(r.data.get('seats') or 0) for r in RECORD_MODELS['eventRegs'].objects.filter(data__event=event['name'])
                if not _cancelled(r.data))
    if taken + d['seats'] > int(event.get('left') or 0):
        raise Refused('Sorry, there are not enough seats left for this event.')
    d['amount'] = int(event.get('price') or 0) * d['seats']


CHECKS = {'bookings': _booking, 'orders': _order, 'donations': _donation, 'subs': _subscription, 'members': _membership,
          'appointments': _appointment, 'darshan': _darshan, 'eventRegs': _event}


# ---------------------------------------------------------------- subscriptions (paid month by month) and memberships
def add_months(day, months):
    """The same day `months` later, or the last day of a shorter month."""
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))


def paid_until(key, d):
    """How far one more payment made today carries a record: a month, a year, or '' (a lifetime membership)."""
    if key == 'members':
        return add_months(today(), 12).isoformat() if d.get('per') == 'year' else ''
    start = max(d.get('paidUntil') or '', today().isoformat())  # paid early: the next month follows this one
    return add_months(date.fromisoformat(start), 1).isoformat()


def payment_due(key, d):
    if d.get('cancelled'):
        return False
    if key != 'subs' or not d.get('paid') or not d.get('paidUntil'):
        return key == 'subs' or not d.get('paid')
    return d['paidUntil'] <= (today() + timedelta(days=RENEW_DAYS)).isoformat()


def amount_due(key, d):
    return d.get('price') if key == 'subs' else d.get('amount')


def after_payment(key, d, order_id, payment, at):
    """The record after Razorpay received this payment. The same payment is never counted twice."""
    if key == 'subs':
        if any(p['order'] == order_id for p in d.get('payments') or []):
            return d
        until = paid_until(key, d)
        done = {'id': payment['id'], 'order': order_id, 'amount': payment['amount'] / 100, 'at': at, 'until': until}
        return {**d, 'paid': True, 'active': True, 'paymentId': payment['id'], 'paidAt': at, 'paidUntil': until,
                'payments': [*(d.get('payments') or []), done]}
    if d.get('paymentId'):
        return d
    d = {**d, 'paid': True, 'paymentId': payment['id'], 'paidAt': at}
    if key == 'members':
        d['paidUntil'] = paid_until(key, d)
    if d.get('status') == 'Requested':
        d['status'] = 'Processing'
    return d


REFUND_EVENTS = {'refund.created': 'pending', 'refund.processed': 'processed', 'refund.failed': 'failed'}


def after_refund(key, d, refund, state, at):
    """The record after news about a refund made in the Razorpay dashboard. state: 'pending', 'processed' or 'failed'.
    Money that went back completely ends the record: its seat is free again and nothing is sent. Of a subscription, only that month ends."""
    known = {r['id']: r for r in d.get('refunds') or []}
    before = known.get(refund['id'])
    if before and (before['state'] == 'processed' or state == 'pending'):  # messages can come twice or in the wrong order
        return d
    known[refund['id']] = {'id': refund['id'], 'payment': refund['payment_id'], 'amount': refund['amount'] / 100, 'state': state, 'at': at}
    done = [r for r in known.values() if r['state'] == 'processed']
    d = {**d, 'refunds': list(known.values()), 'refunded': round(sum(r['amount'] for r in done), 2)}
    if state != 'processed':
        return d
    back = lambda payment: round(sum(r['amount'] for r in done if r['payment'] == payment), 2)
    if key == 'subs':
        kept = [p for p in d['payments'] if back(p['id']) < p['amount']]
        d['paidUntil'] = max((p['until'] for p in kept), default='')
        everything = not kept
    else:
        everything = back(d['paymentId']) >= (d.get('payPaise') or 0) / 100
    return {**d, 'fullyRefunded': True, 'cancelled': True} if everything else d


def after_courier_status(key, d, code, words, at):
    """A status of the parcel from Shiprocket. Messages can come twice or in the wrong order, so nothing ever goes back a step."""
    if d.get('courierStatus') in ('Delivered', 'Returned') or (at and at < (d.get('courierAt') or '')):
        return d
    d = {**d, 'courierStatus': COURIER_STATUS.get(code) or str(words or '').capitalize()[:40], 'courierAt': at or d.get('courierAt') or ''}
    if d.get('cancelled'):
        return d
    if key == 'bookings':
        if code == 7:
            d['status'] = DELIVERED
    elif code == 10:
        d['status'] = 'Returned'
    elif code == 7 or code in ON_THE_WAY:
        new = 'Delivered' if code == 7 else 'Shipped'
        if d.get('status') in ORDER_STATUS and ORDER_STATUS.index(d['status']) < ORDER_STATUS.index(new):
            d['status'] = new
    return d


def member_discount(devotee, session_key):
    """{plan, off}: the best discount on poojas from a membership that is running, or None. It belongs to the signed-in devotee or,
    for a member who never signed in, to the browser session it was bought in. Never to a mobile number that is only typed in."""
    if devotee:
        given = (devotee.profile or {}).get('membership') or {}  # by staff in Django admin
        ended = given.get('until') and str(given['until']) < today().isoformat()
        rows, plans = RECORD_MODELS['members'].objects.filter(devotee=devotee), set() if ended else {given.get('plan')}
    elif session_key:
        rows, plans = RECORD_MODELS['members'].objects.filter(devotee__isnull=True, session_key=session_key), set()
    else:
        return None
    plans |= {r.data.get('plan') for r in rows if _membership_runs(r.data)}
    if not plans:
        return None
    offers = [{'plan': r.data['name'], 'off': max(0, min(100, int(r.data.get('off') or 0)))}
              for r in CatalogItem.objects.filter(collection='MEMBERSHIP') if r.data.get('name') in plans]
    best = max(offers, key=lambda o: o['off'], default=None)
    return best if best and best['off'] else None


def _membership_runs(d):
    return bool(d.get('paid')) and not d.get('cancelled') and (d.get('per') != 'year' or (d.get('paidUntil') or '') >= today().isoformat())


def membership_of(devotee):
    """The devotee's paid membership that is still running, as {plan, until}, or None."""
    running = [r.data for r in RECORD_MODELS['members'].objects.filter(devotee=devotee) if _membership_runs(r.data)]
    best = max(running, key=lambda d: d.get('amount') or 0, default=None)
    return {'plan': best['plan'], 'until': best.get('paidUntil') or ''} if best else None


# ---------------------------------------------------------------- used by the views
def new_record(key, item, member=None):
    """A visitor's new record with the server's own price and status. member: from member_discount(). Raises Refused."""
    d = {k: v for k, v in item.items() if k not in STAFF_FIELDS + SERVER_FIELDS + ('paidUntil', 'member')}
    if key == 'bookings' and member:
        d['member'] = member
    d['paid'] = False
    d.pop('status', None)
    if key in FIRST_STATUS:
        d['status'] = FIRST_STATUS[key]
    CHECKS[key](d)
    return d


def staff_update(key, old, item):
    """Staff may change everything except what Razorpay and Shiprocket confirmed. The admin page saves whole records,
    so a page opened before the payment must not turn a paid booking back into an unpaid one."""
    d = {k: v for k, v in item.items() if k not in SERVER_FIELDS}
    d.update({k: old[k] for k in SERVER_FIELDS if k in old})
    if old.get('paymentId'):
        d['paid'] = True
    for field in ('tracking', 'courier'):
        if old.get('shipmentId') and old.get(field) and not d.get(field):
            d[field] = old[field]
    if key in ('subs', 'members'):
        if not d.get('paid'):
            d.pop('paidUntil', None)
        elif not old.get('paid'):  # paid at the temple office
            d['paidUntil'] = d.get('paidUntil') or paid_until(key, {k: v for k, v in d.items() if k != 'paidUntil'})
        elif key == 'subs':
            # an admin page opened before the last payment must not shorten the paid time or stop the plan
            d['paidUntil'] = max(old.get('paidUntil') or '', d.get('paidUntil') or '')
            if old.get('refunds'):
                d['paidUntil'] = old.get('paidUntil') or ''
            if not item.get('paid'):
                d['active'] = old.get('active')
        else:
            d['paidUntil'] = old.get('paidUntil') or ''
    if old.get('fullyRefunded'):
        d['cancelled'] = True
    return d


def visitor_update(key, old, item):
    """What a visitor may change on a saved record: only pausing/resuming a paid subscription."""
    if key == 'subs' and old.get('paid') and isinstance(item.get('active'), bool):
        return {**old, 'active': item['active']}
    return old


def _cancelled(d):
    return bool(d.get('cancelled')) or d.get('status') == 'cancelled'


def _on_day(key, day):
    # appointment rows keep "date time" in the column, so match on the start
    rows = RECORD_MODELS[key].objects.filter(date__startswith=day).only('data')
    return [r.data for r in rows if not _cancelled(r.data)]


def seats_taken(key, day, what):
    if key == 'darshan':
        return sum(int(d.get('persons') or 0) for d in _on_day(key, day) if d.get('slot') == what)
    return sum(1 for d in _on_day(key, day) if d.get('pooja') == what)


def seats_payload():
    """Places taken from today on, as plain counts – no names or numbers."""
    since = today().isoformat()
    out = {'bookings': defaultdict(int), 'darshan': defaultdict(int), 'appointments': []}
    for key in out:
        for r in RECORD_MODELS[key].objects.filter(date__gte=since).only('data'):
            d = r.data
            if _cancelled(d):
                continue
            if key == 'bookings':
                out[key][f"{d.get('pooja')}|{d.get('date')}"] += 1
            elif key == 'darshan':
                out[key][f"{d.get('date')}|{d.get('slot')}"] += int(d.get('persons') or 0)
            else:
                out[key].append(f"{d.get('date')}|{d.get('time')}")
    return out
