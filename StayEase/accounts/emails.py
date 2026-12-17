"""Every email StayEase sends, in one branded layout with a plain-text fallback."""
import logging
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

log = logging.getLogger(__name__)
SITE = "https://www.stayease.site"


def deliverable(address):
    """Demo and placeholder addresses have no inbox. Mailing them only produces bounces."""
    address = (address or "").strip().lower()
    return "@" in address and not address.endswith((".demo", ".invalid", ".test"))


def _send(to, subject, heading, lines, button, url, note, rows=()):
    if not deliverable(to):
        return
    subject = " ".join(subject.split())
    name_from = settings.DEFAULT_FROM_EMAIL
    sender = f"StayEase <{name_from}>" if name_from and "<" not in name_from else name_from
    text = "\n\n".join([heading, *lines, *[f"{k}: {v}" for k, v in rows], f"{button}: {url}", note, "Team StayEase"])
    table = ""
    if rows:
        cells = "".join(
            f'<tr><td style="padding:10px 14px;font-size:13px;color:#7a756a;{"" if i == 0 else "border-top:1px solid #e7e2d6;"}">{escape(str(k))}</td>'
            f'<td align="right" style="padding:10px 14px;font-size:14px;font-weight:600;color:#2d2b27;{"" if i == 0 else "border-top:1px solid #e7e2d6;"}">{escape(str(v))}</td></tr>'
            for i, (k, v) in enumerate(rows))
        table = f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:6px 0 4px;background:#f6f4ee;border-radius:16px">{cells}</table>'
    paras = "".join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.65;color:#5d574c">{escape(x)}</p>' for x in lines)
    safe_url = escape(url, quote=True)
    html = f"""<!doctype html><html><body style="margin:0;padding:0;background:#f1eee6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1eee6;padding:32px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#fdfcf9;border:1px solid #e7e2d6;border-radius:22px;overflow:hidden;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif">
<tr><td style="background:#262420;padding:26px 32px;border-bottom:4px solid #bd6a4a">
<span style="font-family:Georgia,serif;font-size:25px;color:#f6efe3"><img src="https://www.stayease.site/apple-touch-icon.png" width="34" height="34" alt="" style="vertical-align:middle;border-radius:10px;margin-right:10px;border:0">Stay<span style="color:#e5a88d">Ease</span></span></td></tr>
<tr><td style="padding:34px 32px 10px">
<h1 style="margin:0 0 16px;font-family:Georgia,serif;font-size:25px;line-height:1.25;font-weight:600;color:#2d2b27">{escape(heading)}</h1>
{paras}{table}
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0 26px"><tr><td style="border-radius:13px;background:#bd6a4a">
<a href="{safe_url}" style="display:inline-block;padding:13px 28px;font-size:15px;font-weight:600;color:#fff9f4;text-decoration:none">{escape(button)}</a></td></tr></table>
<p style="margin:0 0 8px;font-size:13px;line-height:1.6;background:#f6f4ee;border-radius:14px;padding:13px 15px;color:#7a756a">{escape(note)}</p>
<p style="margin:18px 0 0;font-size:12px;line-height:1.6;color:#9a9488">Button not working? Copy this link into your browser:<br><a href="{safe_url}" style="color:#a5573a;word-break:break-all">{safe_url}</a></p>
</td></tr>
<tr><td style="padding:22px 32px 28px"><div style="border-top:1px solid #e7e2d6;padding-top:18px;font-size:12px;color:#9a9488">
Team StayEase &nbsp;&middot;&nbsp; <a href="{SITE}" style="color:#9a9488">stayease.site</a><br>Rooms, PGs and hostels, without the chaos.</div></td></tr>
</table></td></tr></table></body></html>"""
    try:
        msg = EmailMultiAlternatives(subject, text, sender, [to])
        msg.attach_alternative(html, "text/html")
        msg.send()
    except Exception as exc:  # a mail problem must never break signup or password reset
        log.error("Could not send %r: %s", subject, type(exc).__name__)


def _first(user):
    return (user.first_name or "").strip() or "there"


def password_reset(user, link):
    _send(user.email, "Reset your StayEase password", "Let's get you back in",
          [f"Hi {_first(user)},", "We received a request to reset the password for your StayEase account. Tap the button below to choose a new one."],
          "Choose a new password", link,
          "This link works for 1 hour and only once. If you did not ask for it, ignore this email and your password stays the same.")


def password_changed(user, login_url):
    _send(user.email, "Your StayEase password was changed", "Your password has been updated",
          [f"Hi {_first(user)},", "The password for your StayEase account was just changed. You can log in with your new password now."],
          "Log in to StayEase", login_url,
          "Was this not you? Reset your password straight away and write to us at stayease.contactteam@gmail.com.")


def welcome(user, dashboard_url):
    _send(user.email, "Welcome to StayEase", "Your account is ready",
          [f"Hi {_first(user)},", "Thanks for joining StayEase. You can browse rooms, send booking requests, track rent and receipts, or list your own rooms, all from your dashboard."],
          "Open my dashboard", dashboard_url,
          "Tip: never pay a deposit before you have seen the room and met the owner.")


def email_changed(user, old_address):
    _send(old_address, "Your StayEase email address was changed", "Your email address was changed",
          [f"Hi {_first(user)},", "The email address on your StayEase account was just changed. Future emails will go to the new address."],
          "Open StayEase", SITE + "/login/",
          "Was this not you? Write to stayease.contactteam@gmail.com straight away and we will help you get the account back.",
          rows=[("Old address", old_address), ("New address", user.email)])


# ---------- bookings
def _room_rows(booking):
    room = booking.room
    return [("Property", room.property.name), ("Room", room.room_number), ("Move-in date", f"{booking.move_in_date:%d %b %Y}")]


def booking_requested(booking):
    owner = booking.room.property.owner
    _send(owner.email, f"New booking request for Room {booking.room.room_number}", "You have a new booking request",
          [f"Hi {_first(owner)},", f"{_first(booking.tenant)} would like to stay at {booking.room.property.name}. Have a look at their details and approve or decline."],
          "Review the request", f"{SITE}/bookings/{booking.id}/",
          "Their phone number and ID open up for you after you approve.", rows=_room_rows(booking))


def booking_approved(booking):
    t = booking.tenant
    _send(t.email, "Your booking is approved", "Good news, the room is yours",
          [f"Hi {_first(t)},", "The owner approved your request and your seat is locked. Next, add your ID and fill the short move-in form."],
          "Complete move-in", f"{SITE}/bookings/{booking.id}/",
          "Meet the owner and see the room in person before you pay anything.",
          rows=_room_rows(booking) + [("Monthly rent", f"Rs. {booking.rent_amount:,}"), ("Security deposit", f"Rs. {booking.security_amount:,}")])


def booking_declined(booking):
    t = booking.tenant
    _send(t.email, "An update on your booking request", "This one did not work out",
          [f"Hi {_first(t)},", "The owner could not accept your request for this room. It happens, and there are other rooms with free seats right now."],
          "Find another room", f"{SITE}/properties/browse/",
          "Nothing was charged for this request.", rows=_room_rows(booking))


def booking_cancelled(booking):
    t = booking.tenant
    _send(t.email, "Your booking was cancelled", "Your booking was cancelled",
          [f"Hi {_first(t)},", "The owner cancelled your confirmed booking. If this is unexpected, get in touch with them first."],
          "View the booking", f"{SITE}/bookings/{booking.id}/",
          "If you already paid rent or a deposit, settle it with the owner directly. StayEase does not hold that money.", rows=_room_rows(booking))


def booking_withdrawn(booking):
    owner = booking.room.property.owner
    _send(owner.email, f"Request withdrawn for Room {booking.room.room_number}", "A request was withdrawn",
          [f"Hi {_first(owner)},", f"{_first(booking.tenant)} withdrew their booking request. There is nothing you need to do."],
          "See all bookings", f"{SITE}/bookings/", "The seat stays open for other tenants.", rows=_room_rows(booking))


def stay_completed(booking):
    t = booking.tenant
    _send(t.email, "Your stay has been closed", "Thank you for staying",
          [f"Hi {_first(t)},", "The owner marked your move-out as complete. We hope the stay was a good one."],
          "View my history", f"{SITE}/dashboard/",
          "Your rent receipts stay available in your account. Settle any deposit refund directly with the owner.", rows=_room_rows(booking))


def move_in_ready(detail):
    b = detail.booking
    owner = b.room.property.owner
    _send(owner.email, f"Move-in form completed for Room {b.room.room_number}", "Your tenant is ready to move in",
          [f"Hi {_first(owner)},", f"{_first(b.tenant)} completed the move-in form."],
          "See move-in details", f"{SITE}/bookings/{b.id}/",
          "Check their ID in person on move-in day.",
          rows=_room_rows(b) + [("Food", detail.get_food_pref_display() or "-"), ("Arrival time", f"{detail.arrival_time:%I:%M %p}" if detail.arrival_time else "-")])


# ---------- rent
def _pay_rows(p):
    rows = [("Month", f"{p.month:%B %Y}"), ("Amount", f"Rs. {p.amount:,}"), ("Paid by", p.get_method_display())]
    if p.reference:
        rows.append(("Reference", p.reference))
    return rows + [("Room", f"{p.booking.room.property.name}, {p.booking.room.room_number}")]


def rent_recorded(p):
    owner = p.booking.room.property.owner
    _send(owner.email, f"Rent payment to confirm: {p.month:%B %Y}", "A rent payment is waiting for you",
          [f"Hi {_first(owner)},", f"{_first(p.booking.tenant)} says they have paid rent. Check your bank or UPI app, then tell us if it arrived."],
          "Confirm the payment", f"{SITE}/bookings/rent/",
          "Only mark it received after you can see the money in your account.", rows=_pay_rows(p))


def rent_confirmed(p):
    t = p.booking.tenant
    _send(t.email, f"Rent received for {p.month:%B %Y}", "Your rent is marked as paid",
          [f"Hi {_first(t)},", "The owner confirmed your payment. Your receipt is ready."],
          "Download receipt", f"{SITE}/bookings/rent/{p.id}/receipt.pdf",
          "Keep this receipt for your records or for an HRA claim.", rows=_pay_rows(p))


def rent_rejected(p):
    t = p.booking.tenant
    _send(t.email, f"Rent for {p.month:%B %Y} was not received", "The owner could not find this payment",
          [f"Hi {_first(t)},", "The owner marked this payment as not received. Please check the UTR or reference and speak to them, then record it again."],
          "Open rent page", f"{SITE}/bookings/rent/",
          "If money left your account, share the bank or UPI screenshot with the owner.", rows=_pay_rows(p))


# ---------- move-out, maintenance, notices
def move_out_notice(m):
    b = m.booking
    owner = b.room.property.owner
    lines = [f"Hi {_first(owner)},", f"{_first(b.tenant)} has given notice that they will be moving out."]
    if m.reason:
        lines.append(f"Their note: {m.reason}")
    _send(owner.email, f"Move-out notice for Room {b.room.room_number}", "A tenant is moving out", lines,
          "Open tenants", f"{SITE}/bookings/tenants/",
          "Mark them as moved out on the day they leave and the seat opens up again.",
          rows=[("Property", b.room.property.name), ("Room", b.room.room_number), ("Last day", f"{m.leaving_on:%d %b %Y}")])


def issue_raised(s):
    b = s.booking
    owner = b.room.property.owner
    urgent = s.priority == "urgent"
    _send(owner.email, f"{'Urgent: ' if urgent else ''}{s.get_category_display()} issue in Room {b.room.room_number}", "A tenant needs something fixed",
          [f"Hi {_first(owner)},", s.description],
          "Open maintenance", f"{SITE}/bookings/maintenance/",
          "Tapping Start work lets the tenant know you have seen it.",
          rows=[("Type", s.get_category_display()), ("Priority", "Urgent" if urgent else "Normal"), ("Room", f"{b.room.property.name}, {b.room.room_number}")])


def issue_updated(s):
    t = s.booking.tenant
    done = s.status == "resolved"
    _send(t.email, "Your issue is resolved" if done else "Work has started on your issue", "That should be fixed now" if done else "The owner is on it",
          [f"Hi {_first(t)},", "The owner marked your issue as resolved." if done else "The owner has seen your issue and started working on it."],
          "Open maintenance", f"{SITE}/bookings/maintenance/",
          "Still not right? Raise it again from the maintenance page." if done else "You will get another email when it is resolved.",
          rows=[("Type", s.get_category_display()), ("You wrote", s.description[:160])])


def building_notice(notice, user):
    _send(user.email, f"{notice.property.name}: {notice.title}", notice.title,
          [f"Hi {_first(user)},", notice.body],
          "See all notices", f"{SITE}/bookings/notices/",
          f"You are getting this because you stay at {notice.property.name}.")
