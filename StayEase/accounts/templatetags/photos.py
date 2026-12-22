from django import template
from django.core.files.storage import default_storage
from django.utils.html import format_html

from properties.photos import WIDTHS, variant

register = template.Library()


@register.simple_tag
def photo_sizes(photo, layout="card"):
    storage = getattr(photo, "storage", default_storage)
    name = getattr(photo, "name", photo)
    sources = []
    for width in WIDTHS:
        path = variant(name, width)
        if storage.exists(path):
            sources.append(f"{storage.url(path)} {width}w")
    if not sources:
        return ""
    sizes = {
        "card": "(max-width: 680px) 94vw, (max-width: 940px) 46vw, 380px",
        "wide": "(max-width: 940px) 100vw, 960px",
        "hero": "(max-width: 940px) 100vw, 50vw",
    }
    return format_html('srcset="{}" sizes="{}"', ", ".join(sources), sizes[layout])
