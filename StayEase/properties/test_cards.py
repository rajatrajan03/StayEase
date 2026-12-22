from datetime import date
from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from bookings.models import Booking
from .models import Property, Room, SavedProperty
from .home_cache import HOME_KEY


class CardTests(TestCase):
    def setUp(self):
        cache.delete(HOME_KEY)
        self.addCleanup(cache.delete, HOME_KEY)
        owner = User.objects.create_user("card-owner")
        self.house = Property.objects.create(owner=owner, name="Orchard", city="Delhi",
                                             is_active=True, is_paid_listing=True)
        self.tenant = User.objects.create_user("card@example.org", password="Demo-19-Example!")
        self.room = Room.objects.create(property=self.house, room_number="A", capacity=2, rent=5000)
        self.search = reverse("tenant_property_list")
        self.detail = reverse("tenant_property_detail", args=[self.house.pk])
        self.target = reverse("room_detail", args=[self.room.pk]) + "?q=Delhi&max=6000"

    def test_badges_across_pages(self):
        self.assertContains(self.client.get("/"), "Only 2 seats left")
        booking = Booking.objects.create(room=self.room, tenant=self.tenant, move_in_date=date.today())
        self.assertContains(self.client.get(self.search), "Only 2 seats left")
        booking.status = "confirmed"
        booking.save()
        self.assertContains(self.client.get(self.search), "Only 1 seat left")
        SavedProperty.objects.create(user=self.tenant, property=self.house)
        self.client.force_login(self.tenant, backend="django.contrib.auth.backends.ModelBackend")
        self.assertContains(self.client.get(reverse("saved_list")), "Only 1 seat left", count=1)

    def test_filter_counts_and_lowest_available_rent(self):
        Room.objects.create(property=self.house, room_number="B", capacity=3,
                            room_type="private", rent=7000)
        self.assertContains(self.client.get(self.search), "5 seats available")
        self.assertContains(self.client.get(self.search, {"type": "private"}), "3 seats available")
        self.room.is_available = False
        self.room.save()
        self.assertContains(self.client.get(self.search, {"max": 6000}), "Fully booked")
        listing = self.client.get(self.search).context["properties"][0]
        self.assertEqual(listing.min_rent, 7000)
        self.assertEqual(listing.free_seats, 3)

    def test_no_rooms(self):
        self.room.delete()
        self.assertContains(self.client.get(self.search), "No rooms listed")

    def test_sign_in_and_return(self):
        url = reverse("login") + "?" + urlencode({"next": self.target})
        self.assertContains(self.client.get(url), self.detail + "?q=Delhi&amp;max=6000")
        response = self.client.post(url, {"email": self.tenant.username, "password": "Demo-19-Example!"})
        self.assertRedirects(response, self.target)
        self.assertContains(self.client.get(self.target), self.detail + "?q=Delhi&amp;max=6000")

    @patch("accounts.views.emails.welcome")
    def test_sign_up_and_return(self, welcome):
        url = reverse("signup") + "?" + urlencode({"next": self.target})
        data = dict(email="new@example.org", phone="9876543210", full_name="Example",
                    password="Demo-19-Example!", confirm_password="Demo-19-Example!", agree_terms="on")
        self.assertRedirects(self.client.post(url, data), self.target)
