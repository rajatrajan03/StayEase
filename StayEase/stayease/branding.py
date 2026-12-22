"""Icons that browsers, phones and password managers request from the root of the site."""
import json
from django.conf import settings
from django.http import FileResponse, HttpResponse

LOGO_DIR = settings.BASE_DIR / "static" / "img" / "logo"


def _file(name, content_type):
    def view(request):
        response = FileResponse(open(LOGO_DIR / name, "rb"), content_type=content_type)
        response["Cache-Control"] = "public, max-age=86400"
        return response
    return view


favicon = _file("favicon.ico", "image/x-icon")
touch_icon = _file("apple-touch-icon.png", "image/png")
icon_192 = _file("stayease-icon-192.png", "image/png")
icon_512 = _file("stayease-icon-512.png", "image/png")


def manifest(request):
    data = {
        "name": "StayEase", "short_name": "StayEase", "start_url": "/", "display": "standalone",
        "background_color": "#f6f4ee", "theme_color": "#262420",
        "icons": [{"src": f"/icon-{n}.png?v=4", "sizes": f"{n}x{n}", "type": "image/png"} for n in (192, 512)],
    }
    return HttpResponse(json.dumps(data), content_type="application/manifest+json")
