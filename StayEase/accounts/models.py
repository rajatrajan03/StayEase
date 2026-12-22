from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
import uuid

class PasswordResetToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.token}"

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Owner'),
        ('tenant', 'Tenant'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15, blank=True, null=True)

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default="tenant"
    )

    profile_image = models.ImageField(upload_to="profile_pics/", blank=True)

    def __str__(self):
        return self.user.username

# @receiver(post_save, sender=User)
# def create_profile(sender, instance, created, **kwargs):
#     if created:
#         UserProfile.objects.get_or_create(user=instance)

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.message[:30]}"

class Identity(models.Model):
    ID_TYPES = [("aadhaar", "Aadhaar card"), ("pan", "PAN card"), ("passport", "Passport"), ("voter", "Voter ID"), ("license", "Driving licence")]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="identity")
    date_of_birth = models.DateField()
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=6)
    id_type = models.CharField(max_length=10, choices=ID_TYPES)
    id_number_encrypted = models.TextField()
    id_last4 = models.CharField(max_length=4)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def masked(self):
        return "XXXX XXXX " + self.id_last4

    @property
    def number(self):
        from .crypto import decrypt
        return decrypt(self.id_number_encrypted)


class PayoutDetails(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="payout")
    upi_id = models.CharField(max_length=100)
    account_name = models.CharField(max_length=120)


class FailedLogin(models.Model):
    MAX_TRIES = 6
    WINDOW_MINUTES = 15

    email = models.CharField(max_length=254, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    @classmethod
    def is_locked(cls, email):
        from datetime import timedelta
        from django.utils import timezone
        since = timezone.now() - timedelta(minutes=cls.WINDOW_MINUTES)
        return cls.objects.filter(email=email, created_at__gte=since).count() >= cls.MAX_TRIES


class PhoneVerification(models.Model):
    profile = models.OneToOneField(UserProfile, on_delete=models.CASCADE, related_name="verification")
    phone = models.CharField(max_length=10)
    challenge = models.CharField(max_length=64, blank=True)
    sent_at = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    sends_today = models.PositiveSmallIntegerField(default=0)
    verified_at = models.DateTimeField(null=True)
