"""Responsive derivatives for listing photos. Originals remain available."""
import logging
from io import BytesIO

from django.core.files.base import ContentFile
from django.db.models.signals import post_save
from django.dispatch import receiver
from PIL import Image, ImageOps

from .models import Property, Room

WIDTHS = (480, 960)
logger = logging.getLogger(__name__)


def variant(name, width):
    return f"{name}.{width}.webp"


def generate_photos(storage, name):
    missing = [w for w in WIDTHS if not storage.exists(variant(name, w))]
    if not missing or not storage.exists(name):
        return
    with storage.open(name, "rb") as src, Image.open(src) as original:
        if original.width * original.height > 32_000_000 or getattr(original, "is_animated", False):
            return
        image = ImageOps.exif_transpose(original)
        for width in reversed(missing):
            image.thumbnail((width, max(image.height, width)), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, "WEBP", quality=80)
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
