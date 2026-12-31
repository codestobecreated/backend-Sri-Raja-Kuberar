from django.contrib import admin

from .models import (Appointment, Booking, CatalogItem, ContactMessage, DarshanTicket, Devotee, Donation,
                     EventRegistration, Membership, NewsletterSubscriber, OtpCode, Review, ShopOrder, SiteSetting, Subscription)


@admin.register(Devotee)
class DevoteeAdmin(admin.ModelAdmin):
    list_display = ('mobile', 'name', 'email', 'mobile_verified', 'is_staff', 'created_at', 'last_login')
    list_filter = ('is_staff', 'mobile_verified')
    search_fields = ('mobile', 'name', 'email')
    readonly_fields = ('created_at', 'last_login')


@admin.register(OtpCode)
class OtpCodeAdmin(admin.ModelAdmin):
    list_display = ('mobile', 'purpose', 'code', 'used', 'attempts', 'created_at')
    search_fields = ('mobile',)


class RecordAdmin(admin.ModelAdmin):
    list_display = ('ref', 'title', 'contact_name', 'mobile', 'amount', 'status', 'date', 'created_at')
    search_fields = ('ref', 'title', 'contact_name', 'mobile')
    list_filter = ('status',)
    readonly_fields = ('title', 'contact_name', 'mobile', 'amount', 'status', 'date', 'created_at', 'updated_at')
    raw_id_fields = ('devotee',)
    date_hierarchy = 'created_at'


for model in (Booking, ShopOrder, Donation, Subscription, Membership, Appointment, DarshanTicket, EventRegistration):
    admin.site.register(model, RecordAdmin)


@admin.register(CatalogItem)
class CatalogItemAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'collection', 'slug', 'position', 'is_active', 'updated_at')
    list_editable = ('position', 'is_active')
    list_filter = ('collection', 'is_active')
    search_fields = ('slug',)


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ('key', 'updated_at')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('name', 'title', 'rating', 'state', 'created_at')
    list_filter = ('state', 'rating')
    search_fields = ('ref', 'name', 'text')
    readonly_fields = ('ref', 'kind', 'pooja', 'title', 'name', 'city', 'rating', 'text', 'created_at')

    def has_add_permission(self, request):
        return False


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'mobile', 'email', 'subject', 'mail', 'created_at')
    search_fields = ('name', 'mobile', 'email', 'message')
    readonly_fields = ('mail',)


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ('email', 'created_at')
    search_fields = ('email',)
