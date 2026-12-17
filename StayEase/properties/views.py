from datetime import date
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Min, Q
from .models import Property, Room
from .forms import PropertyForm, RoomForm
from payments.models import PropertyPayment
from bookings.models import Booking
from django.contrib import messages
from django.views.decorators.http import require_POST
from accounts.decorators import owner_required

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
        room.available_seats = room.capacity - confirmed_count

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
    
# Tenant_Property_List
@login_required
def tenant_property_list(request):
    qs = Property.objects.filter(is_active=True, is_paid_listing=True)
    q = request.GET.get("q", "").strip()
    max_rent = request.GET.get("max", "").strip()
    sort = request.GET.get("sort", "")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(state__icontains=q) | Q(landmark__icontains=q))
    qs = qs.annotate(min_rent=Min("rooms__rent"), room_count=Count("rooms")).select_related("owner")
    if max_rent.isdigit():
        qs = qs.filter(min_rent__lte=int(max_rent))
    qs = qs.order_by({"low": "min_rent", "high": "-min_rent"}.get(sort, "id"))
    return render(request, "properties/tenant_property_list.html", {
        "properties": qs, "q": q, "max_rent": max_rent, "sort": sort,
    })


# Tenant_Property_Detail
@login_required
def tenant_property_detail(request, pk):
    property_obj = get_object_or_404(
        Property,
        pk=pk,
        is_active=True,
        is_paid_listing=True
    )

    rooms = property_obj.rooms.all()

    for room in rooms:
        confirmed_count = Booking.objects.filter(
            room=room,
            status="confirmed"
        ).count()

        room.confirmed = confirmed_count
        room.available_seats = room.capacity - confirmed_count

    return render(request, "properties/tenant_property_detail.html", {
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

    available_seats = room.capacity - confirmed_count

    return render(request, "properties/room_detail.html", {
        "room": room,
        "available_seats": available_seats,
        "taken": confirmed_count,
        "today": date.today().isoformat(),
        "mine": Booking.objects.filter(room=room, tenant=request.user, status__in=["pending", "confirmed"]).first(),
    })

# Edit_Room
@owner_required
def edit_room(request, room_id):
    
    # Only property owner can edit
    room = get_object_or_404(
        Room,
        id=room_id,
        property__owner=request.user
    )

    if request.method == "POST":
        form = RoomForm(request.POST, request.FILES, instance=room)
        form.fields["is_available"].disabled = True
        if not form.is_valid():
            messages.error(request, "Please check the room number, rent and capacity.")
            return redirect("edit_room", room_id=room.id)
        taken = Booking.objects.filter(room=room, status="confirmed").count()
        if form.cleaned_data["capacity"] < taken:
            messages.error(request, f"{taken} bookings are already confirmed, so capacity cannot be lower.")
            return redirect("edit_room", room_id=room.id)
        room = form.save(commit=False)
        room.is_available = taken < room.capacity
        room.save()
        messages.success(request, "Room updated successfully!")
        return redirect("property_detail", pk=room.property.id)

    return render(request, "properties/edit_room.html", {
        "room": room
    })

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
        room.delete()
        messages.success(request, "Room deleted successfully!")
        return redirect("property_detail", pk=property_id)

    return redirect("property_detail", pk=room.property.id)