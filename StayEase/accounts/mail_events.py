"""Watches the models and sends the matching email once the database change is committed."""
from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from bookings.models import Booking, BookingDetail, MoveOut, RentPayment, ServiceRequest
from properties.models import Notice

from . import emails


def _later(fn, *args):
    transaction.on_commit(lambda: fn(*args))


@receiver(pre_save, sender=Booking)
@receiver(pre_save, sender=RentPayment)
@receiver(pre_save, sender=ServiceRequest)
def remember_status(sender, instance, **kwargs):
    instance._old_status = (sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first() if instance.pk else None)


@receiver(pre_save, sender=BookingDetail)
def remember_movein(sender, instance, **kwargs):
    instance._was_done = bool(instance.pk and sender.objects.filter(pk=instance.pk, movein_done_at__isnull=False).exists())


@receiver(post_save, sender=Booking)
def on_booking(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    old, new = getattr(instance, "_old_status", None), instance.status
    if created:
        if new == "pending":
            _later(emails.booking_requested, instance)
    elif old == new:
        return
    elif new == "confirmed":
        _later(emails.booking_approved, instance)
    elif new == "completed":
        _later(emails.stay_completed, instance)
    elif new == "cancelled":
        if getattr(instance, "_withdrawn", False):
            _later(emails.booking_withdrawn, instance)
        elif old == "pending":
            _later(emails.booking_declined, instance)
        elif old == "confirmed":
            _later(emails.booking_cancelled, instance)


@receiver(post_save, sender=BookingDetail)
def on_detail(sender, instance, **kwargs):
    if instance.movein_done_at and not getattr(instance, "_was_done", False):
        _later(emails.move_in_ready, instance)


@receiver(post_save, sender=RentPayment)
def on_rent(sender, instance, created, **kwargs):
    old, new = getattr(instance, "_old_status", None), instance.status
    if created and new == "submitted":
        _later(emails.rent_recorded, instance)
    elif not created and old != new and new == "confirmed":
        _later(emails.rent_confirmed, instance)
    elif not created and old != new and new == "rejected":
        _later(emails.rent_rejected, instance)


@receiver(post_save, sender=MoveOut)
def on_move_out(sender, instance, created, **kwargs):
    if created:
        _later(emails.move_out_notice, instance)


@receiver(post_save, sender=ServiceRequest)
def on_issue(sender, instance, created, **kwargs):
    old, new = getattr(instance, "_old_status", None), instance.status
    if created and new == "open":
        _later(emails.issue_raised, instance)
    elif not created and old != new and new in ("progress", "resolved"):
        _later(emails.issue_updated, instance)


@receiver(post_save, sender=Notice)
def on_notice(sender, instance, created, **kwargs):
    if not created:
        return

    def send():
        seen = set()
        for b in Booking.objects.filter(room__property=instance.property, status="confirmed").select_related("tenant"):
            if b.tenant_id not in seen:
                seen.add(b.tenant_id)
                emails.building_notice(instance, b.tenant)

    transaction.on_commit(send)
