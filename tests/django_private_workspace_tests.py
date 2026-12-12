"""Verify the opt-in owner mapping, live dashboard and default visibility boundaries."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.utils import timezone
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.test import RequestFactory, TestCase, override_settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from rms.private_workspace import PrivateWorkspaceAuthentication, private_editor
from rms.rr14_scope import ReadScope
from rms.research_context_common import Forbidden
from rms.run_assurance_policy import grant_key, require_capability
from rms.run_result_services import ResultIntegrityError
from rms.stage_gate_services import can_view_gate, can_write_gate
from rms.workspace_dashboard import saved_dashboard
from staging.request_policy import trusted_owner
from tests.django_run_result_tests import Workflow


@override_settings(RMS_PRIVATE_LOGIN="owner@example.invalid")
class PrivateWorkspaceTests(Workflow, TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(settings.RMS_PRIVATE_EDITOR)
        self.owner.groups.add(Group.objects.get_or_create(name="editor")[0])

    def test_private_proxy_is_exact_and_has_no_http_fallback(self):
        login = settings.RMS_PRIVATE_LOGIN
        self.assertTrue(trusted_owner({"HTTP_TAILSCALE_USER_LOGIN": login}, login))
        for header in ("", "other@example.invalid", login + ", different", None):
            self.assertFalse(trusted_owner({"HTTP_TAILSCALE_USER_LOGIN": header}, login))
        factory = RequestFactory()
        request = factory.get("/", HTTP_RMS_PRIVATE_EDITOR=self.owner.username, HTTP_TAILSCALE_USER_LOGIN=login)
        with self.assertRaises(AuthenticationFailed):
            PrivateWorkspaceAuthentication().authenticate(request)
        request.META["rms.private_editor"] = private_editor()
        user, _ = PrivateWorkspaceAuthentication().authenticate(request)
        self.assertTrue(ReadScope(user).private)
        with self.settings(RMS_PRIVATE_LOGIN=""):
            self.assertFalse(ReadScope(user).available)
            with self.assertRaises(AuthenticationFailed):
                PrivateWorkspaceAuthentication().authenticate(request)

    def test_private_identity_must_be_active_unprivileged_and_passwordless(self):
        self.assertEqual(private_editor(), self.owner)
        for key in ("is_staff", "is_superuser", "is_active"):
            User.objects.filter(pk=self.owner.pk).update(**{key: key != "is_active"})
            self.assertIsNone(private_editor())
            User.objects.filter(pk=self.owner.pk).update(**{key: key == "is_active"})
        self.owner.set_password("example-for-refusal")
        self.owner.save()
        self.assertIsNone(private_editor())

    def test_owner_cannot_be_granted_gate_custody_or_assurance_roles(self):
        owner = self.owner
        result = SimpleNamespace(pk="invented", row_digest="a" * 64)
        gate = {"readers": [str(owner.pk)], "operators": [str(owner.pk)], "custody": {"enabled": True}}
        grants = {grant_key(owner, result, action): timezone.now() + timedelta(hours=1)
                  for action in ("review", "decision", "lesson")}
        with self.settings(RMS_SYNTHETIC_STAGE_GATES={"sample": gate}, RMS_SYNTHETIC_ASSURANCE_GRANTS=grants):
            self.assertFalse(can_view_gate(actor=owner, plan_id="sample"))
            self.assertFalse(can_write_gate(actor=owner, plan_id="sample"))
            for action in ("review", "decision", "lesson"):
                with self.subTest(action=action), self.assertRaises(Forbidden):
                    require_capability(action, owner, result)

    def test_private_editor_can_find_records_without_fixture_grants(self):
        self.setup_workflow("owner-flow", seed_read_scope=False)
        self.assertFalse(ReadScope(self.editor).plans().exists())
        self.owner.rms_private_workspace = True
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertContains(self.client.get("/test-plans"), self.plan["plan_id"])
        run = self.register()
        self.complete(run)
        with patch("rms.workspace_dashboard.read_saved_origins", side_effect=ResultIntegrityError):
            self.assertEqual(saved_dashboard(self.owner), {"workspace_unavailable": True})
        dashboard = self.client.get("/founder-dashboard")
        self.assertContains(dashboard, "synthetic:owner-flow")
        self.assertContains(dashboard, "Completed")
        self.assertContains(dashboard, "Visible invented examples: 1")
        self.assertContains(dashboard, "Visible invented examples: 0")
        self.assertNotContains(dashboard, "Pipeline source unavailable")
        path = self.root.removeprefix("/api/v1").removesuffix("/runs")
        self.assertContains(self.client.get(path), "Runs and Results for this exact version", count=1)
        self.assertContains(self.client.get(path), "Founder dashboard for this exact Plan version")
        self.client.force_authenticate(self.editor)
        self.assertEqual(self.client.get(self.root).status_code, 404)
        self.assertNotContains(self.client.get("/founder-dashboard"), "synthetic:owner-flow")
