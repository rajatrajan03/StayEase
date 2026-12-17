"""StayEase admin panel. Superusers only; everyone else gets a 404."""
from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from bookings.models import Booking, RentPayment, ServiceRequest
from properties.models import Property, Room


def admin_only(view):
    @never_cache
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login("/admin/", "/login/")
        if not request.user.is_superuser:
            raise Http404
        return view(request, *args, **kwargs)
    return inner


def _page(request, qs):
    return Paginator(qs, 15).get_page(request.GET.get("page"))


@admin_only
def overview(request):
    today = timezone.localdate()
    start = today - timedelta(days=13)
    counts = {}
    for joined in User.objects.filter(date_joined__date__gte=start).values_list("date_joined", flat=True):
        d = timezone.localtime(joined).date()
        counts[d] = counts.get(d, 0) + 1
    peak = max(counts.values(), default=0) or 1
    bars = [{"day": start + timedelta(days=i), "n": counts.get(start + timedelta(days=i), 0),
             "h": max(4, round(counts.get(start + timedelta(days=i), 0) * 100 / peak))} for i in range(14)]
    seats = Room.objects.aggregate(n=Sum("capacity"))["n"] or 0
    taken = Booking.objects.filter(status="confirmed").count()
    roles = dict(User.objects.values_list("userprofile__role").annotate(n=Count("id")))
    users = User.objects.count()
    owners = roles.get("owner", 0)
    return render(request, "panel/overview.html", {
        "tab": "overview", "bars": bars, "new_14": sum(counts.values()),
        "users": users, "owners": owners, "tenants": roles.get("tenant", 0),
        "owner_pct": round(owners * 100 / users) if users else 0,
        "live": Property.objects.filter(is_active=True).count(), "properties": Property.objects.count(),
        "bookings": Booking.objects.count(), "seats": seats, "taken": taken,
        "occupancy": round(taken * 100 / seats) if seats else 0,
        "rent_total": RentPayment.objects.filter(status="confirmed").aggregate(n=Sum("amount"))["n"] or 0,
        "todo": [
            (Booking.objects.filter(status="pending").count(), "booking requests waiting on owners", "/admin/bookings/?status=pending", "clipboard"),
            (RentPayment.objects.filter(status="submitted").count(), "rent payments waiting to be confirmed", "/admin/rent/?status=submitted", "wallet"),
            (ServiceRequest.objects.exclude(status="resolved").count(), "maintenance issues not resolved", "/admin/issues/", "wrench"),
            (User.objects.filter(is_active=False).count(), "blocked accounts", "/admin/users/?status=blocked", "lock"),
        ],
        "newest": User.objects.select_related("userprofile").order_by("-date_joined")[:6],
        "recent": Booking.objects.select_related("tenant", "room__property").order_by("-created_at")[:6],
    })


@admin_only
def users(request):
    qs = User.objects.select_related("userprofile").order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    f = request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    if f in ("owner", "tenant"):
        qs = qs.filter(userprofile__role=f)
    elif f == "blocked":
        qs = qs.filter(is_active=False)
    return render(request, "panel/users.html", {"tab": "users", "page": _page(request, qs), "q": q, "f": f,
        "filters": [("", "Everyone"), ("tenant", "Tenants"), ("owner", "Owners"), ("blocked", "Blocked")]})


@admin_only
@require_POST
def toggle_user(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.is_superuser:
        messages.error(request, "An admin account cannot be blocked.")
    else:
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        if not user.is_active:
            Property.objects.filter(owner=user).update(is_active=False)
        messages.success(request, f"{user.email} is unblocked." if user.is_active else f"{user.email} is blocked and their listings are hidden.")
    return redirect("/admin/users/")


@admin_only
def listings(request):
    qs = Property.objects.select_related("owner").annotate(room_count=Count("rooms")).order_by("-created_at", "-id")
    q = request.GET.get("q", "").strip()
    f = request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(owner__email__icontains=q))
    if f in ("live", "hidden"):
        qs = qs.filter(is_active=(f == "live"))
    return render(request, "panel/listings.html", {"tab": "listings", "page": _page(request, qs), "q": q, "f": f,
        "filters": [("", "All"), ("live", "Live"), ("hidden", "Hidden")]})


@admin_only
@require_POST
def toggle_listing(request, pk):
    prop = get_object_or_404(Property, pk=pk)
    prop.is_active = not prop.is_active
    prop.save(update_fields=["is_active"])
    messages.success(request, f"{prop.name} is live again." if prop.is_active else f"{prop.name} is hidden from search.")
    return redirect("/admin/properties/")


def _records(request, tab, title, qs, choices, row):
    f = request.GET.get("status", "")
    if f in dict(choices):
        qs = qs.filter(status=f)
    page = _page(request, qs)
    return render(request, "panel/records.html", {"tab": tab, "title": title, "page": page, "f": f, "q": "",
        "rows": [row(x) for x in page], "filters": [("", "All"), *choices]})


@admin_only
def bookings(request):
    qs = Booking.objects.select_related("tenant", "room__property").order_by("-created_at", "-id")
    return _records(request, "bookings", "Bookings", qs, Booking.STATUS_CHOICES, lambda b: {
        "main": b.tenant.get_full_name() or b.tenant.email, "sub": f"{b.room.property.name}, Room {b.room.room_number}",
        "side": f"Rs. {b.rent_amount:,}", "when": b.created_at, "status": b.status, "label": b.get_status_display()})


@admin_only
def rent(request):
    qs = RentPayment.objects.select_related("booking__tenant", "booking__room__property").order_by("-created_at", "-id")
    return _records(request, "rent", "Rent payments", qs, RentPayment.STATUSES, lambda p: {
        "main": p.booking.tenant.get_full_name() or p.booking.tenant.email, "sub": f"{p.month:%B %Y}, {p.booking.room.property.name}",
        "side": f"Rs. {p.amount:,}", "when": p.created_at, "status": p.status, "label": p.get_status_display()})


@admin_only
def issues(request):
    qs = ServiceRequest.objects.select_related("booking__tenant", "booking__room__property").order_by("-created_at", "-id")
    return _records(request, "issues", "Maintenance issues", qs, ServiceRequest.STATUSES, lambda s: {
        "main": f"{s.get_category_display()}: {s.description[:90]}", "sub": f"{s.booking.room.property.name}, Room {s.booking.room.room_number}",
        "side": "Urgent" if s.priority == "urgent" else "", "when": s.created_at, "status": s.status, "label": s.get_status_display()})


urlpatterns = [
    path("", overview),
    path("users/", users),
    path("users/<int:pk>/toggle/", toggle_user),
    path("properties/", listings),
    path("properties/<int:pk>/toggle/", toggle_listing),
    path("bookings/", bookings),
    path("rent/", rent),
    path("issues/", issues),
]
