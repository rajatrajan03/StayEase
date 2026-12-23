from datetime import date
from django.http import Http404
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q, Window
from django.db import connection
from django.core.cache import cache
from hashlib import sha256
from uuid import uuid4
from .availability import listing_cards
from .models import Property, Room, SavedProperty
from django.core.paginator import Paginator
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import BulkRoomForm, PropertyForm, RoomForm
from payments.models import PropertyPayment
from bookings.models import Booking
from django.contrib import messages
from django.views.decorators.http import require_POST
from accounts.decorators import owner_required

BROWSE_PAGE_SIZES = {str(size): size for size in (4, 6, 9, 12, 15, 18)}

# Property_List
@owner_required
def property_list(request):
    properties = Property.objects.filter(owner=request.user)
    property_data = []

    for prop in properties:
        rooms = prop.rooms.all()

        min_rent = None
        if rooms.exists():
            min_rent = rooms.order_by("rent").first().rent

        property_data.append({
            "property": prop,
            "min_rent": min_rent,
            "room_count": rooms.count(),
        })

    context = {
        "property_data": property_data,
    }

    return render(request, "properties/property_list.html", context)

# Add_Property
@owner_required
def add_property(request):
    if request.method == "POST":
        form = PropertyForm(request.POST, request.FILES)
        if form.is_valid():
            property_obj = form.save(commit=False)
            property_obj.owner = request.user
            
            property_obj.is_active = False
            property_obj.is_paid_listing = False
            property_obj.save()
            return redirect("property_payment", pk=property_obj.id)
    else:
        form = PropertyForm()

    return render(request, "properties/add_property.html", {"form": form})


# Edit_Property
@owner_required
def edit_property(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        owner=request.user
    )

    if request.method == "POST":
        form = PropertyForm(request.POST, request.FILES, instance=property_obj)
        if form.is_valid():
            form.save()
            return redirect("property_list")
    else:
        form = PropertyForm(instance=property_obj)

    return render(request, "properties/add_property.html", {"form": form})

# Archive_Property
@owner_required
@require_POST
def archive_property(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        owner=request.user
    )

    property_obj.is_active = False
    property_obj.save()

    return redirect("property_list")


# Restore_Property
@owner_required
@require_POST
def restore_property(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        owner=request.user
    )

    if not property_obj.is_paid_listing:
        messages.info(request, "Complete the listing payment to publish this property.")
        return redirect("property_payment", pk=property_obj.id)
    property_obj.is_active = True
    property_obj.save()

    return redirect("property_list")


# Add_Room
@owner_required
def add_room(request, property_id):
    property_obj = get_object_or_404(
        Property,
        id=property_id,
        owner=request.user
    )

    if request.method == "POST":
        form = RoomForm(request.POST, request.FILES)
        if form.is_valid():
            room = form.save(commit=False)
            room.property = property_obj
            room.save()
            return redirect("property_list")
    else:
        form = RoomForm()

    return render(request, "properties/add_room.html", {
        "form": form,
        "property": property_obj
    })

# Property_Detail
@owner_required
def property_detail(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        owner=request.user
    )
    rooms = property_obj.rooms.all()

    # Dynamic seat calculation
    for room in rooms:
        confirmed_count = Booking.objects.filter(
            room=room,
            status="confirmed"
        ).count()

        room.confirmed = confirmed_count
        room.available_seats = max(0, room.capacity - confirmed_count) if room.is_available else 0

    return render(request, "properties/property_detail.html", {
        "property": property_obj,
        "rooms": rooms,
    })
    

# Property_Payment
@owner_required
def property_payment(request, pk):
    property_obj = get_object_or_404(Property, pk=pk, owner=request.user)

    if request.method == "POST":
        if property_obj.is_paid_listing:
            return redirect("property_list")
        PropertyPayment.objects.create(
            owner=request.user,
            property=property_obj,
            amount=1000,
            status="Success"
        )

        property_obj.is_paid_listing = True
        property_obj.is_active = True
        property_obj.save()

        return redirect("property_list")

    return render(request, "properties/property_payment.html", {
        "property": property_obj
    })
    
def _search_suffix(request):
    # Only carry search fields, never a caller-supplied return URL.
    keys = ("q", "max", "type", "gender", "food", "sort", "page", "page_size")
    params = request.GET.copy()
    for key in list(params):
        if key not in keys:
            del params[key]
    if params.get("page_size") not in BROWSE_PAGE_SIZES:
        params.pop("page_size", None)
    return "?" + params.urlencode() if params else ""


def tenant_property_list(request):
    g = request.GET
    page_size = BROWSE_PAGE_SIZES.get(g.get("page_size"), 12)
    q, max_rent, sort = g.get("q", "").strip(), g.get("max", "").strip(), g.get("sort", "")
    room_type, gender, food = g.get("type", ""), g.get("gender", ""), g.get("food") == "1"
    qs = Property.objects.filter(is_active=True, is_paid_listing=True)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(state__icontains=q) | Q(landmark__icontains=q))
    rooms = Room.objects.all()
    narrowed = False
    if room_type in dict(Room.ROOM_TYPES):
        rooms, narrowed = rooms.filter(room_type=room_type), True
    if gender in dict(Room.GENDERS):
        rooms, narrowed = rooms.filter(gender=gender), True
    if food:
        rooms, narrowed = rooms.filter(food_included=True), True
    if max_rent.isascii() and max_rent.isdigit() and len(max_rent) <= 8:
        rooms, narrowed = rooms.filter(rent__lte=int(max_rent)), True
    if narrowed:
        qs = qs.filter(id__in=rooms.values("property_id"))
    qs = listing_cards(qs, rooms)
    rent = F("min_rent")
    ordering = {"low": rent.asc(nulls_last=True), "high": rent.desc(nulls_last=True)}
    qs = qs.order_by(ordering.get(sort, "id"), "id")
    # Cache public first-page data only. Navigation and saved rooms stay request-specific.
    first = g.get("page", "1") == "1"
    key = None
    if first and not request.user.is_authenticated and not connection.in_atomic_block:
        generation = cache.get_or_set("browse:generation", lambda: uuid4().hex, 60)
        filters = repr((q, max_rent, sort, room_type, gender, food, page_size))
        key = f"browse:{generation}:" + sha256(filters.encode()).hexdigest()
    if first:
        rows = cache.get(key) if key else None
        if rows is None:
            rows = list(qs.annotate(result_count=Window(Count("pk")))[:page_size])
            if key:
                cache.set(key, rows, 15)
        paginator = Paginator(rows, page_size)
        paginator.count = rows[0].result_count if rows else 0
        page = paginator.page(1)
    else:
        page = Paginator(qs, page_size).get_page(g.get("page"))
    params = g.copy()
    params.pop("page", None)
    if params.get("page_size") not in BROWSE_PAGE_SIZES:
        params.pop("page_size", None)
    signed_in = request.user.is_authenticated
    return render(request, "properties/tenant_property_list.html", {
        "browse_base": "dashboard/base_dashboard.html" if signed_in else "properties/guest_base.html",
        "search_suffix": _search_suffix(request),
        "page": page, "properties": page.object_list, "q": q, "max_rent": max_rent, "sort": sort,
        "room_type": room_type, "gender": gender, "food": food, "qs": params.urlencode(),
        "types": Room.ROOM_TYPES, "genders": Room.GENDERS,
        "saved_ids": set(SavedProperty.objects.filter(user=request.user).values_list("property_id", flat=True)) if signed_in else set(),
    })


@login_required
def saved_list(request):
    saved = Property.objects.filter(saves__user=request.user, is_active=True, is_paid_listing=True)
    qs = listing_cards(saved).order_by("name")
    return render(request, "properties/saved_list.html", {"properties": qs})


@login_required
@require_POST
def toggle_saved(request, pk):
    prop = get_object_or_404(Property, pk=pk, is_active=True, is_paid_listing=True)
    obj, created = SavedProperty.objects.get_or_create(user=request.user, property=prop)
    if not created:
        obj.delete()
    messages.success(request, f"{prop.name} saved to your shortlist." if created else f"{prop.name} removed from your shortlist.")
    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("saved_list")


@owner_required
def bulk_rooms(request, property_id):
    prop = get_object_or_404(Property, id=property_id, owner=request.user)
    form = BulkRoomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        existing = set(prop.rooms.values_list("room_number", flat=True))
        new = []
        for floor in range(d["first_floor"], d["first_floor"] + d["floors"]):
            for n in range(1, d["rooms_per_floor"] + 1):
                number = f"G{n:02d}" if floor == 0 else str(floor * 100 + n)
                if number not in existing:
                    new.append(Room(property=prop, room_number=number, rent=d["rent"], capacity=d["capacity"],
                                    room_type=d["room_type"], gender=d["gender"], food_included=d["food_included"],
                                    amenities=",".join(d["amenity_choices"])))
        Room.objects.bulk_create(new)
        messages.success(request, f"{len(new)} room{'s' if len(new) != 1 else ''} added to {prop.name}."
                         if new else "All of those room numbers already exist.")
        return redirect("property_detail", pk=prop.id)
    return render(request, "properties/bulk_rooms.html", {"form": form, "property": prop})


def tenant_property_detail(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        is_active=True,
        is_paid_listing=True
    )

    search_suffix = _search_suffix(request)
    rooms = property_obj.rooms.annotate(
        confirmed=Count("bookings", filter=Q(bookings__status="confirmed"))
    ).order_by("id")
    for room in rooms:
        room.available_seats = max(0, room.capacity - room.confirmed) if room.is_available else 0
        room.detail_url = reverse("room_detail", args=[room.pk]) + search_suffix
        room.public_amenities = [a for a in room.amenity_list if a in Room.AMENITIES]

    return render(request, "properties/tenant_property_detail.html", {
        "search_suffix": search_suffix,
        "browse_base": ("dashboard/base_dashboard.html" if request.user.is_authenticated
                        else "properties/guest_base.html"),
        "property": property_obj,
        "rooms": rooms,
    })
    
# Room_Detail
@login_required
def room_detail(request, pk):
    room = get_object_or_404(Room, pk=pk)
    listed = room.property.is_active and room.property.is_paid_listing
    if not listed and room.property.owner_id != request.user.id:
        raise Http404

    confirmed_count = Booking.objects.filter(
        room=room,
        status="confirmed"
    ).count()

    available_seats = max(0, room.capacity - confirmed_count) if room.is_available else 0

    return render(request, "properties/room_detail.html", {
        "room": room,
        "available_seats": available_seats,
        "search_suffix": _search_suffix(request),
        "taken": confirmed_count,
        "today": date.today().isoformat(),
        "mine": Booking.objects.filter(room=room, tenant=request.user, status__in=["pending", "confirmed"]).first(),
    })

# Edit_Room
@owner_required
def edit_room(request, room_id):
    room = get_object_or_404(Room, id=room_id, property__owner=request.user)
    form = RoomForm(request.POST or None, request.FILES or None, instance=room)
    form.fields["is_available"].disabled = True
    if request.method == "POST" and form.is_valid():
        taken = Booking.objects.filter(room_id=room.id, status="confirmed").count()
        if form.cleaned_data["capacity"] < taken:
            form.add_error("capacity", f"{taken} tenants are already confirmed, so seats cannot go lower.")
        else:
            room = form.save(commit=False)
            room.is_available = taken < room.capacity
            room.save()
            messages.success(request, "Room updated.")
            return redirect("property_detail", pk=room.property_id)
    return render(request, "properties/edit_room.html", {"room": room, "form": form, "property": room.property})

# Delete_Room
@owner_required
def delete_room(request, room_id):
    room = get_object_or_404(
        Room,
        id=room_id,
        property__owner=request.user
    )

    if request.method == "POST":
        property_id = room.property.id
        if Booking.objects.filter(room=room, status__in=["pending", "confirmed"]).exists():
            messages.error(request, f"Room {room.room_number} has a tenant or a pending request. Close those first, then delete it.")
            return redirect("property_detail", pk=property_id)
        room.delete()
        messages.success(request, "Room deleted successfully!")
        return redirect("property_detail", pk=property_id)

    return redirect("property_detail", pk=room.property.id)
