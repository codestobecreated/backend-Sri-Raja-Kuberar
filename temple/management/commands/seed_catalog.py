import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from temple.models import CatalogItem

SEED = Path(__file__).resolve().parents[2] / 'seed' / 'catalog.json'


class Command(BaseCommand):
    help = 'Load the website content (poojas, temples, products …) from temple/seed/catalog.json'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Replace existing content items with the seed file')

    @transaction.atomic
    def handle(self, *args, reset=False, **opts):
        data = json.loads(SEED.read_text(encoding='utf-8'))
        if reset:
            CatalogItem.objects.all().delete()
        created = 0
        for collection, value in data.items():
            if collection in CatalogItem.OBJECTS:
                items = [('main', value)]
            else:
                items = [(self.slug(item, i), item) for i, item in enumerate(value)]
            for position, (slug, item) in enumerate(items):
                _, was_created = CatalogItem.objects.get_or_create(
                    collection=collection, slug=slug, defaults={'data': item, 'position': position})
                created += was_created
        self.stdout.write(self.style.SUCCESS(f'Content items created: {created} (existing items left unchanged)'))

    @staticmethod
    def slug(item, index):
        if isinstance(item, dict) and item.get('id'):
            return str(item['id'])[:80]
        return f'item-{index + 1}'
