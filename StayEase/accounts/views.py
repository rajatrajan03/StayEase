from django.core.cache import cache
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.db.models import Count, F, Max, Min, Q, Sum
from . import emails, legal, verification
from .phone import clean_mobile
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme
from .demo import DEMO_EMAILS, PHOTOS, R
from django.db import transaction, DatabaseError
from django.utils.timezone import now
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.http import JsonResponse
from datetime import date, timedelta
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.urls import reverse
from .models import PhoneVerification, FailedLogin, UserProfile, PasswordResetToken, Notification
from bookings.models import Booking
from properties.models import Property, Room
from properties.home_cache import HOME_KEY
from properties.photos import hero_preview
from properties.availability import listing_cards
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash

# HOME
def _hero_photos(names):
    return [
        {"index": index, "name": name, "preview": hero_preview(name)}
        for index, name in enumerate(names)
    ]


def _public_listings():
    room_photos = []
    try:
        listed = Property.objects.filter(is_active=True, is_paid_listing=True)
        featured = list(listing_cards(listed.only("name", "landmark", "city", "main_image")).order_by("-id")[:12])
        stats = listed.aggregate(
            properties=Count("pk", distinct=True),
            rooms=Count("rooms"),
            cities=Count("city", distinct=True),
        )
        if stats["rooms"]:
            public_rooms = Room.objects.filter(property__in=listed)
            room_photos = list(
                public_rooms.exclude(image__isnull=True).exclude(image="").values("image")
                .annotate(latest_room=Max("pk")).order_by("-latest_room").values_list("image", flat=True)[:18]
            )
            rooms = public_rooms.filter(is_available=True).annotate(
                taken=Count("bookings", filter=Q(bookings__status="confirmed"))
            )
            # Both badges describe the same rooms with at least one free seat.
            stats.update(rooms.filter(capacity__gt=F("taken")).aggregate(
                free_seats=Sum(F("capacity") - F("taken"), default=0),
                starting_rent=Min("rent"),
            ))
    except DatabaseError:
        return None
    return featured, stats, _hero_photos(room_photos or [R + filename for filename in PHOTOS])


def home(request):
    # Keep navigation and session data out of the shared listing cache.
    listings = cache.get(HOME_KEY)
    if listings is None:
        listings = _public_listings()
        if listings is not None:
            cache.set(HOME_KEY, listings, timeout=30)
    featured, stats, photos = listings or ([], {}, _hero_photos([R + filename for filename in PHOTOS]))
    # Each column needs enough tiles to cover the hero for the entire loop.
    photo_columns = []
    for index in range(3):
        column = photos[index::3] or [photos[index % len(photos)]]
        copies = (4 + len(column) - 1) // len(column)
        photo_columns.append(column * copies)
    is_owner = request.user.is_authenticated and getattr(
        getattr(request.user, "userprofile", None), "role", None
    ) == "owner"
    return render(request, "home.html", {
        "featured": featured, "stats": stats, "is_owner": is_owner, "photo_columns": photo_columns,
        "hero_photos": photos,
    })


@require_POST
def demo_login(request, role):
    if not settings.DEMO_LOGINS:
        raise Http404
    email = {"owner": "owner@stayease.demo", "tenant": "tenant@stayease.demo"}.get(role)
    user = User.objects.filter(username=email).first() if email else None
    if user is None:
        messages.error(request, "The demo account is not ready yet.")
        return redirect("login")
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("dashboard")


def _auth_destination(request):
    destination = request.GET.get("next", "")
    if destination.startswith("/") and url_has_allowed_host_and_scheme(
        destination, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destination
    return None


# SIGNUP
def signup(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        try:
            phone = clean_mobile(request.POST.get("phone"))
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return render(request, "accounts/signup.html")
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password")
        role = request.POST.get("role") or "tenant"
        if role not in ("owner", "tenant"):
            role = "tenant"
        try:
            if not full_name:
                raise ValidationError("Enter your full name.")
            validate_email(email)
            if password != request.POST.get("confirm_password"):
                raise ValidationError("Passwords do not match.")
            validate_password(password or "")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return render(request, "accounts/signup.html")

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already exists")
            return render(request, "accounts/signup.html")
        
        if not request.POST.get("agree_terms"):
            messages.error(request, "You must agree to Terms & Privacy Policy")
            return render(request, "accounts/signup.html")

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=password,
                    first_name=full_name
                )

                UserProfile.objects.create(
                    user=user,
                    phone=phone,
                    role=role
                )
        except DatabaseError:
            messages.error(request, "Signup is temporarily unavailable. Please try again in a minute.")
            return render(request, "accounts/signup.html")

        user = authenticate(request, username=email, password=password)
        if user is None:
            messages.success(request, "Account created successfully. Please log in.")
            destination = _auth_destination(request)
            return redirect(reverse("login", query={"next": destination} if destination else None))

        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        emails.welcome(user, request.build_absolute_uri(reverse("dashboard")))
        return redirect(_auth_destination(request) or "dashboard")
    return render(request, "accounts/signup.html", {"owner_signup": request.GET.get("role") == "owner"})

# LOGIN
def login_view(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = (request.POST.get("password") or "").strip()

        if not email or not password:
            messages.error(request, "Please enter both email and password")
            return render(request, "accounts/login.html")
        if FailedLogin.is_locked(email):
            messages.error(request, "Too many wrong attempts. Please wait 15 minutes and try again.")
            return render(request, "accounts/login.html", status=429)

        user = authenticate(request, username=email, password=password)

        if user is None:
            # Fallback: if username is not exactly the email string, resolve by email first.
            existing_user = User.objects.filter(email__iexact=email).first()
            if existing_user:
                user = authenticate(request, username=existing_user.username, password=password)

        if user is not None:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            FailedLogin.objects.filter(email=email).delete()
            return redirect(_auth_destination(request) or "dashboard")
        else:
            FailedLogin.objects.create(email=email[:254])
            messages.error(request, "Invalid email or password")
            return render(request, "accounts/login.html")

    updated_for = request.session.pop("password_updated_for", "")
    return render(request, "accounts/login.html", {"updated_for": updated_for})


@login_required(login_url="login")
def dashboard(request):
    if request.user.is_superuser:
        return redirect("/admin/")

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role == "owner":

        properties = Property.objects.filter(owner=request.user)
        bookings = Booking.objects.filter(room__property__owner=request.user)
        pending_count = bookings.filter(status="pending").count()
        
        total_properties = properties.count()
        total_bookings = bookings.count()

        # ✅ FIXED LINE
        total_earnings = bookings.filter(status="confirmed").aggregate(
            total=Sum("rent_amount")
        )["total"] or 0

        # Monthly revenue
        current_month = now().month
        monthly_revenue = bookings.filter(
            created_at__month=current_month,
            created_at__year=now().year,
            status="confirmed"
        ).aggregate(total=Sum("rent_amount"))["total"] or 0

        recent_bookings = bookings.order_by("-created_at")[:5]
        owner_rooms = Room.objects.filter(property__owner=request.user)
        seats_total = owner_rooms.aggregate(t=Sum("capacity"))["t"] or 0
        seats_taken = bookings.filter(status="confirmed").count()
        occupancy = min(round(seats_taken * 100 / seats_total), 100) if seats_total else 0
        pending_list = (bookings.filter(status="pending")
                        .select_related("room__property", "tenant").order_by("-created_at")[:4])
        property_rows = []
        for prop in properties.filter(is_active=True).annotate(seats=Sum("rooms__capacity"))[:6]:
            taken = bookings.filter(status="confirmed", room__property=prop).count()
            property_rows.append({"name": prop.name, "id": prop.id, "taken": taken, "seats": prop.seats or 0,
                                  "pct": round(taken * 100 / prop.seats) if prop.seats else 0})

        return render(request, "dashboard/owner_dashboard.html", {
            "total_properties": total_properties,
            "total_bookings": total_bookings,
            "total_earnings": total_earnings,
            "monthly_revenue": monthly_revenue,
            "recent_bookings": recent_bookings,
            "active_listings": properties.filter(is_active=True).count(),
            "pending_count": pending_count,
            "seats_total": seats_total,
            "seats_taken": seats_taken,
            "seats_free": max(seats_total - seats_taken, 0),
            "occupancy": occupancy,
            "pending_list": pending_list,
            "property_rows": property_rows,
            "active_page": "overview"
        })

    else:

        bookings = Booking.objects.filter(tenant=request.user)

        total_earnings = bookings.filter(status="confirmed").aggregate(
            total=Sum("total_amount")
        )["total"] or 0

        bookings = bookings.select_related("room__property").order_by("-created_at")
        current = bookings.filter(status="confirmed").first()
        context = {
            "current": current,
            "pending_total": bookings.filter(status="pending").count(),
            "bookings": bookings,
            "total_bookings": bookings.count(),
            "confirmed_bookings": bookings.filter(status="confirmed").count(),
            "total_earnings": total_earnings,
        }

        return render(request, "dashboard/tenant_dashboard.html", context)

def forgot_password(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        # Keep the browsing context in this browser, out of the reset email.
        request.session["reset_return"] = {"email": email.lower(), "next": _auth_destination(request)}
        user = User.objects.filter(email__iexact=email).first() if email else None
        recently = user and PasswordResetToken.objects.filter(user=user, created_at__gte=now() - timedelta(minutes=2)).exists()
        if user and not recently and user.username not in DEMO_EMAILS:
            PasswordResetToken.objects.filter(user=user).delete()
            token_obj = PasswordResetToken.objects.create(user=user)
            reset_link = request.build_absolute_uri(reverse("reset_password", args=[token_obj.token]))
            emails.password_reset(user, reset_link)
        # Same answer either way, so nobody can test which emails have accounts.
        messages.success(request, "If that email is registered, a reset link is on its way.")
    return render(request, "accounts/forgot_password.html")


def reset_password(request, token):
    token_obj = PasswordResetToken.objects.filter(
        token=token, created_at__gte=now() - timedelta(hours=1)
    ).select_related("user").first()
    if token_obj is None:
        return render(request, "accounts/reset_password.html", {"error": "Invalid or expired link", "invalid": True})
    if request.method == "POST":
        password = request.POST.get("password") or ""
        if password != (request.POST.get("confirm_password") or ""):
            return render(request, "accounts/reset_password.html", {"error": "Passwords do not match"})
        user = token_obj.user
        try:
            validate_password(password, user)
        except ValidationError as e:
            return render(request, "accounts/reset_password.html", {"error": " ".join(e.messages)})
        user.password = make_password(password)
        user.save()
        token_obj.delete()
        FailedLogin.objects.filter(email=(user.email or "").lower()).delete()
        emails.password_changed(user, request.build_absolute_uri(reverse("login")))
        request.session["password_updated_for"] = user.email
        context = request.session.pop("reset_return", {})
        if context.get("email") == user.email.lower() and context.get("next"):
            return redirect(reverse("login", query={"next": context["next"]}))
        return redirect("login")
    return render(request, "accounts/reset_password.html")

def terms(request):
    return render(request, "accounts/legal.html", {"doc": legal.TERMS, "updated": legal.UPDATED})


def privacy(request):
    return render(request, "accounts/legal.html", {"doc": legal.PRIVACY, "updated": legal.UPDATED})


def _legal_pdf(doc):
    from html import escape
    from io import BytesIO
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ink, accent, muted = HexColor("#2d2b27"), HexColor("#994a30"), HexColor("#625c53")
    rule, paper = HexColor("#e7ded2"), HexColor("#f7f3ec")
    title = ParagraphStyle("Title", fontName="Times-Bold", fontSize=36, leading=41, textColor=ink, spaceAfter=7)
    body = ParagraphStyle("Body", fontName="Helvetica", fontSize=11, leading=16, textColor=ink, spaceAfter=8,
                          allowWidows=0, allowOrphans=0)
    intro = ParagraphStyle("Intro", parent=body, fontSize=12, leading=18, spaceBefore=10, spaceAfter=16)
    section = ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=ink,
                             spaceBefore=14, spaceAfter=7, keepWithNext=True)
    small = ParagraphStyle("Meta", parent=body, textColor=muted, fontSize=9, leading=13)
    link = ParagraphStyle("ContentsLink", parent=small, textColor=accent, spaceAfter=0, keepWithNext=False)

    logo = settings.BASE_DIR / "static/img/logo/stayease-icon-192.png"

    def frame(canvas, document):
        width, height = A4
        left, right = document.leftMargin + 6, width - document.rightMargin - 6
        canvas.saveState()
        canvas.drawImage(str(logo), left, height - 57, 23, 23, mask="auto")
        canvas.setFont("Helvetica-Bold", 10)
        canvas.setFillColor(ink)
        canvas.drawString(left + 31, height - 49, "StayEase")
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(muted)
        canvas.drawRightString(right, height - 49, "Legal documents")
        canvas.setStrokeColor(rule)
        canvas.line(left, height - 67, right, height - 67)
        canvas.line(left, 48, right, 48)
        canvas.drawString(left, 32, doc["title"])
        canvas.drawRightString(right, 32, f"Page {document.page}")
        canvas.restoreState()

    contents = [Paragraph(f'<a href="#section-{i}">{i}. {escape(heading)}</a>', link)
                for i, (heading, _) in enumerate(doc["sections"], 1)]
    middle = (len(contents) + 1) // 2
    entries = [[contents[i], contents[middle + i] if middle + i < len(contents) else ""] for i in range(middle)]
    contents_table = Table(entries, colWidths=[(A4[0] - 124) / 2] * 2, hAlign="LEFT")
    contents_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), paper), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story = [Paragraph(escape(doc["title"]), title), Paragraph("Last updated " + escape(legal.UPDATED), small),
             Paragraph(escape(doc["intro"]), intro), Paragraph("Contents", section), contents_table, Spacer(1, 7)]
    for i, (heading, paragraphs) in enumerate(doc["sections"], 1):
        story.append(Paragraph(f'<a name="section-{i}"/><font color="#994a30">{i}.</font> {escape(heading)}', section))
        story.extend(Paragraph(escape(paragraph), body) for paragraph in paragraphs)
    buf = BytesIO()
    document = SimpleDocTemplate(buf, pagesize=A4, leftMargin=56, rightMargin=56, topMargin=86,
                                 bottomMargin=64, title="StayEase " + doc["title"], author="StayEase")
    document.build(story, onFirstPage=frame, onLaterPages=frame)
    response = HttpResponse(buf.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="StayEase-{doc["title"].replace(" ", "-")}.pdf"'
    return response


def download_terms_pdf(request):
    return _legal_pdf(legal.TERMS)


def download_privacy_pdf(request):
    return _legal_pdf(legal.PRIVACY)


@login_required
def profile_view(request):
        profile, created = UserProfile.objects.get_or_create(user=request.user)

        total_properties = 0
        total_bookings = 0
        total_earnings = 0
        total_security = 0
        active_listings = 0
        pending_bookings = 0
        confirmed_bookings = 0
        occupancy_rate = 0

        # ---------------- OWNER ----------------
        if profile.role == "owner":

            properties = Property.objects.filter(owner=request.user)
            bookings = Booking.objects.filter(room__property__owner=request.user)
            rooms = Room.objects.filter(property__owner=request.user)

            total_properties = properties.count()
            total_bookings = bookings.count()

            total_earnings = bookings.filter(status="confirmed").aggregate(
                total=Sum("rent_amount")
            )["total"] or 0

            total_security = bookings.filter(status="confirmed").aggregate(
                total=Sum("security_amount")
            )["total"] or 0

            active_listings = properties.filter(is_active=True).count()

            pending_bookings = bookings.filter(status="pending").count()
            confirmed_bookings = bookings.filter(status="confirmed").count()

            total_capacity = sum(room.capacity for room in rooms)

            if total_capacity > 0:
                occupancy_rate = round((confirmed_bookings / total_capacity) * 100)

        # ---------------- TENANT ----------------
        else:

            bookings = Booking.objects.filter(tenant=request.user)

            tenant_total_bookings = bookings.count()
            tenant_pending = bookings.filter(status="pending").count()
            tenant_confirmed = bookings.filter(status="confirmed").count()

            tenant_total_paid = bookings.filter(status="confirmed").aggregate(
                total=Sum("total_amount")
            )["total"] or 0

            return render(request, "dashboard/profile_view.html", {
                "profile": profile,
                "tenant_total_bookings": tenant_total_bookings,
                "tenant_pending": tenant_pending,
                "tenant_confirmed": tenant_confirmed,
                "tenant_total_paid": tenant_total_paid,
                "active_page": "profile"
            })

        # OWNER RENDER
        return render(request, "dashboard/profile_view.html", {
            "profile": profile,
            "total_properties": total_properties,
            "total_bookings": total_bookings,
            "total_earnings": total_earnings,
            "total_security": total_security,
            "active_listings": active_listings,
            "pending_bookings": pending_bookings,
            "confirmed_bookings": confirmed_bookings,
            "occupancy_rate": occupancy_rate,
            "active_page": "profile"
        })
        
# 🔹 SETTINGS (Edit Profile)

@login_required
def edit_profile(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        if request.user.username in DEMO_EMAILS:
            messages.info(request, "This is a shared demo account, so its details are locked.")
            return redirect("settings")

        # =============================
        # 🔹 Password Change Logic
        # =============================
        old_password = request.POST.get("old_password")
        new_password = request.POST.get("new_password")
        confirm_password = request.POST.get("confirm_password")

        if old_password or new_password or confirm_password:

            # Check all fields filled
            if not old_password or not new_password or not confirm_password:
                messages.error(request, "Please fill all password fields.")
                return redirect("settings")

            # Verify old password
            if not request.user.check_password(old_password):
                messages.error(request, "Old password is incorrect.")
                return redirect("settings")

            # Match new passwords
            if new_password != confirm_password:
                messages.error(request, "New passwords do not match.")
                return redirect("settings")

            try:
                validate_password(new_password, request.user)
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
                return redirect("settings")

            # Set new password
            request.user.set_password(new_password)
            request.user.save()

            # Keep user logged in
            update_session_auth_hash(request, request.user)
            emails.password_changed(request.user, request.build_absolute_uri(reverse("login")))

            messages.success(request, "Password changed successfully!")
            return redirect("settings")

        # =============================
        # 🔹 Profile Info Update
        # =============================
        email = (request.POST.get("email") or "").strip().lower()
        if not email:
            messages.error(request, "Email is required.")
            return redirect("settings")
        if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            messages.error(request, "That email is already used by another account.")
            return redirect("settings")
        if request.user.username.lower() == (request.user.email or "").lower():
            if User.objects.filter(username__iexact=email).exclude(pk=request.user.pk).exists():
                messages.error(request, "That email is already used by another account.")
                return redirect("settings")
            request.user.username = email
        request.user.first_name = request.POST.get("first_name") or ""
        request.user.last_name = request.POST.get("last_name") or ""
        old_email = request.user.email
        request.user.email = email

        try:
            previous_phone = profile.phone
            profile.phone = clean_mobile(request.POST.get("phone"), required=False)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("settings")

        # =============================
        # 🔹 Profile Image Upload
        # =============================
        if request.FILES.get("profile_image"):
            profile.profile_image = request.FILES.get("profile_image")
            messages.success(request, "Profile image uploaded successfully!")
        else:
            messages.success(request, "Changes saved successfully!")

        with transaction.atomic():
            request.user.save()
            profile.save()
            if previous_phone != profile.phone:
                PhoneVerification.objects.filter(profile=profile).update(
                    verified_at=None, challenge="")
        if old_email and old_email.lower() != email:
            emails.email_changed(request.user, old_email)

        return redirect("settings")

    sms_enabled = verification.enabled() and request.user.username not in DEMO_EMAILS
    record = getattr(profile, "verification", None) if sms_enabled else None
    return render(request, "accounts/profile.html", {
        "sms_enabled": sms_enabled,
        "verification": record if record and record.phone == profile.phone else None,
        "profile": profile,
        "active_page": "profile"
    })
    
def logout_view(request):
    logout(request)
    return redirect("home")


@login_required
def mark_notifications_read(request):
    Notification.objects.filter(
        user=request.user,
        is_read=False
    ).update(is_read=True)

    return JsonResponse({"status": "ok"})


def _notification_url(message, is_owner):
    text = message.lower()
    if "rent" in text:
        return reverse("rent")
    if "notice from" in text:
        return reverse("notices")
    if "issue" in text:
        return reverse("maintenance")
    if "booking" in text or "request" in text or "move" in text or "stay in room" in text:
        return reverse("booking_list") if is_owner else reverse("dashboard")
    return reverse("dashboard")


@login_required
def notification_feed(request):
    from django.utils.timesince import timesince
    profile = getattr(request.user, "userprofile", None)
    is_owner = bool(profile and profile.role == "owner")
    qs = Notification.objects.filter(user=request.user)
    items = [{
        "id": n.id, "message": n.message, "read": n.is_read,
        "when": timesince(n.created_at).split(",")[0] + " ago",
        "url": _notification_url(n.message, is_owner),
    } for n in qs.order_by("-created_at", "-id")[:10]]
    response = JsonResponse({"unread": qs.filter(is_read=False).count(), "items": items})
    response["Cache-Control"] = "no-store"
    return response
