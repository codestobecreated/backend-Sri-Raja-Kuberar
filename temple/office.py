"""What staff change in the website's admin panel: pooja dates and prices, products and stock, and answered enquiries."""
import re
from datetime import date

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import views
from .models import CatalogItem, ContactMessage, NewsletterSubscriber

HIGHEST_PRICE, HIGHEST_STOCK = 1_000_000, 100_000


class Wrong(Exception):
    """Something typed in can't be right; the message is shown to staff."""


def refuse(error, status=400):
    return JsonResponse({'ok': False, 'error': error}, status=status)


def _staff(request):
    return views.is_staff(views.current_devotee(request))


def _number(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise Wrong(f'{label} must be a whole number from {low} to {high}.')
    return value


def _day(value, label):
    try:
        if re.fullmatch(r'\d{4}-\d\d-\d\d', str(value)):
            return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    raise Wrong(f'Please enter the {label}.')


def _change_pooja(d, patch):
    if 'stopped' in patch:
        d['stopped'] = patch['stopped'] is True
    if 'prices' in patch:
        prices = patch['prices'] if isinstance(patch['prices'], dict) else {}
        d['pkgs'] = [{**p, 'price': _number(prices[p['id']], 1, HIGHEST_PRICE, f"The price for {p['name']}")} if p['id'] in prices else p
                     for p in d['pkgs']]
        for p in d['pkgs']:  # the crossed-out price is only true while it is higher
            if p['id'] in prices and (p.get('mrp') or 0) <= p['price']:
                p.pop('mrp', None)
    if 'date' in patch and not d.get('daily'):
        d['date'], d['cutoff'] = _day(patch['date'], 'pooja date'), _day(patch.get('cutoff'), 'last day to book')
        if d['cutoff'] > d['date']:
            raise Wrong('The last day to book can not be after the pooja.')


def _change_product(d, patch):
    if 'stock' in patch:
        d['stock'] = _number(patch['stock'], 0, HIGHEST_STOCK, 'Stock')
    if 'price' in patch or 'mrp' in patch:
        price, mrp = (_number(patch.get(k, d.get(k)), 1, HIGHEST_PRICE, label) for k, label in (('price', 'The price'), ('mrp', 'The MRP')))
        if price > mrp:
            raise Wrong('The price can not be higher than the MRP printed on the pack.')
        d.update(price=price, mrp=mrp)


CHANGES = {'POOJAS': _change_pooja, 'PRODUCTS': _change_product}


def _for_staff(item):
    return {**item.data, 'id': item.slug, 'shown': item.is_active}


@require_GET
def catalog(request):
    """Poojas and products with the hidden ones."""
    if not _staff(request):
        return refuse('Staff only', 403)
    rows = CatalogItem.objects.filter(collection__in=CHANGES).order_by('position', 'id')
    return JsonResponse({'ok': True, **{c: [_for_staff(r) for r in rows if r.collection == c] for c in CHANGES}})


@require_POST
def catalog_change(request):
    if not _staff(request):
        return refuse('Staff only', 403)
    data = views.body(request)
    collection, patch = data.get('collection'), data.get('patch')
    if collection not in CHANGES or not isinstance(patch, dict):
        return refuse('Invalid request')
    with transaction.atomic():
        item = CatalogItem.objects.select_for_update().filter(collection=collection, slug=str(data.get('id') or '')).first()
        if not item:
            return refuse('This item was not found.', 404)
        d = {**item.data}
        try:
            CHANGES[collection](d, patch)
        except Wrong as e:
            return refuse(str(e))
        if 'shown' in patch:
            item.is_active = patch['shown'] is True
        item.data = d
        item.save()
    return JsonResponse({'ok': True, 'item': _for_staff(item)})


def _enquiry(m):
    return {'id': m.pk, 'name': m.name, 'mobile': m.mobile, 'email': m.email, 'subject': m.subject, 'message': m.message,
            'answered': (m.data or {}).get('answered') is True, 'created': m.created_at.isoformat()}


@require_GET
def enquiries(request):
    if not _staff(request):
        return refuse('Staff only', 403)
    return JsonResponse({'ok': True, 'enquiries': [_enquiry(m) for m in ContactMessage.objects.all()],
                         'newsletter': [{'email': s.email, 'since': s.created_at.isoformat()} for s in NewsletterSubscriber.objects.all()]})


@require_POST
def enquiry_change(request):
    if not _staff(request):
        return refuse('Staff only', 403)
    data = views.body(request)
    message = ContactMessage.objects.filter(pk=data.get('id')).first() if type(data.get('id')) is int else None
    if not message:
        return refuse('This enquiry was not found.', 404)
    message.data = {**(message.data or {}), 'answered': data.get('answered') is True}
    message.save(update_fields=['data'])
    return JsonResponse({'ok': True, 'enquiry': _enquiry(message)})
