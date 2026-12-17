import logging

from django.db import InterfaceError, OperationalError
from django.http import HttpResponse

log = logging.getLogger(__name__)

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>StayEase - back soon</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#f6f7fb;font:16px/1.6 system-ui;color:#1c2033">
<div style="background:#fff;border:1px solid #e7e9f1;border-radius:20px;padding:40px;max-width:420px;text-align:center">
<h1 style="margin:0 0 8px;font-size:24px">We will be right back</h1>
<p style="color:#646b82;margin:0 0 22px">StayEase cannot reach its database at the moment. Please try again in a few minutes.</p>
<a href="/" style="background:#4f46e5;color:#fff;padding:11px 20px;border-radius:12px;text-decoration:none">Go to home page</a>
</div>"""


class DatabaseDownMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (OperationalError, InterfaceError)):
            log.error("Database unavailable: %s", type(exception).__name__)
            return HttpResponse(PAGE, status=503)
        return None
