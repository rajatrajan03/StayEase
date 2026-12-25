"""Responsive derivatives for listing photos. Originals remain available."""
import logging
from base64 import b64encode
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models.signals import post_save
from django.dispatch import receiver
from PIL import Image, ImageOps

from .models import Property, Room

WIDTHS = (480, 960)
HERO_PREVIEW_WIDTH = 144
logger = logging.getLogger(__name__)


def variant(name, width):
    return f"{name}.{width}.webp"


def hero_preview(name):
    try:
        with default_storage.open(variant(name, HERO_PREVIEW_WIDTH), "rb") as photo:
            content = photo.read(8193)
    except OSError:
        return ""
    if not content or len(content) > 8192:
        return ""
    return "data:image/webp;base64," + b64encode(content).decode("ascii")


def generate_photos(storage, name):
    widths = (HERO_PREVIEW_WIDTH, *WIDTHS) if name.startswith("rooms/") else WIDTHS
    missing = [w for w in widths if not storage.exists(variant(name, w))]
    if not missing or not storage.exists(name):
        return
    with storage.open(name, "rb") as src, Image.open(src) as original:
        if original.width * original.height > 32_000_000 or getattr(original, "is_animated", False):
            return
        image = ImageOps.exif_transpose(original)
        for width in reversed(missing):
            image.thumbnail((width, max(image.height, width)), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, "WEBP", quality=44 if width == HERO_PREVIEW_WIDTH else 80)
            storage.save(variant(name, width), ContentFile(output.getvalue()))


@receiver(post_save, sender=Room)
@receiver(post_save, sender=Property)
def listing_saved(sender, instance, update_fields, raw, **kwargs):
    field = "image" if sender is Room else "main_image"
    if raw or (update_fields is not None and field not in update_fields):
        return
    photo = getattr(instance, field)
    if photo:
        try:
            generate_photos(photo.storage, photo.name)
        except (OSError, ValueError, Image.DecompressionBombError):
            logger.warning("Could not generate thumbnails for %s %s", sender.__name__, instance.pk)
