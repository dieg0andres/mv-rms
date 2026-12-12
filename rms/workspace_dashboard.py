"""Read-only dashboard of the synthetic records visible to a single workspace owner."""
from django.db import DatabaseError
from django.db.models import F, OuterRef, Subquery
from django.urls import reverse
from django.utils import timezone

from .dashboard_projection import CaseSummary, PipelineSnapshot, SyntheticLedgerSnapshot, Watermark
from .hypothesis_models import ResearchAssociation
from .intake_models import ResearchIntakeVersion
from .rr14_scope import ReadScope
from .run_assurance_models import RunDecision, USABLE_REVIEWS
from .run_attempt_models import RunAttempt
from .run_result_models import RunLifecycleEvent


def saved_dashboard(actor):
    scope = ReadScope(actor)
    if not scope.private:
        return {}
    stamp = Watermark("Saved RMS records", "Synthetic", "Private workspace", timezone.now(), "current")
    plans = scope.plans()
    runs = RunAttempt.objects.filter(plan_version__in=plans)
    decisions = RunDecision.objects.filter(
        result__run__in=runs, result__version=1, sequence=1,
        disposition="close_rejected", review__outcome__in=USABLE_REVIEWS,
    )
    closed = ResearchIntakeVersion.objects.filter(state="early_closed", version=F("record__latest_version"))
    try:
        pipeline = PipelineSnapshot(stamp, tuple(_cases(scope)))
        activity = SyntheticLedgerSnapshot(stamp, runs.count())
        closures = SyntheticLedgerSnapshot(stamp, closed.count() + decisions.count())
        recent = list(_recent(runs))
    except DatabaseError:
        return {"workspace_unavailable": True}
    return {"pipeline": pipeline, "recent_runs": recent, "saved_ledgers": (activity, closures)}


def _cases(scope):
    # A corrected case can have earlier hypotheses. Match the stable case, but
    # only display links and stages for versions the actor is allowed to inspect.
    links = ResearchAssociation.objects.filter(
        kind="HypothesisInvestigation", investigation_version__record_id=OuterRef("record_id"),
        hypothesis_version__in=scope.hypotheses(),
    )
    plan_links = links.filter(hypothesis_version__test_plan_associations__plan_version__in=scope.plans())
    attempts = plan_links.filter(hypothesis_version__test_plan_associations__plan_version__run_attempts__isnull=False)
    from django.db.models import Exists
    cases = scope.cases().filter(version=F("record__latest_version")).select_related("record").annotate(
        has_hypothesis=Exists(links), has_plan=Exists(plan_links), has_run=Exists(attempts),
        has_result=Exists(attempts.filter(hypothesis_version__test_plan_associations__plan_version__run_attempts__result_versions__isnull=False)),
    ).order_by("-created_at")
    for case in cases:
        fields = case.fields
        stage = ("Results" if case.has_result else "Runs" if case.has_run else "Test plan" if case.has_plan
                 else "Hypothesis" if case.has_hypothesis else "Case opened")
        blocked = fields.get("blocker_text")
        yield CaseSummary(fields["title"], stage, fields["owner_role"], blocked or "None recorded",
                          fields["next_action"], case.created_at, "Blocked" if blocked else "Open",
                          "None recorded", "No delegation", reverse("rms-case-detail", args=[case.record.public_id]))


def _recent(runs):
    last = RunLifecycleEvent.objects.filter(run_id=OuterRef("pk")).order_by("-sequence")
    for run in runs.select_related("plan_version__record").annotate(
        latest_state=Subquery(last.values("state")[:1])
    ).order_by("-recorded_at", "public_id")[:10]:
        plan = run.plan_version
        yield {"label": run.external_reference, "state": run.latest_state or "registered",
               "created": run.recorded_at, "url": reverse("rms-run-detail", args=(
                   plan.record.public_id, plan.public_id, run.public_id))}
