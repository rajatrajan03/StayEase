from urllib.parse import quote
from unittest.mock import patch

from django.core.cache import cache
from django.db import DatabaseError
from properties.home_cache import HOME_KEY
from properties.models import Property, Room
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class HomeTests(TestCase):
    def setUp(self):
        cache.delete(HOME_KEY)
        self.addCleanup(cache.delete, HOME_KEY)

    def test_guest_links_and_queries(self):
        with self.assertNumQueries(2):
            page = self.client.get("/")
        self.assertContains(page, 'href="/signup/?role=owner">List your property')
        self.assertContains(page, 'href="/signup/">Get started')
        self.assertEqual(page.context["stats"], {"properties": 0, "rooms": 0, "cities": 0})

    def test_role_selection(self):
        for url, role in [("/signup/?role=owner", "owner"), ("/signup/", "tenant"),
                          ("/signup/?role=other", "tenant")]:
            self.assertContains(self.client.get(url), f'value="{role}" checked')
        for role in ("tenant", "owner"):
            response = self.client.post("/signup/?role=owner", {"role": role, "password": "1"})
            self.assertContains(response, f'value="{role}" checked')

    def test_logged_in_links(self):
        user = User.objects.create_user(username="test-owner")
        UserProfile.objects.update_or_create(user=user, defaults={"role": "owner"})
        self.client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        self.assertContains(self.client.get("/"), f'href="{reverse("add_property")}">List your property')
        UserProfile.objects.filter(user=user).update(role="tenant")
        self.assertNotContains(self.client.get("/"), "List your property")

    def test_cached_listings_refresh_after_commit(self):
        owner = User.objects.create(username="host")
        house = Property.objects.create(owner=owner, name="Listed house", city="Delhi",
                                        is_active=True, is_paid_listing=True)
        Property.objects.create(owner=owner, name="Hidden house", is_active=True)
        with self.assertNumQueries(2):
            self.client.get("/")
        with self.assertNumQueries(0):
            page = self.client.get("/")
        self.assertContains(page, "Listed house")
        self.assertNotContains(page, "Hidden house")
        with self.captureOnCommitCallbacks(execute=True):
            Room.objects.create(property=house, capacity=2, rent=5000, room_number="A")
        self.assertEqual(self.client.get("/").context["stats"]["rooms"], 1)
        with self.captureOnCommitCallbacks(execute=True):
            house.is_active = False
            house.save()
        self.assertNotContains(self.client.get("/"), "Listed house")

    def test_database_failure_is_not_cached(self):
        with patch("accounts.views.Property.objects.filter", side_effect=DatabaseError):
            self.assertEqual(self.client.get("/").status_code, 200)
        with self.assertNumQueries(2):
            self.client.get("/")

    def test_home_previews_recent_stays_and_search_can_find_older_properties(self):
        owner = User.objects.create(username="listing-host")
        published = Property.objects.bulk_create([
            Property(owner=owner, name=f"Public stay {number}", city="Pune" if number == 14 else "Delhi",
                     is_active=True, is_paid_listing=True)
            for number in range(15)
        ])
        Property.objects.create(owner=owner, name="Unpublished property", is_active=True)
        Property.objects.create(owner=owner, name="Inactive property", is_paid_listing=True)
        Room.objects.bulk_create([
            Room(property=published[0], room_number="A", rent=5000, capacity=1),
            Room(property=published[1], room_number="A", rent=9000, capacity=1),
            Room(property=published[14], room_number="A", rent=5000, capacity=1),
        ])

        page = self.client.get("/")
        self.assertEqual([stay.pk for stay in page.context["featured"]], [stay.pk for stay in reversed(published[-12:])])
        self.assertContains(page, 'class="pc rv"', count=12)
        self.assertNotContains(page, "Unpublished property")
        self.assertNotContains(page, "Inactive property")
        self.assertContains(page, f'class="home-stay-more" href="{reverse("tenant_property_list")}" hidden')
        self.assertContains(page, 'data-total-stays="15"')

        results = self.client.get(reverse("tenant_property_list"), {"q": "Delhi", "max": "6000"})
        self.assertEqual([stay.pk for stay in results.context["properties"]], [published[0].pk])

    def test_hero_uses_current_public_room_photos(self):
        initial = self.client.get("/")
        self.assertContains(initial, '/media/rooms/aesthetic-room-decor.jpg')
        self.assertContains(initial, '--hero-preview:url("data:image/webp;base64,')
        owner = User.objects.create(username="photo-host")
        with self.captureOnCommitCallbacks(execute=True):
            listed = Property.objects.create(owner=owner, name="Public stay", is_active=True, is_paid_listing=True)
            hidden = Property.objects.create(owner=owner, name="Hidden stay", is_active=False, is_paid_listing=True)
            room = Room.objects.create(property=listed, capacity=1, rent=5000, image="rooms/public.jpg")
            Room.objects.create(property=hidden, capacity=1, rent=5000, image="rooms/hidden.jpg")
        page = self.client.get("/")
        self.assertContains(page, '/media/rooms/public.jpg')
        self.assertNotContains(page, '/media/rooms/hidden.jpg')

        with self.captureOnCommitCallbacks(execute=True):
            room.image = "rooms/updated.jpg"
            room.save(update_fields=["image"])
        page = self.client.get("/")
        self.assertContains(page, '/media/rooms/updated.jpg')
        self.assertNotContains(page, '/media/rooms/public.jpg')

    def test_static_css_skips_database_bootstrap(self):
        with patch.dict("os.environ", VERCEL="1"), patch("stayease.middleware.ensure_database") as init:
            response = self.client.get("/static/css/app.css")
            self.assertEqual(response.status_code, 200)
            response.close()
            init.assert_not_called()

    def test_completed_production_bootstrap_skips_demo_seed(self):
        from accounts.demo import DEMO_EMAILS
        from stayease.middleware import ensure_database

        User.objects.bulk_create([User(username=email, is_active=False) for email in DEMO_EMAILS])
        with (
            self.settings(DEMO_LOGINS=False),
            patch("stayease.middleware._ready", False),
            patch("accounts.demo.seed") as seed,
            patch("stayease.middleware.promote_first_admin") as admin,
        ):
            ensure_database()
            seed.assert_not_called()
            admin.assert_called_once()

    def test_policy_downloads_skip_database_bootstrap(self):
        with patch.dict("os.environ", VERCEL="1"), patch("stayease.middleware.ensure_database") as init:
            for route in ("download_terms_pdf", "download_privacy_pdf"):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/pdf")
                self.assertTrue(response.content.startswith(b"%PDF-"))
            init.assert_not_called()


class SearchReturnTests(TestCase):
    results = "/properties/browse/?q=New%20Delhi&max=8000&type=shared&gender=any&food=1&sort=low&page=2"
    login_url = "/login/?next=" + quote(results)
    signup_url = "/signup/?next=" + quote(results)
    credentials = {"email": "guest@example.com", "password": "Sample-Join-48!b"}
    signup_data = {**credentials, "confirm_password": credentials["password"], "full_name": "Demo Guest", "phone": "9876543210",
                   "role": "tenant", "agree_terms": "on"}

    def test_navigation_and_validation_errors(self):
        page = self.client.get(self.results)
        for url in (self.login_url, self.signup_url):
            self.assertContains(page, f'href="{url}"')
        self.assertContains(self.client.get(self.login_url), f'href="{self.signup_url}"')
        retry = self.client.post(self.signup_url, {"password": "1"})
        self.assertContains(retry, f'href="{self.login_url}"')
        self.assertContains(retry, '<form method="POST" class="au-form">')

    def test_login_returns_to_search(self):
        User.objects.create_user(username=self.credentials["email"], **self.credentials)
        response = self.client.post(self.login_url, self.credentials)
        self.assertEqual(response.url, self.results)

    @patch("accounts.views.emails.welcome")
    def test_signup_returns_to_search(self, welcome):
        response = self.client.post(self.signup_url, self.signup_data)
        self.assertEqual(response.url, self.results)

    @patch("accounts.views.emails.welcome")
    def test_signup_rejects_external_destination(self, welcome):
        response = self.client.post("/signup/?next=//example.org/", self.signup_data)
        self.assertEqual(response.url, reverse("dashboard"))


class MobileTests(TestCase):
    def test_invalid_signup_does_not_create_account(self):
        for phone in ("", "123", "abcdef", "1234567890", "98765432100", "+449876543210"):
            with self.subTest(phone=phone):
                response = self.client.post("/signup/", {**SearchReturnTests.signup_data, "phone": phone})
                self.assertContains(response, "10-digit Indian mobile number")
                self.assertFalse(User.objects.exists())

    @patch("accounts.views.emails.welcome")
    def test_prefixed_signup(self, welcome):
        response = self.client.post("/signup/", {**SearchReturnTests.signup_data, "phone": "+91 98765 43210"})
        self.assertRedirects(response, "/dashboard/", fetch_redirect_response=False)
        self.assertEqual(UserProfile.objects.get().phone, "9876543210")

    def test_optional_profile_number(self):
        user = User.objects.create_user(username="guest", email="guest@example.com")
        profile, _ = UserProfile.objects.update_or_create(user=user, defaults={"phone": "9876543210"})
        self.client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        for number, expected in [("123", "9876543210"), ("+916123456789", "6123456789"), ("", "")]:
            self.client.post("/settings/", {"phone": number, "email": user.email})
            profile.refresh_from_db()
            self.assertEqual(profile.phone, expected)


class RoleNavigationTests(TestCase):
    def test_owner_round_trip_with_filters(self):
        query = "?next=/properties/browse/%3Fmax%3D6000&role=owner"
        page = self.client.get("/signup/" + query)
        self.assertContains(page, 'href="/login/' + query.replace("&", "&amp;") + '"')
        login = self.client.get("/login/" + query)
        self.assertContains(login, 'href="/signup/' + query.replace("&", "&amp;") + '"')
        self.assertContains(page, 'value="owner" checked')

    def test_posted_role_wins_after_validation_error(self):
        page = self.client.post("/signup/?role=owner", {"role": "tenant", "phone": "123"})
        self.assertContains(page, 'href="/login/"')
        self.assertContains(page, 'value="tenant" checked')
        page = self.client.post("/signup/", {"role": "owner", "phone": "123"})
        self.assertContains(page, 'href="/login/?role=owner"')
        self.assertContains(page, 'value="owner" checked')


class AuthNavigationTests(TestCase):
    def test_home_link_on_auth_pages(self):
        for route in ("login", "signup", "forgot_password"):
            with self.subTest(route=route):
                page = self.client.get(reverse(route))
                self.assertContains(page, f'class="au-mlogo" href="{reverse("home")}"')
                self.assertContains(page, "Back to Home")


class HomepageAvailabilityTests(TestCase):
    def setUp(self):
        cache.delete(HOME_KEY)
        self.addCleanup(cache.delete, HOME_KEY)
        self.host = User.objects.create_user("availability-host")
        self.house = Property.objects.create(owner=self.host, name="Stay", is_active=True,
                                             is_paid_listing=True)

    def test_empty_and_unavailable_rooms(self):
        self.assertNotContains(self.client.get("/"), "Across all stays")
        with self.captureOnCommitCallbacks(execute=True):
            Room.objects.create(property=self.house, room_number="A", rent=100, capacity=3,
                                is_available=False)
        self.assertContains(self.client.get("/"), "No seats free")

    def test_booking_status_changes_refresh_cached_total(self):
        from datetime import date
        from bookings.models import Booking

        room = Room.objects.create(property=self.house, room_number="A", rent=100, capacity=1)
        booking = Booking.objects.create(room=room, tenant=User.objects.create_user("guest"),
                                         move_in_date=date.today())
        self.assertContains(self.client.get("/"), "1 seat free")
        with self.assertNumQueries(0):
            self.assertContains(self.client.get("/"), "1 seat free")
        for status, text in [("confirmed", "No seats free"), ("cancelled", "1 seat free")]:
            with self.captureOnCommitCallbacks(execute=True):
                booking.status = status
                booking.save()
            self.assertContains(self.client.get("/"), text)

    def test_only_active_paid_listings_count(self):
        for i, (active, paid) in enumerate([(True, True), (True, False), (False, True)]):
            house = Property.objects.create(owner=self.host, name=str(i), is_active=active,
                                            is_paid_listing=paid)
            Room.objects.create(property=house, room_number="A", rent=100, capacity=3)
        Room.objects.create(property=self.house, room_number="B", rent=100, capacity=2)
        self.assertContains(self.client.get("/"), "5 seats free")

    def test_starting_rent_uses_only_bookable_rooms(self):
        from datetime import date
        from bookings.models import Booking

        hidden = Property.objects.create(owner=self.host, name="Hidden")
        Room.objects.create(property=hidden, room_number="H", rent=1000, capacity=1)
        Room.objects.create(property=self.house, room_number="A", rent=2000, capacity=1,
                            is_available=False)
        cheap = Room.objects.create(property=self.house, room_number="B", rent=3000, capacity=1)
        other = Room.objects.create(property=self.house, room_number="C", rent=5500, capacity=2)
        booking = Booking.objects.create(room=cheap, tenant=User.objects.create_user("renter"),
                                         move_in_date=date.today(), status="confirmed")
        with self.assertNumQueries(4):
            page = self.client.get("/")
        self.assertContains(page, "From ₹5,500")
        self.assertNotContains(page, "Booking approved")
        self.assertNotContains(page, "Move in this week")
        with self.captureOnCommitCallbacks(execute=True):
            other.delete()
        self.assertNotContains(self.client.get("/"), "Monthly rent")
        with self.captureOnCommitCallbacks(execute=True):
            booking.status = "cancelled"
            booking.save()
        self.assertContains(self.client.get("/"), "From ₹3,000")
