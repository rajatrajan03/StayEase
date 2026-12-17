from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum
from django.http import Http404
from django.urls import reverse
from accounts.demo import DEMO_EMAILS
from accounts.models import Identity
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from accounts.models import Notification
from properties.models import Room

from .forms import MoveInForm, RequestForm, ServiceRequestForm
from .models import Booking, BookingDetail, MoveOut, ServiceRequest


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
        if booking.status in ("cancelled", "completed"):
            messages.error(request, "This booking is already closed.")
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
def book_room(request, room_id):
    room = get_object_or_404(Room, id=room_id, property__is_active=True, property__is_paid_listing=True)
    if room.property.owner_id == request.user.id:
        messages.error(request, "You cannot book your own room.")
        return redirect("dashboard")
    profile = getattr(request.user, "userprofile", None)
    if profile and profile.role == "owner":
        messages.info(request, "You are signed in as an owner. Rooms are booked from a tenant account.")
        return redirect("dashboard")
    if room.property.owner.username in DEMO_EMAILS and request.user.username not in DEMO_EMAILS:
        messages.info(request, "This is a sample listing for the demo, so it cannot be booked with a real account.")
        return redirect("tenant_property_detail", pk=room.property_id)
    if request.user.username in DEMO_EMAILS and room.property.owner.username not in DEMO_EMAILS:
        messages.info(request, "The demo account can only book sample listings. Create a free account to book this room.")
        return redirect("tenant_property_detail", pk=room.property_id)
    mine = Booking.objects.filter(tenant=request.user, room=room, status__in=["pending", "confirmed"]).first()
    if mine:
        messages.warning(request, "You already have a request or booking for this room.")
        return redirect("booking_detail", booking_id=mine.id)

    profile = getattr(request.user, "userprofile", None)
    form = RequestForm(request.POST or None, initial={
        "move_in_date": date.today(), "stay_months": 6, "phone": (profile.phone if profile else "") or "",
    })
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            room = Room.objects.select_for_update().get(pk=room.pk)
            if Booking.objects.filter(tenant=request.user, room=room, status__in=["pending", "confirmed"]).exists():
                return redirect("dashboard")
            taken = Booking.objects.filter(room=room, status="confirmed").count()
            if not room.is_available or taken >= room.capacity:
                messages.error(request, "This room just filled up. Try another one.")
                return redirect("tenant_property_detail", pk=room.property_id)
            booking = Booking.objects.create(tenant=request.user, room=room,
                                             move_in_date=form.cleaned_data["move_in_date"], status="pending")
            detail = form.save(commit=False)
            detail.booking = booking
            detail.save()
            Notification.objects.create(user=room.property.owner,
                message=f"New booking request for Room {room.room_number} by {request.user.first_name}")
        messages.success(request, "Request sent. You will hear back once the owner decides.")
        return redirect("booking_detail", booking_id=booking.id)

    step = 1
    if form.is_bound and form.errors:
        first = {"move_in_date": 1, "stay_months": 1, "occupation": 2, "organisation": 2}
        step = min(first.get(k, 3) for k in form.errors)
    return render(request, "bookings/book_room.html", {
        "room": room, "form": form, "step": step,
        "today": date.today().isoformat(), "max_date": (date.today() + timedelta(days=365)).isoformat(),
    })


@login_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(Booking.objects.select_related("room__property", "tenant"), id=booking_id)
    is_owner = booking.room.property.owner_id == request.user.id
    if not is_owner and booking.tenant_id != request.user.id:
        raise Http404
    detail = BookingDetail.objects.filter(booking=booking).first()
    return render(request, "bookings/booking_detail.html", {
        "booking": booking, "detail": detail, "is_owner": is_owner,
        # Contact details open up for the owner only after approval.
        "show_private": (not is_owner) or booking.status == "confirmed",
        "movein_done": bool(detail and detail.movein_done_at),
        "id_doc": Identity.objects.filter(user_id=booking.tenant_id).first(),
        "leaving": MoveOut.objects.filter(booking=booking).first(),
    })


@login_required
def move_in(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, tenant=request.user)
    detail = BookingDetail.objects.filter(booking=booking).first()
    if booking.status != "confirmed" or detail is None:
        messages.info(request, "The move-in form opens after the owner approves your request.")
        return redirect("booking_detail", booking_id=booking.id)
    if not Identity.objects.filter(user=request.user).exists():
        messages.info(request, "Add your ID first. It takes a minute, then you can finish the move-in form.")
        return redirect(f"{reverse('identity')}?next={request.path}")
    form = MoveInForm(request.POST or None, instance=detail)
    if request.method == "POST" and form.is_valid():
        detail = form.save(commit=False)
        detail.movein_done_at = now()
        detail.save()
        Notification.objects.create(user=booking.room.property.owner,
            message=f"{request.user.first_name} completed the move-in form for Room {booking.room.room_number}.")
        messages.success(request, "All set. The owner can see your move-in details now.")
        return redirect("booking_detail", booking_id=booking.id)
    return render(request, "bookings/move_in.html", {"booking": booking, "form": form})


@login_required
@require_POST
def withdraw_request(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), id=booking_id, tenant=request.user)
        if booking.status != "pending":
            messages.error(request, "Only a pending request can be withdrawn.")
            return redirect("dashboard")
        booking.status = "cancelled"
        booking._withdrawn = True
        booking.save()
        Notification.objects.create(user=booking.room.property.owner,
            message=f"{request.user.first_name} withdrew the request for Room {booking.room.room_number}.")
    messages.success(request, "Request withdrawn.")
    return redirect("dashboard")


@login_required
def maintenance(request):
    profile = getattr(request.user, "userprofile", None)
    is_owner = bool(profile and profile.role == "owner")
    base = ServiceRequest.objects.select_related("booking__room__property", "booking__tenant")
    form = None
    if is_owner:
        items = base.filter(booking__room__property__owner=request.user)
    else:
        items = base.filter(booking__tenant=request.user)
        form = ServiceRequestForm(request.user, request.POST or None)
        if request.method == "POST" and form.is_valid():
            item = form.save()
            Notification.objects.create(user=item.booking.room.property.owner,
                message=f"New {item.get_category_display().lower()} issue in Room {item.booking.room.room_number}.")
            messages.success(request, "Sent to the owner.")
            return redirect("maintenance")
    items = list(items)
    return render(request, "bookings/maintenance.html", {
        "items": items, "form": form, "is_owner": is_owner,
        "can_raise": bool(form and form.fields["booking"].queryset.exists()),
        "open_count": sum(1 for i in items if i.status != "resolved"),
    })


@owner_required
@require_POST
def maintenance_status(request, request_id, status):
    if status not in ("progress", "resolved"):
        return redirect("maintenance")
    item = get_object_or_404(ServiceRequest, id=request_id, booking__room__property__owner=request.user)
    item.status = status
    item.save()
    Notification.objects.create(user=item.booking.tenant,
        message=f"Your {item.get_category_display().lower()} issue is now {item.get_status_display().lower()}.")
    messages.success(request, "Updated.")
    return redirect("maintenance")
