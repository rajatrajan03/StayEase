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

    def test_static_css_skips_database_bootstrap(self):
        with patch.dict("os.environ", VERCEL="1"), patch("stayease.middleware.ensure_database") as init:
            response = self.client.get("/static/css/app.css")
            self.assertEqual(response.status_code, 200)
            response.close()
            init.assert_not_called()
