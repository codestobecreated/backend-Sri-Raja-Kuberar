from django.urls import path

from . import views

# No trailing slashes: the frontend reaches these through the Next.js /api proxy.
urlpatterns = [
    path('health', views.health),
    path('catalog.js', views.catalog_js),
    path('state.js', views.state_js),
    path('auth/otp', views.otp_send),
    path('auth/verify', views.otp_verify),
    path('auth/logout', views.logout),
    path('profile', views.profile),
    path('records/<str:key>', views.records),
    path('settings', views.site_setting),
    path('admin/state', views.admin_state),
    path('contact', views.contact),
    path('newsletter', views.newsletter),
]
