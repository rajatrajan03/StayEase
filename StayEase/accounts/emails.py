"""Every email StayEase sends, in one branded layout with a plain-text fallback."""
import logging
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

log = logging.getLogger(__name__)
SITE = "https://www.stayease.site"


def _send(to, subject, heading, lines, button, url, note):
    name_from = settings.DEFAULT_FROM_EMAIL
    sender = f"StayEase <{name_from}>" if name_from and "<" not in name_from else name_from
    text = "\n\n".join([heading, *lines, f"{button}: {url}", note, "Team StayEase"])
    paras = "".join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.65;color:#5d574c">{escape(x)}</p>' for x in lines)
    safe_url = escape(url, quote=True)
    html = f"""<!doctype html><html><body style="margin:0;padding:0;background:#f1eee6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1eee6;padding:32px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#fdfcf9;border:1px solid #e7e2d6;border-radius:22px;overflow:hidden;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif">
<tr><td style="background:#262420;padding:26px 32px;border-bottom:4px solid #bd6a4a">
<span style="font-family:Georgia,serif;font-size:25px;color:#f6efe3">Stay<span style="color:#e5a88d">Ease</span></span></td></tr>
<tr><td style="padding:34px 32px 10px">
<h1 style="margin:0 0 16px;font-family:Georgia,serif;font-size:25px;line-height:1.25;font-weight:600;color:#2d2b27">{escape(heading)}</h1>
{paras}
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
