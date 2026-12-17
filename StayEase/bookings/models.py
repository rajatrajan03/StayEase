from django.db import models
from django.contrib.auth.models import User
from properties.models import Room


class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ]

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="bookings")
    tenant = models.ForeignKey(User, on_delete=models.CASCADE)

    move_in_date = models.DateField()

    rent_amount = models.PositiveIntegerField()
    security_amount = models.PositiveIntegerField()
    total_amount = models.PositiveIntegerField()

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):

        # Auto calculate amounts
        # Amounts are fixed when the request is made; a later rent change must not rewrite them.
        if self._state.adding:
            self.rent_amount = self.room.rent
            self.security_amount = self.room.rent
            self.total_amount = self.rent_amount + self.security_amount

        super().save(*args, **kwargs)

        # Capacity Logic 
        confirmed_count = Booking.objects.filter(
            room=self.room,
            status="confirmed"
        ).count()

        if confirmed_count >= self.room.capacity:
            self.room.is_available = False
        else:
            self.room.is_available = True

        self.room.save()

    def __str__(self):
        return f"{self.tenant.username} - Room {self.room.room_number}"

class BookingDetail(models.Model):
    """What the tenant tells us: first with the request, then again after approval."""
    OCCUPATIONS = [("student", "Student"), ("working", "Working professional"), ("other", "Other")]
    FOOD = [("veg", "Vegetarian"), ("nonveg", "Non-vegetarian"), ("none", "I will arrange my own")]
    ID_TYPES = [("aadhaar", "Aadhaar"), ("college", "College ID"), ("company", "Company ID"), ("passport", "Passport"), ("license", "Driving licence")]

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="detail")
    # asked with the request
    phone = models.CharField(max_length=15)
    occupation = models.CharField(max_length=10, choices=OCCUPATIONS)
    organisation = models.CharField(max_length=150)
    stay_months = models.PositiveSmallIntegerField(default=6)
    emergency_name = models.CharField(max_length=100)
    emergency_phone = models.CharField(max_length=15)
    message = models.TextField(blank=True)
    # asked only after the owner approves
    permanent_address = models.TextField(blank=True)
    id_type = models.CharField(max_length=10, choices=ID_TYPES, blank=True)
    food_pref = models.CharField(max_length=10, choices=FOOD, blank=True)
    arrival_time = models.TimeField(null=True, blank=True)
    movein_done_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Details for booking {self.booking_id}"


class ServiceRequest(models.Model):
    CATEGORIES = [("electrical", "Electrical"), ("plumbing", "Plumbing"), ("wifi", "Wifi"), ("cleaning", "Cleaning"), ("food", "Food"), ("other", "Something else")]
    PRIORITIES = [("normal", "Can wait a few days"), ("urgent", "Urgent")]
    STATUSES = [("open", "Open"), ("progress", "In progress"), ("resolved", "Resolved")]

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="service_requests")
    category = models.CharField(max_length=12, choices=CATEGORIES)
    priority = models.CharField(max_length=8, choices=PRIORITIES, default="normal")
    description = models.TextField(max_length=1000)
    status = models.CharField(max_length=10, choices=STATUSES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
