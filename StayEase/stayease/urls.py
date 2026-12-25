from accounts import panel
from stayease import branding
from django.http import Http404
from django.urls import path, include, re_path
from django.views.generic import RedirectView
from django.conf import settings
from django.conf.urls.static import static
import os

def closed(request):
    raise Http404


urlpatterns = [
    path('favicon.ico', branding.favicon),
    path('apple-touch-icon.png', branding.touch_icon),
    path('apple-touch-icon-precomposed.png', branding.touch_icon),
    path('icon-192.png', branding.icon_192),
    path('icon-512.png', branding.icon_512),
    path('site.webmanifest', branding.manifest),
    path('admin/', include(panel.urlpatterns)),
    path('', include('accounts.urls')),   
    # allauth ships its own login, email and password pages. None of them are part of this product.
    path('accounts/login/', RedirectView.as_view(pattern_name='login', query_string=True)),
    path('accounts/signup/', RedirectView.as_view(pattern_name='signup')),
    re_path(r'^accounts/.*$', closed),
    path('accounts/', include('allauth.urls')),
    path('properties/', include('properties.urls')),
    path("bookings/", include("bookings.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Vercel runs with DEBUG=False, where static() returns nothing, so serve the sample photos explicitly.
if os.getenv("VERCEL") == "1":
    from django.views.static import serve
    from accounts.demo import PHOTOS, R
    from properties.photos import WIDTHS, variant

    sample_rooms = {R + filename for filename in PHOTOS}
    bundled_photos = sample_rooms | {variant(name, width) for name in sample_rooms for width in WIDTHS}

    def serve_media(request, path):
        response = serve(request, path, document_root=settings.MEDIA_ROOT)
        if path.lower().endswith(".webp") and response.status_code == 200:
            response["Content-Type"] = "image/webp"
        if request.method in ("GET", "HEAD") and path in bundled_photos and response.status_code in (200, 304):
            response["Cache-Control"] = "public, max-age=86400"
            response["Vercel-CDN-Cache-Control"] = "public, s-maxage=604800"
        return response

    urlpatterns.append(re_path(r"^media/(?P<path>.*)$", serve_media))
