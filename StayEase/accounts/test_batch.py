from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.timezone import now

from .models import PhoneVerification, UserProfile, PasswordResetToken


class ValidationTests(TestCase):
    def test_invalid_signup(self):
        data = dict(full_name="Test Person", phone="9876543210", email="person@example.org",
                    password="Example!pass8", confirm_password="Example!pass8", agree_terms="on")
        for change in ({"confirm_password": "wrong"}, {"confirm_password": ""},
                       {"full_name": "  "}, {"email": "bad"}):
            response = self.client.post("/signup/", {**data, **change})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(User.objects.exists())

    def test_reset_mismatch_keeps_token(self):
        token = PasswordResetToken.objects.create(user=User.objects.create_user("reset"))
        page = self.client.post(reverse("reset_password", args=[token.token]),
                                {"password": "Example!pass8", "confirm_password": "other"})
        self.assertContains(page, "Passwords do not match")
        self.assertTrue(PasswordResetToken.objects.exists())


@override_settings(TWILIO_ACCOUNT_SID="test", TWILIO_AUTH_TOKEN="test",
                   TWILIO_VERIFY_SERVICE_SID="test")
class PhoneVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("testuser", email="person@example.org")
        self.profile, _ = UserProfile.objects.update_or_create(user=self.user, defaults={"phone": "9876543210"})
        self.client.force_login(self.user, backend="django.contrib.auth.backends.ModelBackend")
        self.url = reverse("verify_phone")

    @patch("accounts.verification.provider")
    def test_approval_and_phone_change(self, provider):
        provider.side_effect = [{"status": "pending", "sid": "VEtest"},
                                {"status": "approved", "to": "+919876543210"}]
        self.assertContains(self.client.get("/settings/"), "Send SMS code")
        self.client.post(self.url, {"action": "send"})
        self.assertContains(self.client.get("/settings/"), "Verify phone")
        provider.assert_called_with("Verifications", {"To": "+919876543210", "Channel": "sms"})
        self.client.post(self.url, {"action": "check", "code": "123456"})
        self.assertContains(self.client.get("/settings/"), "Verified · ending in 3210")
        self.client.post("/settings/", {"email": self.user.email, "phone": "9876543211"})
        self.assertIsNone(PhoneVerification.objects.get().verified_at)

    @patch("accounts.verification.provider")
    def test_cooldown_and_attempt_limit(self, provider):
        provider.return_value = {"status": "pending", "sid": "VEtest"}
        for _ in range(2):
            self.client.post(self.url, {"action": "send"})
        self.assertEqual(provider.call_count, 1)
        for _ in range(6):
            self.client.post(self.url, {"action": "check", "code": "123456"})
        self.assertEqual(provider.call_count, 6)
        self.assertIsNone(PhoneVerification.objects.get().verified_at)

    @patch("accounts.verification.provider")
    def test_expiry_and_wrong_number(self, provider):
        record = PhoneVerification.objects.create(profile=self.profile, phone=self.profile.phone,
            challenge="VEtest", sent_at=now()-timedelta(minutes=11))
        self.client.post(self.url, {"action": "check", "code": "123456"})
        provider.assert_not_called()
        record.sent_at = now()
        record.save()
        provider.return_value = {"status": "approved", "to": "+919876543211"}
        self.client.post(self.url, {"action": "check", "code": "123456"})
        record.refresh_from_db()
        self.assertIsNone(record.verified_at)

    @override_settings(TWILIO_AUTH_TOKEN="")
    @patch("accounts.verification.provider")
    def test_disabled_without_credentials(self, provider):
        self.assertNotContains(self.client.get("/settings/"), "Send SMS code")
        self.client.post(self.url, {"action": "send"})
        provider.assert_not_called()


class PasswordReturnTests(TestCase):
    @patch("accounts.views.emails.password_changed")
    @patch("accounts.views.emails.password_reset")
    def test_same_browser_return_after_reset(self, send, changed):
        from urllib.parse import parse_qs, urlsplit

        user = User.objects.create_user("guest", email="guest@example.org")
        destination = "/properties/browse/?q=Delhi&max=6000"
        self.client.post("/forgot-password/?next=/properties/browse/%3Fq%3DDelhi%26max%3D6000",
                         {"email": user.email})
        self.assertNotIn("Delhi", send.call_args.args[1])
        token = PasswordResetToken.objects.get(user=user)
        response = self.client.post(reverse("reset_password", args=[token.token]),
                                    {"password": "Sample!Full-81", "confirm_password": "Sample!Full-81"})
        self.assertEqual(parse_qs(urlsplit(response.url).query)["next"], [destination])
        self.assertNotIn("reset_return", self.client.session)
