import builtins
from django.db import models
from django.contrib.auth.models import User

class Property(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="properties")
    # Basic Info
    name = models.CharField(max_length=200)
    description = models.TextField()
    address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)
    landmark = models.CharField(max_length=150, blank=True, null=True)
    main_image = models.ImageField(upload_to="properties/", blank=True, null=True)
    back_image = models.ImageField(upload_to="properties/", blank=True, null=True)
    
    # Business Control
    is_active = models.BooleanField(default=False)
    is_paid_listing = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
    
class Room(models.Model):

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="rooms"
    )

    room_number = models.CharField(max_length=20)
    rent = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.IntegerField()
    is_available = models.BooleanField(default=True)
    image = models.ImageField(upload_to="rooms/", blank=True, null=True)

    ROOM_TYPES = [("shared", "Shared room"), ("private", "Private room"), ("studio", "Studio")]
    GENDERS = [("any", "Anyone"), ("boys", "Boys only"), ("girls", "Girls only")]
    AMENITIES = ["Wifi", "AC", "Attached bathroom", "Laundry", "Study table", "Wardrobe", "Geyser", "Parking", "Power backup", "Balcony"]
    room_type = models.CharField(max_length=10, choices=ROOM_TYPES, default="shared")
    gender = models.CharField(max_length=10, choices=GENDERS, default="any")
    food_included = models.BooleanField(default=False)
    amenities = models.CharField(max_length=400, blank=True)
    description = models.TextField(blank=True)

    @builtins.property  # the model has a field called property
    def amenity_list(self):
        return [a for a in self.amenities.split(",") if a]

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.property.name} - Room {self.room_number}"
    


class SavedProperty(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_properties")
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="saves")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "property"], name="unique_saved_property")]


class Notice(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="notices")
    title = models.CharField(max_length=140)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
