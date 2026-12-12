"""Append-only custody receipts. Original bytes remain on the exact result."""

from functools import partial
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.utils import timezone

from .hypothesis_models import identifier


class CustodyEnrollment(models.Model):
    """Persistent protection for all versions, even before the first export."""
    plan = models.OneToOneField("TestPlan", primary_key=True, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)


def configured_plans():
    """Only an absent setting or an empty mapping means no enrolled fixtures."""
    inventory = getattr(settings, "RMS_SYNTHETIC_STAGE_GATES", {})
    if not isinstance(inventory, dict) or any(
        not isinstance(key, str) or not key.strip() or not isinstance(value, dict) or not value
        for key, value in inventory.items()
    ):
        raise ImproperlyConfigured("Invalid stage gate inventory. No enrollment applied.")
    return inventory


def initialize_custody():
    # Validate before testing truthiness. False, null and [] must fail startup.
    if configured_plans():
        from django.core.management import call_command
        call_command("protect_rms_plans")


def protect_configured_plan(plan):
    # Run inside the transaction saving a new attempt or its evidence.
    if plan.public_id in configured_plans():
        CustodyEnrollment.objects.get_or_create(plan=plan)


class CustodyEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    public_id = models.CharField(max_length=42, unique=True, default=partial(identifier, 'CUE'), editable=False)
    result = models.ForeignKey('RunResultVersion', on_delete=models.PROTECT, related_name='custody_events')
    predecessor = models.OneToOneField('self', null=True, on_delete=models.PROTECT, related_name='successor')
    impact_of = models.ForeignKey('self', null=True, on_delete=models.PROTECT, related_name='impacts')
    sequence = models.PositiveSmallIntegerField()
    operation = models.CharField(max_length=12)
    actor_id = models.CharField(max_length=150)
    recorded_at = models.DateTimeField()
    manifest = models.JSONField()
    manifest_digest = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('result', 'sequence'), name='custody_single_sequence')]
