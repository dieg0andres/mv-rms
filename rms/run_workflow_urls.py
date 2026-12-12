from django.urls import path

from .custody_views import CustodyExportPage, CustodyPage
from .run_assurance_views import RunAssuranceActionPage, RunAssurancePage
from .run_workflow_views import RunActionPage, RunDetailPage, RunEvidencePage, RunResultPage


RUN = 'test-plans/<str:plan_id>/versions/<str:version_id>/runs/<str:run_id>'
RESULT = RUN + '/results/<str:result_version_id>'
ASSURANCE = RESULT + '/assurance'
urlpatterns = [
    path(RESULT + '/custody', CustodyPage.as_view(), name='rms-custody'),
    path(RESULT + '/custody/export', CustodyExportPage.as_view(), name='rms-custody-export'),
    path(RUN, RunDetailPage.as_view(), name='rms-run-detail'),
    path(RUN + '/events/<str:event_id>/evidence', RunEvidencePage.as_view(), name='rms-run-event-evidence'),
    path(RESULT, RunResultPage.as_view(), name='rms-run-result-detail'),
    path(RESULT + '/evidence', RunEvidencePage.as_view(), name='rms-run-result-evidence'),
    path(RUN + '/record/<str:operation>', RunActionPage.as_view(), name='rms-run-action'),
    path(ASSURANCE, RunAssurancePage.as_view(), name='rms-run-assurance'),
    path(ASSURANCE + '/record/<str:operation>', RunAssuranceActionPage.as_view(), name='rms-run-assurance-action'),
    path(ASSURANCE + '/<str:kind>', RunAssurancePage.as_view(), name='rms-run-assurance-history'),
    path(ASSURANCE + '/<str:kind>/<str:record_id>', RunAssurancePage.as_view(), name='rms-run-assurance-record'),
]
