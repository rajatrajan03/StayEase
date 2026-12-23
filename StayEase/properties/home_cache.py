from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Property, Room

HOME_KEY = "home:public-listings:v6"


@receiver(post_save, sender="bookings.Booking")
@receiver(post_delete, sender="bookings.Booking")
@receiver(post_save, sender=Property)
@receiver(post_save, sender=Room)
@receiver(post_delete, sender=Property)
@receiver(post_delete, sender=Room)
def invalidate_listings(using, **kwargs):
    transaction.on_commit(lambda: cache.delete_many([HOME_KEY, "browse:generation"]), using=using)
