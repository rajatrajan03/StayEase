from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Property, Room, SavedProperty


class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("host", email="private@example.com")
        cls.url = reverse("tenant_property_list")
        cls.house = Property.objects.create(owner=cls.owner, name="Garden Stay", city="Delhi",
                                            is_active=True, is_paid_listing=True)
        Room.objects.create(property=cls.house, room_number="1", rent=5500, capacity=1,
                            room_type="private", gender="girls", food_included=True)

    def test_guest_search(self):
        filters = dict(q="delhi", max="6000", type="private", gender="girls", food="1")
        page = self.client.get(self.url, filters)
        self.assertContains(page, "Garden Stay")
        self.assertNotContains(page, self.owner.email)
        self.assertNotContains(page, 'class="save"')
        for key, value in [("max", "5000"), ("q", "Mumbai"), ("gender", "boys"), ("type", "shared")]:
            response = self.client.get(self.url, {**filters, key: value})
            self.assertContains(response, "No stays match")

    def test_guest_visibility_and_pagination(self):
        for i in range(14):
            Property.objects.create(owner=self.owner, city="Delhi", name=f"House {i}",
                                    is_paid_listing=i != 0, is_active=i != 1)
        response = self.client.get(self.url, {"q": "Delhi"})
        self.assertEqual(response.context["page"].paginator.count, 13)
        self.assertContains(response, "q=Delhi&page=2")
        self.assertContains(self.client.get(self.url, {"q": "Delhi", "page": 2}), "House 13")

    def test_private_actions_stay_protected(self):
        for name in ["tenant_property_detail", "toggle_saved"]:
            url = reverse(name, args=[self.house.pk])
            self.assertRedirects(self.client.get(url), f"/login/?next={url}", fetch_redirect_response=False)

    def test_signed_in_shortlist(self):
        tenant = User.objects.create_user("tenant")
        SavedProperty.objects.create(user=tenant, property=self.house)
        self.client.force_login(tenant, backend="django.contrib.auth.backends.ModelBackend")
        page = self.client.get(self.url)
        self.assertTemplateUsed(page, "dashboard/base_dashboard.html")
        self.assertContains(page, 'class="on" aria-label="Save Garden Stay"')
