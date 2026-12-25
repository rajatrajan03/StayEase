import errno
import logging
import os
import threading

from django.contrib import messages
from django.db import InterfaceError, OperationalError, connection
from django.shortcuts import redirect
from django.http import HttpResponse

log = logging.getLogger(__name__)

PUBLIC_FILES = {
    "/favicon.ico", "/apple-touch-icon.png", "/apple-touch-icon-precomposed.png",
    "/icon-192.png", "/icon-512.png", "/site.webmanifest", "/terms/pdf/", "/privacy/pdf/",
}

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>StayEase - back soon</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#f5f3ee;font:16px/1.6 system-ui;color:#2b2a27">
<div style="background:#fcfbf8;border:1px solid #e6e2d8;border-radius:20px;padding:40px;max-width:420px;text-align:center">
<h1 style="margin:0 0 8px;font-size:24px">We will be right back</h1>
<p style="color:#77736a;margin:0 0 22px">StayEase cannot reach its database at the moment. Please try again in a few minutes.</p>
<a href="/" style="background:#b9623f;color:#fff;padding:11px 20px;border-radius:12px;text-decoration:none">Go to home page</a>
</div>"""


_ready = False
_lock = threading.Lock()


def promote_first_admin():
    """Make the account named in ADMIN_EMAIL the admin, but only while the site has no admin at all."""
    email = (os.getenv("ADMIN_EMAIL") or "").strip()
    if not email:
        return
    from django.contrib.auth.models import User
    if User.objects.filter(is_superuser=True, is_active=True).exists():
        return
    user = User.objects.filter(email__iexact=email, is_active=True).order_by("id").first()
    if user is None:
        log.warning("ADMIN_EMAIL is set but no account uses that address yet")
        return
    user.is_staff = user.is_superuser = True
    user.save(update_fields=["is_staff", "is_superuser"])
    log.warning("First admin created: user id %s", user.id)


def ensure_database():
    """Apply pending migrations and add the demo data, once per server process."""
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        from django.core.management import call_command
        from django.db.migrations.executor import MigrationExecutor
        from django.conf import settings
        from django.contrib.auth.models import User
        from accounts.demo import DEMO_EMAILS, seed

        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
        demo_users = User.objects.filter(username__in=DEMO_EMAILS)
        # These accounts are disabled only after the seed transaction has completed.
        if not pending and not settings.DEMO_LOGINS and demo_users.filter(is_active=False).count() == len(DEMO_EMAILS):
            promote_first_admin()
            _ready = True
            return

        pg = connection.vendor == "postgresql"
        if pg:
            with connection.cursor() as c:
                c.execute("SELECT pg_advisory_lock(73519)")
        try:
            if pending:
                call_command("migrate", interactive=False, verbosity=0)
            seed()
            demo_users.exclude(is_active=settings.DEMO_LOGINS).update(is_active=settings.DEMO_LOGINS)
            promote_first_admin()
        finally:
            if pg:
                with connection.cursor() as c:
                    c.execute("SELECT pg_advisory_unlock(73519)")
        _ready = True


class BootstrapMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (os.getenv("VERCEL") == "1" and request.path_info not in PUBLIC_FILES
                and not request.path_info.startswith(("/media/rooms/", "/media/properties/"))):
            try:
                ensure_database()
            except (OperationalError, InterfaceError):
                log.error("Database unavailable during bootstrap")
                return HttpResponse(PAGE, status=503)
        return self.get_response(request)


class DemoGuardMiddleware:
    """Anyone on the internet can open the demo accounts, so they must not be able to publish content."""

    LOCKED = {
        "add_property", "edit_property", "archive_property", "restore_property", "property_payment",
        "add_room", "bulk_rooms", "edit_room", "delete_room", "notices", "notice_delete",
        "settings", "identity", "payout",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method in ("GET", "HEAD", "OPTIONS") or not request.user.is_authenticated:
            return None
        from accounts.demo import DEMO_EMAILS
        match = request.resolver_match
        if request.user.username in DEMO_EMAILS and match and match.url_name in self.LOCKED:
            messages.info(request, "This is a public demo account, so this action is switched off. Create a free account to try it.")
            return redirect("dashboard")
        return None


class DatabaseDownMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (OperationalError, InterfaceError)):
            log.error("Database unavailable: %s", type(exception).__name__)
            return HttpResponse(PAGE, status=503)
        if isinstance(exception, OSError) and exception.errno == errno.EROFS:
            messages.error(request, "Photo uploads are switched off on this demo server. Save without a photo.")
            return redirect(request.path)
        return None
