"""Reviews by devotees: one for each paid pooja, order or darshan that is over. The office reads it before it is on the website."""
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import rules, views
from .models import RECORD_MODELS, Review

KINDS = ('bookings', 'orders', 'darshan')
VIDEO_SENT = 3  # booking status (frontend: src/lib/stages.js)
NAME_LENGTH, TEXT_LENGTH = 60, 1000


def is_over(key, d):
    """Paid, and the devotee has had what the review is about."""
    if not d.get('paid') or d.get('cancelled') or d.get('fullyRefunded'):
        return False
    if key == 'orders':
        return d.get('status') == 'Delivered'
    past = bool(d.get('date')) and str(d['date']) < rules.today().isoformat()
    return past or (key == 'bookings' and (d.get('status') or 0) >= VIDEO_SENT)


def about(key, d):
    """What the visitor reads about the request; `pooja` is the id of the pooja's page"""
    return {'id': d.get('id'), 'kind': key, 'pooja': d.get('pooja') if key == 'bookings' else '',
            'title': d.get('name') if key == 'bookings' else '', 'date': d.get('date') if key != 'orders' else ''}


def of_visitor(records):
    """→ { open: requests they can review, mine: what they have written }, from their own records"""
    own = {d.get('id'): (key, d) for key in KINDS for d in records.get(key) or []}
    if not own:
        return {'open': [], 'mine': []}
    written = {r.ref: r for r in Review.objects.filter(ref__in=list(own))}
    return {
        'open': [about(key, d) for ref, (key, d) in own.items() if ref not in written and is_over(key, d)],
        'mine': [{**about(*own[r.ref]), 'state': r.state, 'rating': r.rating, 'text': r.text, 'reply': r.reply} for r in written.values()],
    }


def published():
    """The reviews on the website. No request ID or mobile number."""
    return [{'id': r.pk, 'kind': r.kind, 'pooja': r.pooja, 'title': r.title, 'name': r.name, 'city': r.city, 'rating': r.rating,
             'text': r.text, 'reply': r.reply, 'date': r.created_at.date().isoformat()} for r in Review.objects.filter(state=Review.APPROVED)]


def refuse(error, status=400):
    return JsonResponse({'ok': False, 'error': error}, status=status)


def _is_owner(request, rec):
    """The devotee's account or this browser. Staff may edit every record, but not write a review for a devotee."""
    devotee, skey = views.current_devotee(request), request.session.session_key
    if rec.devotee_id:
        return devotee is not None and rec.devotee_id == devotee.pk
    return bool(skey) and rec.session_key == skey


def _find(request, data):
    """→ (key, record, None) or (None, None, error answer). It belongs to this visitor, or they know its mobile number."""
    ref, mobile = str(data.get('id') or '').strip().upper()[:40], views.norm_mobile(data.get('mobile'))
    key, rec = next(((k, r) for k in KINDS for r in RECORD_MODELS[k].objects.filter(ref=ref)), (None, None))
    if not (rec and _is_owner(request, rec)):
        counter = f'track:{mobile}'  # the same count as for the tracking page
        if mobile and cache.get(counter, 0) >= views.TRACK_MISSES_PER_HOUR:
            return None, None, refuse('wait', 429)
        if not rec or not mobile or views.norm_mobile(rec.data.get('mobile')) != mobile:
            if mobile:
                cache.set(counter, cache.get(counter, 0) + 1, 3600)
            return None, None, refuse('none', 404)
    if Review.objects.filter(ref=ref).exists():
        return None, None, refuse('done')
    if not is_over(key, rec.data):
        return None, None, refuse('early')
    return key, rec, None


@require_POST
def find(request):
    key, rec, error = _find(request, views.body(request))
    return error or JsonResponse({'ok': True, 'item': about(key, rec.data)})


@require_POST
def write(request):
    data = views.body(request)
    key, rec, error = _find(request, data)
    if error:
        return error
    name, city, text = (str(data.get(k) or '').strip() for k in ('name', 'city', 'text'))
    rating = data.get('rating')
    if type(rating) is not int or not 1 <= rating <= 5 or not name or not text or len(text) > TEXT_LENGTH:
        return refuse('incomplete')
    subject = about(key, rec.data)
    try:
        with transaction.atomic():
            Review.objects.create(ref=rec.ref, kind=key, pooja=str(subject['pooja'] or '')[:80], title=str(subject['title'] or '')[:200],
                                  name=name[:NAME_LENGTH], city=city[:NAME_LENGTH], rating=rating, text=text)
    except IntegrityError:  # sent twice at the same moment
        return refuse('done')
    return JsonResponse({'ok': True})


# ---------------------------------------------------------------- admin panel
def _for_staff(r):
    return {'id': r.pk, 'ref': r.ref, 'kind': r.kind, 'title': r.title, 'name': r.name, 'city': r.city, 'rating': r.rating, 'text': r.text,
            'reply': r.reply, 'state': r.state, 'date': r.created_at.date().isoformat()}


def _staff(request):
    return views.is_staff(views.current_devotee(request))


@require_GET
def staff_list(request):
    if not _staff(request):
        return refuse('Staff only', 403)
    return JsonResponse({'ok': True, 'reviews': [_for_staff(r) for r in Review.objects.all()]})


@require_POST
def staff_change(request):
    """Approve, hide or answer. The devotee's words and stars can't be changed."""
    if not _staff(request):
        return refuse('Staff only', 403)
    data = views.body(request)
    review = Review.objects.filter(pk=data.get('id')).first() if type(data.get('id')) is int else None
    if not review:
        return refuse('none', 404)
    if 'state' in data:
        if data['state'] not in dict(Review.STATES):
            return refuse('Invalid state')
        review.state = data['state']
    if 'reply' in data:
        review.reply = str(data['reply'] or '').strip()[:TEXT_LENGTH]
    review.save()
    return JsonResponse({'ok': True, 'review': _for_staff(review)})
