from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
import os

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('accounts.urls')),   
    path('accounts/', include('allauth.urls')),
    path('properties/', include('properties.urls')),
    path("bookings/", include("bookings.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Vercel runs with DEBUG=False, where static() returns nothing, so serve the sample photos explicitly.
if os.getenv("VERCEL") == "1":
    from django.urls import re_path
    from django.views.static import serve

    urlpatterns.append(re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}))
