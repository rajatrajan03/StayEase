from datetime import timedelta

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from .demo import DEMO_EMAILS
from .models import PhoneVerification, UserProfile
from .phone import clean_mobile


def enabled():
    return bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN
                and settings.TWILIO_VERIFY_SERVICE_SID)


def provider(endpoint, data):
    url = f"https://verify.twilio.com/v2/Services/{settings.TWILIO_VERIFY_SERVICE_SID}/{endpoint}"
    response = requests.post(url, data=data, timeout=6, allow_redirects=False,
                             auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN))
    if response.status_code in (400, 404):
        return {}
    response.raise_for_status()
    return response.json()


def reserve(profile, phone, sending):
    # Persist limits before calling the SMS provider, including across cold starts.
    with transaction.atomic():
        record, _ = PhoneVerification.objects.select_for_update().get_or_create(
            profile=profile, defaults={"phone": phone})
        current = now()
        if record.verified_at and record.phone == phone:
            raise ValidationError("This number is already verified.")
        if sending:
            if record.sent_at and current - record.sent_at < timedelta(seconds=60):
                raise ValidationError("Wait one minute before requesting another code.")
            if not record.sent_at or record.sent_at.date() != current.date():
                record.sends_today = 0
            if record.sends_today >= 5:
                raise ValidationError("Daily SMS limit reached. Try again tomorrow.")
            record.sends_today += 1
            record.sent_at = current
            record.phone = phone
            record.challenge = ""
            record.verified_at = None
            record.attempts = 0
        else:
            if (record.phone != phone or not record.challenge or record.attempts >= 5
                    or current - record.sent_at >= timedelta(minutes=10)):
                raise ValidationError("Request a new code to continue.")
            record.attempts += 1
        record.save()
        return record


@login_required
@require_POST
def verify_phone(request):
    if not enabled() or request.user.username in DEMO_EMAILS:
        messages.error(request, "Phone verification is unavailable.")
        return redirect("settings")
    try:
        profile = UserProfile.objects.get(user=request.user)
        phone = clean_mobile(profile.phone)
        sending = request.POST.get("action") == "send"
        code = request.POST.get("code", "").strip()
        if not sending and not (code.isascii() and code.isdigit() and 4 <= len(code) <= 10):
            raise ValidationError("Enter the digits from your text message.")
        record = reserve(profile, phone, sending)
        current = PhoneVerification.objects.filter(pk=record.pk, phone=phone, sent_at=record.sent_at)
        if sending:
            result = provider("Verifications", {"To": "+91" + phone, "Channel": "sms"})
            if result.get("status") != "pending" or not result.get("sid"):
                raise ValidationError("Could not send the code. Check your number and try again.")
            current.update(challenge=result["sid"])
            messages.success(request, "Code sent. Enter it within 10 minutes.")
        else:
            result = provider("VerificationCheck", {"VerificationSid": record.challenge, "Code": code})
            if (result.get("status") != "approved" or result.get("to") != "+91" + phone
                    or not current.filter(challenge=record.challenge).update(verified_at=now(), challenge="")):
                raise ValidationError("Invalid or expired code. Try again.")
            messages.success(request, "Phone number verified.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    except (requests.RequestException, ValueError, UserProfile.DoesNotExist):
        messages.error(request, "Phone verification is unavailable. Please try again later.")
    return redirect("settings")
