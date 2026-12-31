from django.urls import path

from . import accounts, payments, reviews, views

# No trailing slashes: the frontend reaches these through the Next.js /api proxy.
urlpatterns = [
    path('health', views.health),
    path('catalog', views.catalog),
    path('state', views.state),
    path('catalog.js', views.catalog_js),
    path('state.js', views.state_js),
    path('auth/otp', views.otp_send),
    path('auth/verify', views.otp_verify),
    path('auth/logout', views.logout),
    path('auth/signup', accounts.sign_up),
    path('auth/login', accounts.log_in),
    path('auth/forgot', accounts.forgot),
    path('auth/reset', accounts.reset),
    path('auth/credentials', accounts.credentials),
    path('profile', views.profile),
    path('records/<str:key>', views.records),
    path('settings', views.site_setting),
    path('admin/state', views.admin_state),
    path('pay/start', payments.pay_start),
    path('pay/finish', payments.pay_finish),
    path('pay/webhook', payments.pay_webhook),
    path('ship', payments.ship),
    path('ship/label', payments.ship_label),
    path('courier/status', payments.courier_webhook),
    path('track', views.track),
    path('reviews/find', reviews.find),
    path('reviews/write', reviews.write),
    path('admin/reviews', reviews.staff_list),
    path('admin/reviews/change', reviews.staff_change),
    path('contact', views.contact),
    path('newsletter', views.newsletter),
]
