from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from schedule.views import HomeView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', HomeView.as_view(), name='home'),
    path('accounts/', include('accounts.urls')),
    path('schedule/', include('schedule.urls')),
    path('memberships/', include('memberships.urls')),
    path('bookings/', include('bookings.urls')),
    path('reports/', include('reports.urls')),
    path('engagement/', include('engagement.urls')),
    path('audit/', include('audit.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Свои страницы ошибок (работают при DEBUG=False)
handler400 = 'sportclub.views.error_400'
handler403 = 'sportclub.views.error_403'
handler404 = 'sportclub.views.error_404'
handler500 = 'sportclub.views.error_500'
