"""Rent, move-out, notices, tenant directory, reports, identity and payout settings."""
from datetime import date, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from accounts.demo import DEMO_EMAILS
from accounts.forms import IdentityForm, PayoutForm
from accounts.models import Identity, Notification, PayoutDetails
from properties.models import Notice, Property, Room

from .models import Booking, MoveOut, RentPayment


def _is_owner(user):
    profile = getattr(user, "userprofile", None)
    return bool(profile and profile.role == "owner")


def _months(start, until):
    out, y, m = [], start.year, start.month
    while (y, m) <= (until.year, until.month):
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out[-24:]


class PayForm(forms.Form):
    month = forms.ChoiceField(label="Rent for")
    method = forms.ChoiceField(choices=RentPayment.METHODS, label="How did you pay?")
    reference = forms.CharField(required=False, max_length=60, label="UTR or reference number",
                                widget=forms.TextInput(attrs={"placeholder": "Not needed for cash"}))

    def __init__(self, months, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["month"].choices = [(m.isoformat(), m.strftime("%B %Y")) for m in months]

    def clean(self):
        data = super().clean()
        if data.get("method") in ("upi", "bank") and not data.get("reference"):
            self.add_error("reference", "Add the UTR or reference so the owner can match the payment.")
        return data


@login_required
def rent(request):
    if _is_owner(request.user):
        qs = (RentPayment.objects.filter(booking__room__property__owner=request.user)
              .select_related("booking__room__property", "booking__tenant"))
        month_start = date.today().replace(day=1)
        return render(request, "ops/rent_owner.html", {
            "waiting": qs.filter(status="submitted"),
            "history": qs.exclude(status="submitted")[:40],
            "collected": qs.filter(status="confirmed", month=month_start).aggregate(t=Sum("amount"))["t"] or 0,
            "expected": Booking.objects.filter(room__property__owner=request.user, status="confirmed").aggregate(t=Sum("rent_amount"))["t"] or 0,
        })

    stays = list(Booking.objects.filter(tenant=request.user, status="confirmed").select_related("room__property__owner"))
    booking = None
    chosen = request.POST.get("booking") or request.GET.get("booking")
    for b in stays:
        if booking is None or str(b.id) == str(chosen):
            booking = b
    if booking is None:
        return render(request, "ops/rent_tenant.html", {"booking": None})

    today = date.today()
    months = _months(booking.move_in_date, max(today, booking.move_in_date))
    live = {p.month: p for p in booking.payments.exclude(status="rejected")}
    open_months = [m for m in months if m not in live]
    form = PayForm(open_months, request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                RentPayment.objects.create(booking=booking, month=date.fromisoformat(form.cleaned_data["month"]),
                    amount=booking.rent_amount, method=form.cleaned_data["method"], reference=form.cleaned_data["reference"])
        except IntegrityError:
            messages.info(request, "That month is already recorded.")
            return redirect("rent")
        Notification.objects.create(user=booking.room.property.owner,
            message=f"{request.user.first_name} recorded a rent payment for Room {booking.room.room_number}.")
        messages.success(request, "Payment recorded. It shows as paid once the owner confirms it.")
        return redirect("rent")
    return render(request, "ops/rent_tenant.html", {
        "booking": booking, "stays": stays, "form": form, "open_months": open_months,
        "payments": booking.payments.all(),
        "payout": PayoutDetails.objects.filter(user=booking.room.property.owner).first(),
    })


@owner_required
@require_POST
def rent_decide(request, payment_id, status):
    if status not in ("confirmed", "rejected"):
        return redirect("rent")
    with transaction.atomic():
        p = get_object_or_404(RentPayment.objects.select_for_update(), id=payment_id, booking__room__property__owner=request.user)
        if p.status != "submitted":
            messages.info(request, "This payment was already handled.")
            return redirect("rent")
        p.status, p.decided_at = status, now()
        p.save()
    word = "confirmed" if status == "confirmed" else "marked as not received"
    Notification.objects.create(user=p.booking.tenant, message=f"Your rent for {p.month:%B %Y} was {word}.")
    messages.success(request, "Done.")
    return redirect("rent")


@login_required
def receipt(request, payment_id):
    p = get_object_or_404(RentPayment.objects.select_related("booking__room__property__owner", "booking__tenant"), id=payment_id, status="confirmed")
    if request.user.id not in (p.booking.tenant_id, p.booking.room.property.owner_id):
        from django.http import Http404
        raise Http404
    return render(request, "ops/receipt.html", {"p": p})


@login_required
def receipt_pdf(request, payment_id):
    from io import BytesIO
    from django.http import Http404, HttpResponse
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    p = get_object_or_404(RentPayment.objects.select_related("booking__room__property__owner", "booking__tenant"), id=payment_id, status="confirmed")
    prop, tenant = p.booking.room.property, p.booking.tenant
    owner = prop.owner
    if request.user.id not in (p.booking.tenant_id, owner.id):
        raise Http404

    def safe(text, limit=58):
        text = str(text or "-").encode("latin-1", "replace").decode("latin-1")
        return text if len(text) <= limit else text[:limit - 3] + "..."

    ink, accent, muted, line, cream = (HexColor(c) for c in ("#2d2b27", "#a5573a", "#7a756a", "#e7e2d6", "#f6f4ee"))
    buf = BytesIO()
    W, H = A4
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"StayEase rent receipt SE-{p.id:06d}")
    c.setFillColor(HexColor("#262420")); c.rect(0, H - 150, W, 150, stroke=0, fill=1)
    c.setFillColor(accent); c.rect(0, H - 156, W, 6, stroke=0, fill=1)

    c.saveState(); c.translate(48, H - 104); c.setStrokeColor(HexColor("#e5a88d")); c.setLineWidth(2.4); c.setLineCap(1); c.setLineJoin(1)
    path = c.beginPath()
    path.moveTo(4, 0); path.lineTo(4, 28); path.curveTo(4, 43, 12, 50, 24, 50); path.curveTo(36, 50, 44, 43, 44, 28); path.lineTo(44, 0)
    path.moveTo(12, 0); path.lineTo(12, 21); path.lineTo(24, 32); path.lineTo(36, 21); path.lineTo(36, 0)
    path.moveTo(0, 0); path.lineTo(48, 0)
    c.drawPath(path, stroke=1, fill=0); c.restoreState()

    c.setFillColor(HexColor("#f6efe3")); c.setFont("Times-Bold", 26); c.drawString(110, H - 78, "StayEase")
    c.setFont("Helvetica", 10); c.setFillColor(HexColor("#cfc5b5")); c.drawString(110, H - 96, "stayease.site")
    c.setFont("Helvetica-Bold", 11); c.setFillColor(HexColor("#e5a88d")); c.drawRightString(W - 48, H - 70, "RENT RECEIPT")
    c.setFont("Helvetica", 10.5); c.setFillColor(HexColor("#f6efe3"))
    c.drawRightString(W - 48, H - 88, f"No. SE-{p.id:06d}")
    c.drawRightString(W - 48, H - 104, f"{(p.decided_at or p.created_at):%d %b %Y}")

    top = H - 190
    c.setFillColor(cream); c.roundRect(48, top - 100, W - 96, 100, 16, stroke=0, fill=1)
    c.setFillColor(muted); c.setFont("Helvetica", 10); c.drawString(72, top - 32, f"Amount received for {p.month:%B %Y}")
    c.setFillColor(ink); c.setFont("Times-Bold", 38); c.drawString(72, top - 76, f"Rs. {p.amount:,}")
    c.setStrokeColor(HexColor("#4f7a5b")); c.setFillColor(HexColor("#e4ecdf")); c.roundRect(W - 172, top - 67, 98, 34, 17, stroke=1, fill=1)
    c.setFillColor(HexColor("#4f7a5b")); c.setFont("Helvetica-Bold", 13); c.drawCentredString(W - 123, top - 55, "PAID")

    y = top - 150
    c.setFillColor(accent); c.setFont("Helvetica-Bold", 10); c.drawString(48, y, "PAYMENT DETAILS"); y -= 14
    rows = [("Received from", f"{tenant.first_name} {tenant.last_name}".strip() or tenant.email), ("Tenant email", tenant.email),
            ("Received by", f"{owner.first_name} {owner.last_name}".strip() or owner.email), ("Property", prop.name),
            ("Address", ", ".join(x for x in [prop.landmark, prop.city, prop.state] if x)), ("Room", p.booking.room.room_number),
            ("Rent period", f"{p.month:%B %Y}"), ("Payment method", p.get_method_display()), ("Reference", p.reference or "-")]
    for label, value in rows:
        y -= 30
        c.setFillColor(muted); c.setFont("Helvetica", 10); c.drawString(48, y, label)
        c.setFillColor(ink); c.setFont("Helvetica-Bold", 10.5); c.drawRightString(W - 48, y, safe(value))
        c.setStrokeColor(line); c.setLineWidth(.7); c.line(48, y - 11, W - 48, y - 11)

    c.setFillColor(muted); c.setFont("Helvetica", 9)
    c.drawString(48, 86, "This receipt was generated by StayEase after the owner confirmed receiving this payment.")
    c.drawString(48, 72, "StayEase does not collect or hold rent. It is paid directly between tenant and owner.")
    c.setFillColor(accent); c.rect(0, 0, W, 8, stroke=0, fill=1)
    c.showPage(); c.save()
    response = HttpResponse(buf.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="StayEase-Rent-Receipt-{p.month:%b-%Y}.pdf"'
    return response


class MoveOutForm(forms.ModelForm):
    class Meta:
        model = MoveOut
        fields = ["leaving_on", "reason"]
        labels = {"leaving_on": "Last day of your stay", "reason": "Reason (optional)"}
        widgets = {"leaving_on": forms.DateInput(attrs={"type": "date"}), "reason": forms.Textarea(attrs={"rows": 3})}

    def clean_leaving_on(self):
        d = self.cleaned_data["leaving_on"]
        if d < date.today() + timedelta(days=30):
            raise forms.ValidationError("Please give at least 30 days of notice.")
        return d


@login_required
def move_out(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, tenant=request.user, status="confirmed")
    if MoveOut.objects.filter(booking=booking).exists():
        messages.info(request, "You have already given notice for this stay.")
        return redirect("booking_detail", booking_id=booking.id)
    form = MoveOutForm(request.POST or None, initial={"leaving_on": date.today() + timedelta(days=30)})
    if request.method == "POST" and form.is_valid():
        notice = form.save(commit=False)
        notice.booking = booking
        notice.save()
        Notification.objects.create(user=booking.room.property.owner,
            message=f"{request.user.first_name} will move out of Room {booking.room.room_number} on {notice.leaving_on:%d %b %Y}.")
        messages.success(request, "Your notice has been sent to the owner.")
        return redirect("booking_detail", booking_id=booking.id)
    return render(request, "ops/move_out.html", {"booking": booking, "form": form})


@owner_required
@require_POST
def move_out_complete(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(Booking, id=booking_id, room__property__owner=request.user, status="confirmed")
        notice = get_object_or_404(MoveOut, booking=booking)
        room = Room.objects.select_for_update().get(pk=booking.room_id)
        booking.status = "completed"
        booking.save()
        notice.completed_at = now()
        notice.save()
        room.is_available = Booking.objects.filter(room=room, status="confirmed").count() < room.capacity
        room.save(update_fields=["is_available"])
    Notification.objects.create(user=booking.tenant, message=f"Your stay in Room {room.room_number} has been closed. Thank you for staying.")
    messages.success(request, "Move-out completed and the seat is free again.")
    return redirect("tenants")


class NoticeForm(forms.ModelForm):
    class Meta:
        model = Notice
        fields = ["property", "title", "body"]
        labels = {"property": "Building", "body": "Message"}
        widgets = {"title": forms.TextInput(attrs={"placeholder": "e.g. Water supply off on Sunday morning"}), "body": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, owner, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["property"].queryset = Property.objects.filter(owner=owner).order_by("name")


@login_required
def notices(request):
    if _is_owner(request.user):
        form = NoticeForm(request.user, request.POST or None)
        if request.method == "POST" and form.is_valid():
            notice = form.save()
            ids = Booking.objects.filter(room__property=notice.property, status="confirmed").values_list("tenant_id", flat=True).distinct()
            Notification.objects.bulk_create([Notification(user_id=i, message=f"Notice from {notice.property.name}: {notice.title}") for i in ids])
            messages.success(request, "Notice sent to the tenants of that building.")
            return redirect("notices")
        items = Notice.objects.filter(property__owner=request.user).select_related("property")
        return render(request, "ops/notices.html", {"items": items, "form": form, "is_owner": True})
    mine = Booking.objects.filter(tenant=request.user, status="confirmed").values("room__property_id")
    return render(request, "ops/notices.html", {"items": Notice.objects.filter(property_id__in=mine).select_related("property"), "is_owner": False})


@owner_required
@require_POST
def notice_delete(request, notice_id):
    get_object_or_404(Notice, id=notice_id, property__owner=request.user).delete()
    messages.success(request, "Notice removed.")
    return redirect("notices")


@owner_required
def tenants(request):
    rows = list(Booking.objects.filter(room__property__owner=request.user, status="confirmed")
                .select_related("room__property", "tenant").order_by("room__property__name", "room__room_number"))
    month_start = date.today().replace(day=1)
    paid = {p.booking_id: p.status for p in RentPayment.objects.filter(booking__in=rows, month=month_start).exclude(status="rejected")}
    ids = {i.user_id: i for i in Identity.objects.filter(user_id__in=[b.tenant_id for b in rows])}
    leaving = {m.booking_id: m for m in MoveOut.objects.filter(booking__in=rows)}
    for b in rows:
        b.rent_state, b.id_doc, b.leaving = paid.get(b.id, "due"), ids.get(b.tenant_id), leaving.get(b.id)
    return render(request, "ops/tenants.html", {"rows": rows})


@owner_required
def reports(request):
    today = date.today()
    first = today.replace(day=1)
    months = []
    y, m = first.year, first.month
    for _ in range(6):
        months.append(date(y, m, 1))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    months.reverse()
    paid = RentPayment.objects.filter(booking__room__property__owner=request.user, status="confirmed", month__gte=months[0])
    totals = {r["month"]: r["t"] for r in paid.values("month").annotate(t=Sum("amount")).order_by()}
    top = max(totals.values(), default=0) or 1
    bars = [{"label": d.strftime("%b"), "total": totals.get(d, 0), "h": round(totals.get(d, 0) * 100 / top)} for d in months]
    buildings = []
    props = Property.objects.filter(owner=request.user).annotate(seats=Sum("rooms__capacity")).order_by("name")
    live = {}
    for b in Booking.objects.filter(room__property__owner=request.user, status="confirmed").values("room__property_id", "rent_amount"):
        t = live.setdefault(b["room__property_id"], [0, 0])
        t[0] += 1
        t[1] += b["rent_amount"]
    for p in props:
        taken, roll = live.get(p.id, (0, 0))
        seats = p.seats or 0
        buildings.append({"name": p.name, "city": p.city, "taken": taken, "seats": seats, "roll": roll, "pct": round(taken * 100 / seats) if seats else 0})
    buildings.sort(key=lambda x: -x["roll"])
    return render(request, "ops/reports.html", {"bars": bars, "buildings": buildings, "six_month_total": sum(totals.values())})


@login_required
def identity(request):
    current = Identity.objects.filter(user=request.user).first()
    locked = request.user.username in DEMO_EMAILS
    form = IdentityForm(request.POST or None, instance=current)
    nxt = request.GET.get("next", "")
    if request.method == "POST":
        if locked:
            messages.info(request, "This is a shared demo account, so its ID cannot be changed.")
            return redirect("identity")
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.save()
            messages.success(request, "Your ID has been saved securely.")
            if nxt.startswith("/") and not nxt.startswith("//"):
                return redirect(nxt)
            return redirect("identity")
    return render(request, "ops/identity.html", {"form": form, "current": current, "locked": locked})


@owner_required
def payout(request):
    current = PayoutDetails.objects.filter(user=request.user).first()
    locked = request.user.username in DEMO_EMAILS
    form = PayoutForm(request.POST or None, instance=current)
    if request.method == "POST":
        if locked:
            messages.info(request, "This is a shared demo account, so its payout details cannot be changed.")
            return redirect("payout")
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.save()
            messages.success(request, "Payout details saved. Your tenants will see them on their rent page.")
            return redirect("payout")
    return render(request, "ops/payout.html", {"form": form, "locked": locked})
