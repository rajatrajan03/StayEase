import logging

from django.db import InterfaceError, OperationalError
from django.http import HttpResponse

log = logging.getLogger(__name__)

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>StayEase - back soon</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#f5f3ee;font:16px/1.6 system-ui;color:#2b2a27">
<div style="background:#fcfbf8;border:1px solid #e6e2d8;border-radius:20px;padding:40px;max-width:420px;text-align:center">
<h1 style="margin:0 0 8px;font-size:24px">We will be right back</h1>
<p style="color:#77736a;margin:0 0 22px">StayEase cannot reach its database at the moment. Please try again in a few minutes.</p>
<a href="/" style="background:#b9623f;color:#fff;padding:11px 20px;border-radius:12px;text-decoration:none">Go to home page</a>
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
