from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from accounts.models import Notification
from properties.models import Room

from .models import Booking


@owner_required
def booking_list(request):
    bookings = (Booking.objects.select_related("room", "tenant")
                .filter(room__property__owner=request.user).order_by("-created_at"))
    confirmed = bookings.filter(status="confirmed")
    taken = {}
    for room_id in confirmed.values_list("room_id", flat=True):
        taken[room_id] = taken.get(room_id, 0) + 1
    rows = list(bookings)
    for b in rows:
        b.room_confirmed = taken.get(b.room_id, 0)
        b.room_available = max(b.room.capacity - b.room_confirmed, 0)
    return render(request, "bookings/booking_list.html", {
        "bookings": rows,
        "total_earnings": confirmed.aggregate(t=Sum("rent_amount"))["t"] or 0,
        "total_bookings": len(rows),
        "pending_count": bookings.filter(status="pending").count(),
        "confirmed_count": confirmed.count(),
    })


@owner_required
@require_POST
def update_booking_status(request, booking_id, status):
    if status not in ("confirmed", "cancelled"):
        return redirect("booking_list")
    with transaction.atomic():
        booking = get_object_or_404(Booking, id=booking_id, room__property__owner=request.user)
        room = Room.objects.select_for_update().get(pk=booking.room_id)
        booking.refresh_from_db()
        if booking.status == status:
            return redirect("booking_list")
        if booking.status == "cancelled":
            messages.error(request, "This request was already cancelled.")
            return redirect("booking_list")
        others = Booking.objects.filter(room=room, status="confirmed").exclude(pk=booking.pk).count()
        if status == "confirmed" and others >= room.capacity:
            messages.error(request, f"Room {room.room_number} is already full.")
            return redirect("booking_list")
        booking.status = status
        booking.save()
        confirmed = others + (1 if status == "confirmed" else 0)
        room.is_available = confirmed < room.capacity
        room.save(update_fields=["is_available"])
        word = "approved" if status == "confirmed" else "cancelled by the owner"
        Notification.objects.create(user=booking.tenant,
                                    message=f"Your booking for Room {room.room_number} has been {word}.")
    messages.success(request, "Booking updated.")
    return redirect("booking_list")


@login_required
@require_POST
def book_room(request, room_id):
    room = get_object_or_404(Room, id=room_id, property__is_active=True, property__is_paid_listing=True)
    back = redirect("tenant_property_detail", pk=room.property_id)
    if room.property.owner_id == request.user.id:
        messages.error(request, "You cannot book your own room.")
        return redirect("dashboard")
    raw = request.POST.get("move_in_date", "")
    try:
        move_in = date.fromisoformat(raw) if raw else date.today()
    except ValueError:
        messages.error(request, "Please pick a valid move-in date.")
        return redirect("room_detail", pk=room.pk)
    if not date.today() <= move_in <= date.today() + timedelta(days=365):
        messages.error(request, "Move-in date must be between today and one year from now.")
        return redirect("room_detail", pk=room.pk)
    with transaction.atomic():
        room = Room.objects.select_for_update().get(pk=room.pk)
        mine = Booking.objects.filter(tenant=request.user, room=room, status__in=["pending", "confirmed"])
        if mine.exists():
            messages.warning(request, "You already have a request or booking for this room.")
            return back
        taken = Booking.objects.filter(room=room, status="confirmed").count()
        if not room.is_available or taken >= room.capacity:
            messages.error(request, "This room is full right now.")
            return back
        Booking.objects.create(tenant=request.user, room=room, move_in_date=move_in, status="pending")
        Notification.objects.create(user=room.property.owner,
            message=f"New booking request for Room {room.room_number} by {request.user.first_name}")
    messages.success(request, "Booking request sent. Waiting for owner approval.")
    return back


@login_required
@require_POST
def withdraw_request(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), id=booking_id, tenant=request.user)
        if booking.status != "pending":
            messages.error(request, "Only a pending request can be withdrawn.")
            return redirect("dashboard")
        booking.status = "cancelled"
        booking.save()
        Notification.objects.create(user=booking.room.property.owner,
            message=f"{request.user.first_name} withdrew the request for Room {booking.room.room_number}.")
    messages.success(request, "Request withdrawn.")
    return redirect("dashboard")
