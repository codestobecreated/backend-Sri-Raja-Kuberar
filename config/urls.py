from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

admin.site.site_header = 'Sri Navapasana Raja Murugan – Backend'
admin.site.site_title = 'Raja Murugan Admin'
admin.site.index_title = 'Temple data'

urlpatterns = [
    path('', RedirectView.as_view(url='/admin/', permanent=False)),
    path('admin/', admin.site.urls),
    path('api/', include('temple.urls')),
]
