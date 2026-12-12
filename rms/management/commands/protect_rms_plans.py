"""Enroll pre-existing plans before enabling any operator fixture."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from rms.custody_models import CustodyEnrollment
from rms.research_context_common import lock_lineage
from rms.test_plan_models import TestPlan


class Command(BaseCommand):
    help = "Permanently require custody for configured plans, including existing evidence."

    @transaction.atomic
    def handle(self, *args, **options):
        configured = getattr(settings, "RMS_SYNTHETIC_STAGE_GATES", {})
        if not isinstance(configured, dict):
            raise CommandError("Invalid stage gate configuration.")
        lock_lineage()
        plans = list(TestPlan.objects.filter(synthetic=True, public_id__in=configured))
        if len(plans) != len(configured):
            raise CommandError("Missing exact synthetic plan. No enrollment applied.")
        for plan in plans:
            CustodyEnrollment.objects.get_or_create(plan=plan)
        self.stdout.write(f"Protected plans verified: {len(plans)}")
