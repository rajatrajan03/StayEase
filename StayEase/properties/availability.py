"""Property card totals, based on the rooms matching the current filters."""
from django.db.models import Count, F, Min, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce

from bookings.models import Booking
from .models import Room


def listing_cards(properties, rooms=None):
    rooms = Room.objects.all() if rooms is None else rooms
    confirmed = (Booking.objects.filter(room_id=OuterRef("pk"), status="confirmed")
                 .values("room_id").annotate(n=Count("pk")).values("n"))
    matching = rooms.filter(property_id=OuterRef("pk")).order_by()
    available = (matching.filter(is_available=True)
                 .annotate(taken=Coalesce(Subquery(confirmed), 0))
                 .filter(capacity__gt=F("taken")).values("property_id")
                 .annotate(seats=Sum(F("capacity") - F("taken")), price=Min("rent")))
    return properties.annotate(
        room_count=Coalesce(Subquery(matching.values("property_id").annotate(n=Count("pk")).values("n")), 0),
        free_seats=Coalesce(Subquery(available.values("seats")), 0),
        min_rent=Subquery(available.values("price")),
    )
