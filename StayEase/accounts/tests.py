from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class HomeTests(TestCase):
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
