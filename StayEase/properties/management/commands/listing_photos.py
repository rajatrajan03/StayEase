from pathlib import Path

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from properties.photos import generate_photos


class Command(BaseCommand):
    help = "Build missing WebP sizes for existing local room and property photos."

    def handle(self, **options):
        root = Path(settings.MEDIA_ROOT)
        for folder in ("rooms", "properties"):
            for path in (root / folder).rglob("*"):
                if path.suffix.lower() in (".jpg", ".jpeg", ".png"):
                    generate_photos(default_storage, path.relative_to(root).as_posix())
