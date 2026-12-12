"""Screening and synthetic history routes."""
from django.urls import path

from rms.intake_views import IntakeAPI, IntakePage
from rms.stage_gate_views import StageGateAPI, StageGatePage


urlpatterns = [
    path("test-plans/<str:plan_id>/versions/<str:version_id>/synthetic-gates", StageGatePage.as_view(), name="rms-stage-gate"),
    path("api/v1/test-plans/<str:plan_id>/versions/<str:version_id>/synthetic-gates", StageGateAPI.as_view(), name="rms-stage-gate-api"),
    path("ideas/<str:idea_id>/intake", IntakePage.as_view(), name="rms-intake"),
    path("api/v1/ideas/<str:idea_id>/intake", IntakeAPI.as_view(), name="rms-intake-api"),
]
