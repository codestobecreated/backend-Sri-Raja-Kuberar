"""JSON API used by the Next.js frontend (proxied as /api/* on the same origin).

The website keeps working from the browser's storage; these endpoints make the backend the
source of truth: content comes from the database, and every booking, order, donation, etc.
the site saves is sent here.
"""
import json
import re
import secrets
from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import gateways, mails, reviews, rules
from .models import (RECORD_MODELS, CatalogItem, ContactMessage, Devotee, NewsletterSubscriber,
                     OtpCode, SiteSetting)

SESSION_KEY = 'devotee_id'
PASSWORD_KEY = 'devotee_password'  # tied to the password, so that a new one signs out the other devices
OTP_TTL_SECONDS = 10 * 60
OTP_MAX_ATTEMPTS = 5
OTP_MAX_PER_HOUR = 5


# ---------------------------------------------------------------- helpers
def norm_mobile(value):
    digits = re.sub(r'\D', '', str(value or ''))
    return digits[-10:] if len(digits) >= 10 else ''


def body(request):
    try:
        return json.loads(request.body or b'{}')
    except ValueError:
        return {}


def current_devotee(request):
    pk = request.session.get(SESSION_KEY)
    devotee = Devotee.objects.filter(pk=pk).first() if pk else None
    if devotee and not constant_time_compare(request.session.get(PASSWORD_KEY, ''), password_mark(devotee)):
        return None
    return devotee


def password_mark(devotee):
    return salted_hmac('temple.devotee', devotee.password).hexdigest() if devotee.password else ''


def remember_password(request, devotee):
    request.session[PASSWORD_KEY] = password_mark(devotee)


def sign_in(request, devotee, remember=True):
    """remember: for 90 days, else until the browser is closed"""
    old_session = request.session.session_key
    devotee.last_login = timezone.now()
    devotee.save(update_fields=['last_login'])
    request.session.cycle_key()
    request.session[SESSION_KEY] = devotee.pk
    remember_password(request, devotee)
    request.session.set_expiry(None if remember else 0)
    # whatever this browser booked before signing in now belongs to the devotee
    if old_session:
        for model in RECORD_MODELS.values():
            model.objects.filter(devotee__isnull=True, session_key=old_session).update(devotee=devotee)


def is_staff_number(devotee):
    if not settings.DEBUG and devotee.mobile == settings.RK_DEMO_STAFF_MOBILE:
        return False
    return devotee.is_staff or devotee.mobile in settings.RK_STAFF_MOBILES


def is_staff(devotee):
    """Only with a mobile number proven by OTP: anybody can type a staff number into the sign-up form."""
    return bool(devotee) and devotee.mobile_verified and is_staff_number(devotee)


def may_edit(request, rec):
    """Staff, the devotee who made the record, or (made without login) the same browser session."""
    devotee, skey = current_devotee(request), request.session.session_key
    if is_staff(devotee):
        return True
    guest_here = rec.devotee_id is None and bool(skey) and rec.session_key == skey
    return guest_here or (devotee is not None and rec.devotee_id == devotee.pk)


def session_key(request):
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def owned_records(request, devotee):
    """Records that belong to this visitor: their devotee account, or (signed out) this browser session."""
    out = {}
    for key, model in RECORD_MODELS.items():
        if devotee:
            qs = model.objects.filter(devotee=devotee)
        elif request.session.session_key:
            qs = model.objects.filter(devotee__isnull=True, session_key=request.session.session_key)
        else:
            qs = model.objects.none()
        out[key] = [r.data for r in qs.order_by('-created_at')]
    return out


def user_payload(devotee):
    # a devotee who never saved a profile (e.g. verified a mobile during guest checkout) has none yet
    if not devotee or not (devotee.name or devotee.profile or devotee.password):
        return None
    membership = rules.membership_of(devotee) or (devotee.profile or {}).get('membership')  # paid online, or given by staff
    return {**(devotee.profile or {}), 'membership': membership, 'name': devotee.name or (devotee.profile or {}).get('name') or 'Devotee',
            'mobile': (devotee.profile or {}).get('mobile') or devotee.mobile, 'guest': False,
            'login': devotee.mobile, 'email': devotee.email or '', 'hasPassword': bool(devotee.password)}


def settings_payload(staff=False):
    qs = SiteSetting.objects.exclude(key__in=settings.RK_PRIVATE_SETTINGS)
    if not staff:
        qs = qs.exclude(key__in=settings.RK_STAFF_SETTINGS)
    return {s.key: s.value for s in qs}


def event_seats():
    """Seats booked per event id (the website's `events` counter), from all registrations."""
    by_name = defaultdict(int)
    for r in RECORD_MODELS['eventRegs'].objects.all().only('data'):
        try:
            by_name[r.data.get('event')] += int(r.data.get('seats') or 0)
        except (TypeError, ValueError):
            pass
    seats = {}
    for item in CatalogItem.objects.filter(collection='EVENTS'):
        name = item.data.get('name') if isinstance(item.data, dict) else None
        if name in by_name:
            seats[item.data.get('id', item.slug)] = by_name[name]
    return seats


def state_payload(request):
    devotee = current_devotee(request)
    own = owned_records(request, devotee)
    return {
        'auth': {'devotee': bool(devotee), 'staff': is_staff(devotee), 'mobile': devotee.mobile if devotee else None},
        'profile': {'user': user_payload(devotee), 'family': devotee.family if devotee else None,
                    'addresses': devotee.addresses if devotee else None},
        'records': own,
        'reviews': reviews.of_visitor(own),
        'member': rules.member_discount(devotee, request.session.session_key),
        'settings': settings_payload(is_staff(devotee)),
        'events': event_seats(),
        'seats': rules.seats_payload(),
        'online': {'pay': gateways.payments_on(), 'ship': gateways.shipping_on()},
    }


def js_response(source):
    resp = HttpResponse(source, content_type='text/javascript; charset=utf-8')
    resp['Cache-Control'] = 'no-store'
    return resp


def js_json(value):
    # JSON is valid JS; escape "</" so the payload can never close a <script> element
    return json.dumps(value, ensure_ascii=False).replace('</', '<\\/')


# ---------------------------------------------------------------- content & state (loaded as <script>)
def catalog_payload():
    """Active website content: collections as lists, and the single objects (site, hospital …)."""
    lists, objects = defaultdict(list), {}
    for item in CatalogItem.objects.filter(is_active=True).order_by('collection', 'position', 'id'):
        if item.collection in CatalogItem.OBJECTS:
            objects[item.collection] = item.data
        else:
            lists[item.collection].append(item.data)
    lists['REVIEWS'] = reviews.published()  # never typed in: only what devotees wrote after a paid request
    return {'lists': lists, 'objects': objects}


@require_GET
def catalog(request):
    """Website content for the Next.js server (frontend/src/lib/content.js)."""
    return JsonResponse(catalog_payload())


@require_GET
@ensure_csrf_cookie
def state(request):
    """This visitor's session, records, the site settings and the places taken (frontend/src/lib/store/sync.js)."""
    payload = state_payload(request)
    if payload['member']:
        request.session.modified = True  # a member's session starts its 90 days again at every visit
    resp = JsonResponse(payload)
    resp['Cache-Control'] = 'no-store'
    return resp


# catalog.js and state.js serve the website version before the React rewrite. Remove them once that is live.
@require_GET
def catalog_js(request):
    """Website content from the database, replacing the defaults in assets/data.js in place."""
    content = catalog_payload()
    lists, objects = content['lists'], content['objects']
    lines = ['// Website content from the Django backend (temple.CatalogItem)', '(function () {']
    for name, items in lists.items():
        lines.append(f'  if (typeof {name} !== "undefined") {name}.splice(0, {name}.length, ...{js_json(items)});')
    for name, obj in objects.items():
        lines.append(f'  if (typeof {name} !== "undefined") Object.assign({name}, {js_json(obj)});')
    lines.append('  window.RK_CATALOG_FROM_SERVER = true;')
    lines.append('})();')
    return js_response('\n'.join(lines))


@require_GET
@ensure_csrf_cookie
def state_js(request):
    """This visitor's session, records and the site settings, as `window.RK_SERVER`."""
    return js_response(f'window.RK_SERVER = {js_json(state_payload(request))};')


# ---------------------------------------------------------------- OTP login
@require_POST
def otp_send(request):
    mobile = norm_mobile(body(request).get('mobile'))
    if not mobile:
        return JsonResponse({'ok': False, 'error': 'Enter a valid mobile number'}, status=400)
    if not settings.RK_DEMO_OTP:
        # TODO: send the code by SMS / WhatsApp gateway here, then drop this staff-only check.
        # Until then only staff can sign in, with the code from the server log.
        if not is_staff_number(Devotee.objects.filter(mobile=mobile).first() or Devotee(mobile=mobile)):
            return JsonResponse({'ok': False, 'error': 'OTP login is not available yet. You can book without logging in, '
                                                       'or contact us on WhatsApp.'}, status=503)
        since = timezone.now() - timedelta(hours=1)
        if OtpCode.objects.filter(mobile=mobile, purpose=OtpCode.LOGIN, created_at__gte=since).count() >= OTP_MAX_PER_HOUR:
            return JsonResponse({'ok': False, 'error': 'Too many OTP requests. Please try again in an hour.'}, status=429)
    code = settings.RK_DEMO_OTP or f'{secrets.randbelow(1_000_000):06d}'
    OtpCode.objects.create(mobile=mobile, code=code)
    print(f'[OTP] {mobile}: {code}', flush=True)
    return JsonResponse({'ok': True, 'demo_code': settings.RK_DEMO_OTP or None})


@require_POST
def otp_verify(request):
    data = body(request)
    mobile, code = norm_mobile(data.get('mobile')), str(data.get('code', '')).strip()
    otp = OtpCode.objects.filter(mobile=mobile, purpose=OtpCode.LOGIN, used=False).first() if mobile else None
    expired = otp and (timezone.now() - otp.created_at).total_seconds() > OTP_TTL_SECONDS
    if not otp or expired or otp.attempts >= OTP_MAX_ATTEMPTS:
        return JsonResponse({'ok': False, 'error': 'OTP expired – please request a new one'}, status=400)
    if otp.code != code:
        otp.attempts += 1
        otp.save(update_fields=['attempts'])
        return JsonResponse({'ok': False, 'error': 'Incorrect OTP'}, status=400)
    otp.used = True
    otp.save(update_fields=['used'])

    devotee, _ = Devotee.objects.get_or_create(mobile=mobile)
    if not devotee.mobile_verified:
        known = current_devotee(request)
        if not known or known.pk != devotee.pk:
            # somebody else may have signed up with this number: their password and email address must not open it any more
            devotee.password, devotee.email = '', None
        devotee.mobile_verified = True
        devotee.save(update_fields=['password', 'email', 'mobile_verified'])
    sign_in(request, devotee)
    return JsonResponse({'ok': True, 'state': state_payload(request)})


@require_POST
def logout(request):
    request.session.flush()
    return JsonResponse({'ok': True})


# ---------------------------------------------------------------- profile (user, family, addresses)
@require_POST
def profile(request):
    devotee = current_devotee(request)
    if not devotee:
        return JsonResponse({'ok': False, 'error': 'Not signed in'}, status=403)
    data = body(request)
    key, value = data.get('key'), data.get('value')
    if key == 'user' and isinstance(value, dict):
        if value.get('idLast4'):
            value['idLast4'] = str(value['idLast4'])[-4:]  # never a whole ID number
        devotee.name = str(value.get('name') or devotee.name)[:120]
        # membership is given by staff (Django admin) once it is paid, never by the visitor's own browser
        kept = {k: v for k, v in (devotee.profile or {}).items() if k == 'membership'}
        devotee.profile = {**{k: v for k, v in value.items() if k not in ('guest', 'membership', 'login', 'email', 'hasPassword')}, **kept}
    elif key == 'family' and isinstance(value, list):
        devotee.family = value
    elif key == 'addresses' and isinstance(value, list):
        devotee.addresses = value
    else:
        return JsonResponse({'ok': False, 'error': 'Unknown profile key'}, status=400)
    devotee.save()
    return JsonResponse({'ok': True})


# ---------------------------------------------------------------- records
@require_POST
def records(request, key):
    model = RECORD_MODELS.get(key)
    if not model:
        return JsonResponse({'ok': False, 'error': 'Unknown record type'}, status=404)
    devotee, data = current_devotee(request), body(request)
    staff, skey = is_staff(devotee), session_key(request)

    member = rules.member_discount(devotee, skey) if key == 'bookings' else None

    saved, rejected, errors, items = [], [], {}, {}
    with transaction.atomic():
        for item in data.get('upsert') or []:
            ref = str(item.get('id') or '')[:40] if isinstance(item, dict) else ''
            if not ref:
                continue
            rec = model.objects.filter(ref=ref).first()
            if rec is not None and not may_edit(request, rec):
                rejected.append(ref)
                continue
            try:
                if rec is None:
                    rec = model(ref=ref, devotee=devotee, session_key=skey)
                    rec.data = rules.new_record(key, item, member)
                else:
                    rec.data = rules.staff_update(key, rec.data, item) if staff else rules.visitor_update(key, rec.data, item)
            except rules.Refused as e:
                rejected.append(ref)
                errors[ref] = str(e)
                continue
            rec.save()
            saved.append(ref)
            items[ref] = rec.data
        for ref in (data.get('delete') or []) if staff else []:
            rec = model.objects.filter(ref=str(ref)).first()
            if rec:
                rec.delete()
    return JsonResponse({'ok': True, 'saved': saved, 'rejected': rejected, 'errors': errors, 'items': items})


# ---------------------------------------------------------------- website admin panel (/admin page)
@require_GET
def admin_state(request):
    if not is_staff(current_devotee(request)):
        return JsonResponse({'ok': False, 'error': 'Staff only'}, status=403)
    all_records = {key: [r.data for r in model.objects.order_by('-created_at')] for key, model in RECORD_MODELS.items()}
    return JsonResponse({'ok': True, 'records': all_records, 'settings': settings_payload(staff=True)})


@require_POST
def site_setting(request):
    if not is_staff(current_devotee(request)):
        return JsonResponse({'ok': False, 'error': 'Staff only'}, status=403)
    data = body(request)
    key = str(data.get('key') or '')[:60]
    if not key or key in settings.RK_PRIVATE_SETTINGS:
        return JsonResponse({'ok': False, 'error': 'Invalid key'}, status=400)
    if data.get('value') is None:
        SiteSetting.objects.filter(key=key).delete()
    else:
        SiteSetting.objects.update_or_create(key=key, defaults={'value': data['value']})
    return JsonResponse({'ok': True})


# ---------------------------------------------------------------- tracking without login
# What someone with the request ID and the mobile number may see: no names, address, amounts or contact details
TRACK_FIELDS = {
    'bookings': ('id', 'pooja', 'name', 'date', 'time', 'status', 'paid', 'cancelled', 'prasadam', 'dakshinai', 'courier', 'shipmentId', 'created'),
    'orders': ('id', 'items', 'status', 'paid', 'cancelled', 'tracking', 'courierName', 'shipmentId', 'created'),
    'darshan': ('id', 'date', 'slot', 'persons', 'paid', 'cancelled', 'created'),
    'eventRegs': ('id', 'event', 'paid', 'cancelled', 'created'),
}
TRACK_MISSES_PER_HOUR = 10  # for one mobile number, so that IDs can't be guessed


@require_POST
def track(request):
    data = body(request)
    ref, mobile = str(data.get('id') or '').strip().upper()[:40], norm_mobile(data.get('mobile'))
    if not ref or not mobile:
        return JsonResponse({'ok': False, 'error': 'none'}, status=404)
    counter = f'track:{mobile}'
    if cache.get(counter, 0) >= TRACK_MISSES_PER_HOUR:
        return JsonResponse({'ok': False, 'error': 'wait'}, status=429)
    for key, fields in TRACK_FIELDS.items():
        rec = RECORD_MODELS[key].objects.filter(ref=ref).first()
        if rec and norm_mobile(rec.data.get('mobile')) == mobile:
            item = {k: rec.data[k] for k in fields if k in rec.data}
            if key == 'orders':
                item['items'] = [{k: i.get(k) for k in ('id', 'name', 'qty')} for i in item.get('items') or []]
            return JsonResponse({'ok': True, 'kind': key, 'item': item})
    cache.set(counter, cache.get(counter, 0) + 1, 3600)
    return JsonResponse({'ok': False, 'error': 'none'}, status=404)


# ---------------------------------------------------------------- enquiries
@require_POST
def contact(request):
    data = body(request)
    if not str(data.get('message') or '').strip():
        return JsonResponse({'ok': False, 'error': 'Message is required'}, status=400)
    if not norm_mobile(data.get('mobile')) and '@' not in str(data.get('email') or ''):
        return JsonResponse({'ok': False, 'error': 'A mobile number or email is required'}, status=400)
    enquiry = ContactMessage.objects.create(
        name=str(data.get('name') or '')[:120], email=str(data.get('email') or '').strip()[:200],
        mobile=str(data.get('mobile') or '')[:20], subject=str(data.get('subject') or '')[:200],
        message=str(data.get('message'))[:5000], data={k: v for k, v in data.items() if k != 'answered'})
    return JsonResponse({'ok': True, 'thanks': mails.enquiry_received(enquiry)})


@require_POST
def newsletter(request):
    email = str(body(request).get('email') or '').strip().lower()[:254]
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        return JsonResponse({'ok': False, 'error': 'Invalid email'}, status=400)
    NewsletterSubscriber.objects.get_or_create(email=email)
    return JsonResponse({'ok': True})


@require_GET
def health(request):
    return JsonResponse({'ok': True})
