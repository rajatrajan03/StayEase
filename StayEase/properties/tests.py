from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase
from django.core.cache import cache
from django.urls import reverse

from bookings.models import Booking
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
        self.assertNotContains(response, '<span class="eyebrow">13 properties</span>')
        self.assertContains(response, "q=Delhi&amp;page=2")
        self.assertContains(self.client.get(self.url, {"q": "Delhi", "page": 2}), "House 13")

    def test_private_actions_stay_protected(self):
        room = self.house.rooms.get()
        for name, pk in [("room_detail", room.pk), ("book_room", room.pk), ("toggle_saved", self.house.pk)]:
            url = reverse(name, args=[pk])
            self.assertRedirects(self.client.get(url), f"/login/?next={url}", fetch_redirect_response=False)

    def test_signed_in_shortlist(self):
        tenant = User.objects.create_user("tenant")
        SavedProperty.objects.create(user=tenant, property=self.house)
        self.client.force_login(tenant, backend="django.contrib.auth.backends.ModelBackend")
        page = self.client.get(self.url)
        self.assertTemplateUsed(page, "dashboard/base_dashboard.html")
        self.assertContains(page, 'class="on" aria-label="Save Garden Stay"')

    def test_guest_property_preview(self):
        self.house.main_image = "properties/house.jpg"
        self.house.description = "Contact private@example.com"
        self.house.address = "Private street"
        self.house.save()
        room = self.house.rooms.get()
        room.room_number = "Private-101"
        room.image = "rooms/guest.jpg"
        room.amenities = "Wifi,AC,private@example.com"
        room.save()
        with self.assertNumQueries(2):
            page = self.client.get(reverse("tenant_property_detail", args=[self.house.pk]))
        for value in ["Garden Stay", "Delhi", "house.jpg", "guest.jpg", "Wifi", "AC",
                      "1 seat free", "5,500", "Book now"]:
            self.assertContains(page, value)
        for value in [self.owner.email, self.house.address, room.room_number]:
            self.assertNotContains(page, value)

    def test_only_confirmed_bookings_take_seats(self):
        url = reverse("tenant_property_detail", args=[self.house.pk])
        booking = Booking.objects.create(room=self.house.rooms.get(), tenant=User.objects.create_user("guest"),
                                         move_in_date=date.today())
        self.assertContains(self.client.get(url), "1 seat free")
        booking.status = "confirmed"
        booking.save()
        page = self.client.get(url)
        self.assertContains(page, 'disabled>Full</button>')
        self.assertNotContains(page, "Book now")

    def test_private_listings_are_hidden(self):
        url = reverse("tenant_property_detail", args=[self.house.pk])
        for active, paid in [(True, False), (False, True)]:
            self.house.is_active, self.house.is_paid_listing = active, paid
            self.house.save()
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_authenticated_detail(self):
        self.client.force_login(self.owner, backend="django.contrib.auth.backends.ModelBackend")
        page = self.client.get(reverse("tenant_property_detail", args=[self.house.pk]))
        self.assertTemplateUsed(page, "dashboard/base_dashboard.html")
        self.assertContains(page, "View room")


class ResponsivePhotoTests(TestCase):
    def test_upload_produces_two_sizes_and_preserves_original(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        from accounts.templatetags.photos import photo_sizes
        from .photos import variant

        with TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            buffer = BytesIO()
            Image.new("RGB", (1500, 1000)).save(buffer, "JPEG")
            house = Property.objects.create(owner=User.objects.create_user("image-host"),
                name="Stay", main_image=SimpleUploadedFile("room.jpg", buffer.getvalue()))
            photo = house.main_image
            with photo.storage.open(photo.name) as original:
                self.assertEqual(original.read(), buffer.getvalue())
            for width in (480, 960):
                with photo.storage.open(variant(photo.name, width)) as file:
                    with Image.open(file) as image:
                        self.assertEqual((image.format, image.width), ("WEBP", width))
                self.assertIn(f"{width}w", photo_sizes(photo))

    def test_unprocessed_images_use_original(self):
        from accounts.templatetags.photos import photo_sizes
        self.assertEqual(photo_sizes("rooms/no-derivatives.jpg"), "")

    def test_new_room_photo_has_inline_hero_preview(self):
        from base64 import b64decode
        from io import BytesIO
        from tempfile import TemporaryDirectory

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        from .photos import HERO_PREVIEW_WIDTH, hero_preview

        with TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            image = BytesIO()
            Image.new("RGB", (640, 420), "#a86146").save(image, "JPEG")
            house = Property.objects.create(owner=User.objects.create_user("preview-host"), name="Stay")
            room = Room.objects.create(property=house, rent=6000, capacity=1, room_number="A",
                                       image=SimpleUploadedFile("room.jpg", image.getvalue()))
            preview = hero_preview(room.image.name)
            self.assertTrue(preview.startswith("data:image/webp;base64,"))
            with Image.open(BytesIO(b64decode(preview.split(",", 1)[1]))) as thumbnail:
                self.assertEqual((thumbnail.format, thumbnail.width), ("WEBP", HERO_PREVIEW_WIDTH))


class PublicSearchCacheTests(TransactionTestCase):
    def test_query_count_pagination_and_invalidation(self):
        cache.clear()
        self.addCleanup(cache.clear)
        owner = User.objects.create_user("host")
        for i in range(13):
            house = Property.objects.create(owner=owner, name=f"Stay {i}", city="Delhi",
                                            is_active=True, is_paid_listing=True)
        url = reverse("tenant_property_list")
        with self.assertNumQueries(1):
            page = self.client.get(url, {"q": "Delhi"})
        self.assertTrue(page.context["page"].has_next())
        with self.assertNumQueries(0):
            self.client.get(url, {"q": "Delhi"})
        self.assertContains(self.client.get(url, {"q": "Delhi", "page": 2}), "Stay 12")
        mobile = self.client.get(url, {"q": "Delhi", "page_size": 4})
        self.assertEqual([stay.name for stay in mobile.context["properties"]], [f"Stay {i}" for i in range(4)])
        self.assertEqual(mobile.context["page"].paginator.count, 13)
        mobile_next = self.client.get(url, {"q": "Delhi", "page_size": 4, "page": 2})
        self.assertEqual([stay.name for stay in mobile_next.context["properties"]], [f"Stay {i}" for i in range(4, 8)])
        detail = self.client.get(reverse("tenant_property_detail", args=[mobile_next.context["properties"][0].pk]),
                                 {"q": "Delhi", "page_size": 4, "page": 2})
        self.assertContains(detail, 'q=Delhi&amp;page_size=4&amp;page=2')
        wide = self.client.get(url, {"q": "Delhi", "page_size": 15})
        self.assertEqual(len(wide.context["properties"]), 13)
        self.assertFalse(wide.context["page"].has_next())
        invalid = self.client.get(url, {"q": "Delhi", "page_size": 50000})
        self.assertEqual(len(invalid.context["properties"]), 12)
        self.assertNotContains(self.client.get(url, {"q": "Mumbai"}), "Stay 0")
        house.delete()
        self.assertFalse(self.client.get(url, {"q": "Delhi"}).context["page"].has_next())
