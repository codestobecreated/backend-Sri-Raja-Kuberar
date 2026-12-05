"""JSON API used by the Next.js frontend (proxied as /api/* on the same origin).

The website keeps working from the browser's storage; these endpoints make the backend the
source of truth: content comes from the database, and every booking, order, donation, etc.
the site saves is sent here.
"""
import json
import random
import re
from collections import defaultdict

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .models import (RECORD_MODELS, CatalogItem, ContactMessage, Devotee, NewsletterSubscriber,
                     OtpCode, SiteSetting)

SESSION_KEY = 'devotee_id'
OTP_TTL_SECONDS = 10 * 60
OTP_MAX_ATTEMPTS = 5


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
    return Devotee.objects.filter(pk=pk).first() if pk else None


def is_staff(devotee):
    return bool(devotee) and (devotee.is_staff or devotee.mobile in settings.RK_STAFF_MOBILES)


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
    if not devotee or not (devotee.name or devotee.profile):
        return None
    return {**(devotee.profile or {}), 'name': devotee.name or (devotee.profile or {}).get('name') or 'Devotee',
            'mobile': (devotee.profile or {}).get('mobile') or devotee.mobile, 'guest': False}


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
    return {
        'auth': {'devotee': bool(devotee), 'staff': is_staff(devotee), 'mobile': devotee.mobile if devotee else None},
        'profile': {'user': user_payload(devotee), 'family': devotee.family if devotee else None,
                    'addresses': devotee.addresses if devotee else None},
        'records': owned_records(request, devotee),
        'settings': settings_payload(is_staff(devotee)),
        'events': event_seats(),
    }


def js_response(source):
    resp = HttpResponse(source, content_type='text/javascript; charset=utf-8')
    resp['Cache-Control'] = 'no-store'
    return resp


def js_json(value):
    # JSON is valid JS; escape "</" so the payload can never close a <script> element
    return json.dumps(value, ensure_ascii=False).replace('</', '<\\/')


# ---------------------------------------------------------------- content & state (loaded as <script>)
@require_GET
def catalog_js(request):
    """Website content from the database, replacing the defaults in assets/data.js in place."""
    lists, objects = defaultdict(list), {}
    for item in CatalogItem.objects.filter(is_active=True).order_by('collection', 'position', 'id'):
        if item.collection in CatalogItem.OBJECTS:
            objects[item.collection] = item.data
        else:
            lists[item.collection].append(item.data)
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
    code = settings.RK_DEMO_OTP or f'{random.randint(0, 9999):04d}'
    OtpCode.objects.create(mobile=mobile, code=code)
    # TODO: send `code` by SMS / WhatsApp gateway here. Until then it is shown in the server log.
    print(f'[OTP] {mobile}: {code}')
    return JsonResponse({'ok': True, 'demo_code': settings.RK_DEMO_OTP or None})


@require_POST
def otp_verify(request):
    data = body(request)
    mobile, code = norm_mobile(data.get('mobile')), str(data.get('code', '')).strip()
    otp = OtpCode.objects.filter(mobile=mobile, used=False).first() if mobile else None
    expired = otp and (timezone.now() - otp.created_at).total_seconds() > OTP_TTL_SECONDS
    if not otp or expired or otp.attempts >= OTP_MAX_ATTEMPTS:
        return JsonResponse({'ok': False, 'error': 'OTP expired – please request a new one'}, status=400)
    if otp.code != code:
        otp.attempts += 1
        otp.save(update_fields=['attempts'])
        return JsonResponse({'ok': False, 'error': 'Incorrect OTP'}, status=400)
    otp.used = True
    otp.save(update_fields=['used'])

    old_session = request.session.session_key
    devotee, _ = Devotee.objects.get_or_create(mobile=mobile)
    devotee.last_login = timezone.now()
    devotee.save(update_fields=['last_login'])
    request.session.cycle_key()
    request.session[SESSION_KEY] = devotee.pk
    # whatever this browser booked before signing in now belongs to the devotee
    if old_session:
        for model in RECORD_MODELS.values():
            model.objects.filter(devotee__isnull=True, session_key=old_session).update(devotee=devotee)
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
        devotee.name = str(value.get('name') or devotee.name)[:120]
        devotee.profile = {k: v for k, v in value.items() if k not in ('guest',)}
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

    def may_edit(rec):
        if staff:
            return True
        if devotee:
            return rec.devotee_id == devotee.pk or (rec.devotee_id is None and rec.session_key == skey)
        return rec.devotee_id is None and rec.session_key == skey

    saved, rejected = [], []
    with transaction.atomic():
        for item in data.get('upsert') or []:
            ref = str(item.get('id') or '')[:40] if isinstance(item, dict) else ''
            if not ref:
                continue
            rec = model.objects.filter(ref=ref).first()
            if rec is None:
                rec = model(ref=ref, devotee=devotee, session_key=skey)
            elif not may_edit(rec):
                rejected.append(ref)
                continue
            rec.data = item
            rec.save()
            saved.append(ref)
        for ref in data.get('delete') or []:
            rec = model.objects.filter(ref=str(ref)).first()
            if rec and may_edit(rec):
                rec.delete()
    return JsonResponse({'ok': True, 'saved': saved, 'rejected': rejected})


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


# ---------------------------------------------------------------- enquiries
@require_POST
def contact(request):
    data = body(request)
    if not str(data.get('message') or '').strip():
        return JsonResponse({'ok': False, 'error': 'Message is required'}, status=400)
    ContactMessage.objects.create(
        name=str(data.get('name') or '')[:120], email=str(data.get('email') or '')[:200],
        mobile=str(data.get('mobile') or '')[:20], subject=str(data.get('subject') or '')[:200],
        message=str(data.get('message'))[:5000], data=data)
    return JsonResponse({'ok': True})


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
