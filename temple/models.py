from django.db import models


# ---------------------------------------------------------------- Devotees & OTP
class Devotee(models.Model):
    """A website user, identified by mobile number. Logs in with a password (accounts.py) or an OTP."""
    mobile = models.CharField(max_length=15, unique=True, help_text='Last 10 digits of the mobile number')
    # null, not '': two devotees without an address must not clash
    email = models.EmailField(max_length=254, unique=True, null=True, blank=True, help_text='Lower case. For logging in and for a forgotten password')
    name = models.CharField(max_length=120, blank=True)
    password = models.CharField(max_length=128, blank=True, editable=False)  # hashed by Django
    mobile_verified = models.BooleanField(default=False, help_text='Set when the devotee signs in with an OTP. Staff rights need it')
    is_staff = models.BooleanField(default=False, help_text='Can use the website admin panel (/admin page)')
    profile = models.JSONField(default=dict, blank=True, help_text='Other profile fields: country code, refCode, membership, reminders…')
    family = models.JSONField(default=list, blank=True, help_text='Saved family profiles')
    addresses = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name or "Devotee"} ({self.mobile})'


class OtpCode(models.Model):
    LOGIN, RESET = 'login', 'reset'
    purpose = models.CharField(max_length=10, choices=[(LOGIN, 'Login'), (RESET, 'New password')], default=LOGIN)
    mobile = models.CharField(max_length=15, db_index=True)
    code = models.CharField(max_length=6)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'OTP code'


# ---------------------------------------------------------------- Bookings, orders, donations …
class Record(models.Model):
    """Base for everything a devotee creates on the site.

    `ref` is the id the website generates (e.g. RK2612051234), `data` is the full object the
    website stores, and the other columns are copied out of it for searching in Django admin.
    """
    ref = models.CharField('ID', max_length=40, unique=True)
    devotee = models.ForeignKey(Devotee, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    session_key = models.CharField(max_length=40, blank=True, db_index=True, editable=False)
    title = models.CharField(max_length=200, blank=True)
    contact_name = models.CharField('Name', max_length=120, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=40, blank=True)
    date = models.CharField(max_length=20, blank=True, help_text='Pooja / slot / appointment date')
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # website field → column, per record type
    TITLE_FIELD = 'name'
    NAME_FIELD = 'contact'
    STATUS_LABELS = None

    class Meta:
        abstract = True
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.ref} – {self.title}'

    def fill_columns(self):
        d = self.data or {}
        self.title = str(d.get(self.TITLE_FIELD) or '')[:200]
        self.contact_name = str(d.get(self.NAME_FIELD) or d.get('name') or '')[:120]
        self.mobile = str(d.get('mobile') or '')[:20]
        try:
            self.amount = float(d.get('amount') or d.get('price') or 0)
        except (TypeError, ValueError):
            self.amount = 0
        status = d.get('status', '')
        if self.STATUS_LABELS and isinstance(status, int) and 0 <= status < len(self.STATUS_LABELS):
            status = self.STATUS_LABELS[status]
        if 'active' in d and not status:
            status = 'Active' if d.get('active') else 'Paused' if d.get('paid') else 'Requested'
        self.status = str(status or '')[:40]
        self.date = str(d.get('date') or d.get('next') or '')[:20]

    def save(self, *args, **kwargs):
        self.fill_columns()
        super().save(*args, **kwargs)


class Booking(Record):
    STATUS_LABELS = ['Booked', 'Sankalpam received', 'Pooja in progress', 'Video sent', 'Prasadam dispatched', 'Delivered']

    class Meta(Record.Meta):
        verbose_name = 'Pooja booking'

    def fill_columns(self):
        super().fill_columns()
        if not (self.data or {}).get('paid') and self.status == self.STATUS_LABELS[0]:
            self.status = 'Requested'
        if (self.data or {}).get('cancelled'):
            self.status = 'Cancelled'


class ShopOrder(Record):
    TITLE_FIELD = 'method'

    class Meta(Record.Meta):
        verbose_name = 'Shop / prasadam order'

    def fill_columns(self):
        super().fill_columns()
        items = (self.data or {}).get('items') or []
        self.title = ', '.join(f"{i.get('name')} × {i.get('qty')}" for i in items if isinstance(i, dict))[:200]


class Donation(Record):
    TITLE_FIELD = 'cause'


class Subscription(Record):
    TITLE_FIELD = 'plan'
    NAME_FIELD = 'name'


class Membership(Record):
    TITLE_FIELD = 'plan'
    NAME_FIELD = 'name'

    def fill_columns(self):
        super().fill_columns()
        d = self.data or {}
        self.status = 'Cancelled' if d.get('cancelled') else 'Paid' if d.get('paid') else 'Requested'
        self.date = str(d.get('paidUntil') or '')[:20]


class Appointment(Record):
    TITLE_FIELD = 'dept'
    NAME_FIELD = 'name'

    class Meta(Record.Meta):
        verbose_name = 'Hospital appointment'

    def fill_columns(self):
        super().fill_columns()
        d = self.data or {}
        self.title = str(d.get('dept') or d.get('service') or d.get('doctor') or 'Appointment')[:200]
        if d.get('time'):
            self.date = f"{d.get('date', '')} {d['time']}"[:20]


class DarshanTicket(Record):
    TITLE_FIELD = 'slot'
    NAME_FIELD = 'name'


class EventRegistration(Record):
    TITLE_FIELD = 'event'
    NAME_FIELD = 'name'


# website storage key → model
RECORD_MODELS = {
    'bookings': Booking,
    'orders': ShopOrder,
    'donations': Donation,
    'subs': Subscription,
    'members': Membership,
    'appointments': Appointment,
    'darshan': DarshanTicket,
    'eventRegs': EventRegistration,
}


# ---------------------------------------------------------------- Website content (defaults: frontend/src/data)
class CatalogItem(models.Model):
    COLLECTIONS = [
        ('POOJAS', 'Poojas / Yagnas'), ('TEMPLES', 'Temples'), ('PRIESTS', 'Priests / Trustees'),
        ('SUB_PLANS', 'Subscription plans'), ('PRODUCT_GROUPS', 'Product groups'), ('PRODUCTS', 'Products (Creations)'),
        ('PRASADAM', 'Prasadam kits'), ('DONATIONS', 'Donation causes'), ('MEMBERSHIP', 'Membership plans'),
        ('EVENTS', 'Festivals & events'), ('LIVE', 'Live streams'), ('MANTRAS', 'Mantras & slokas'),
        ('ARTICLES', 'Articles'), ('REVIEWS', 'Reviews'), ('FAQS', 'FAQs'),
        ('SITE', 'Site details'), ('HOSPITAL', 'Hospital details'), ('DAKSHINAI', 'Dakshinai kit'),
    ]
    # collections that are a single object rather than a list
    OBJECTS = {'SITE', 'HOSPITAL', 'DAKSHINAI'}
    # items with a page of their own, and the field its address is made from
    TITLES = {'ARTICLES': 'title', 'POOJAS': 'name', 'PRODUCTS': 'name', 'TEMPLES': 'name'}

    collection = models.CharField(max_length=20, choices=COLLECTIONS, db_index=True)
    slug = models.CharField(max_length=80)
    position = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField('Show on website', default=True)
    data = models.JSONField(help_text='The item exactly as the website uses it')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['collection', 'position']
        unique_together = [('collection', 'slug')]
        verbose_name = 'Website content item'

    def save(self, *args, **kwargs):
        if self.collection in self.TITLES and isinstance(self.data, dict):
            self.keep_old_titles()
        super().save(*args, **kwargs)

    def keep_old_titles(self):
        """The address of the page is made from the title: the earlier titles stay, so that links already shared still open it."""
        before = CatalogItem.objects.filter(pk=self.pk).values_list('data', flat=True).first()
        if not isinstance(before, dict):
            return
        key = self.TITLES[self.collection]
        titles = [*before.get('old_titles', []), before.get(key)]
        old = [t for t in dict.fromkeys(titles) if t and t != self.data.get(key)]
        self.data = {**{k: v for k, v in self.data.items() if k != 'old_titles'}, **({'old_titles': old} if old else {})}

    def __str__(self):
        d = self.data
        if isinstance(d, dict):
            label = d.get('name') or d.get('title') or d.get('q') or self.slug
        elif isinstance(d, list) and d:
            label = d[0]
        else:
            label = self.slug
        return f'{self.get_collection_display()}: {str(label)[:80]}'


class SiteSetting(models.Model):
    """Settings saved from the website's admin panel (coupons, live streams, limits, templates …)."""
    key = models.CharField(max_length=60, unique=True)
    value = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['key']

    def __str__(self):
        return self.key


# ---------------------------------------------------------------- Reviews
class Review(models.Model):
    """Written on the website by the devotee of a paid pooja, order or darshan (temple/reviews.py)."""
    WAITING, APPROVED, HIDDEN = 'waiting', 'approved', 'hidden'
    STATES = [(WAITING, 'Waiting'), (APPROVED, 'On the website'), (HIDDEN, 'Hidden')]

    ref = models.CharField('Request ID', max_length=40, unique=True, help_text='One review for each request')
    kind = models.CharField(max_length=20)
    pooja = models.CharField(max_length=80, blank=True, help_text='Id of the pooja, for its page')
    title = models.CharField(max_length=200, blank=True)
    name = models.CharField(max_length=60)
    city = models.CharField(max_length=60, blank=True)
    rating = models.PositiveSmallIntegerField()
    text = models.TextField()
    reply = models.TextField(blank=True, help_text='Answer of the temple, shown below the review')
    state = models.CharField(max_length=10, choices=STATES, default=WAITING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.name} – {self.title or self.ref}'


# ---------------------------------------------------------------- Enquiries
class ContactMessage(models.Model):
    name = models.CharField(max_length=120, blank=True)
    email = models.CharField(max_length=200, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    message = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    mail = models.CharField(max_length=200, blank=True, help_text='Which mails were sent about this enquiry')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} – {self.subject or self.message[:40]}'


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.email
