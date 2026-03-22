import sys
import unittest
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from automation_control_plane.repository import SQLiteRepository
from automation_control_plane.services import ControlPlaneService


class ControlPlaneServiceTests(unittest.TestCase):
    def setUp(self):
        temp_dir = Path(tempfile.mkdtemp())
        self.repo = SQLiteRepository(temp_dir / "test_control_plane.db")
        self.service = ControlPlaneService(self.repo)
        self.admin = self.service.build_auth_context(self.repo.get_user_by_api_key("acp-admin-demo"))
        self.agency = self.service.build_auth_context(self.repo.get_user_by_api_key("acp-agency-demo"))
        self.ops = self.service.build_auth_context(self.repo.get_user_by_api_key("acp-ops-demo"))

    def test_approval_required_workflow_goes_to_queue(self):
        decision = self.service.request_execution(
            auth=self.agency,
            workflow_id="wf_proposal_send",
            payload_summary="Send revised proposal to ACME",
        )
        self.assertEqual(decision.status, "pending_approval")
        self.assertEqual(len(self.service.list_pending_approvals(self.agency)), 1)

    def test_regular_workflow_auto_approves_and_counts_usage(self):
        decision = self.service.request_execution(
            auth=self.agency,
            workflow_id="wf_lead_triage",
            payload_summary="Qualify inbound lead from website form",
        )
        self.assertEqual(decision.status, "approved")
        self.assertEqual(self.service.current_usage("wf_lead_triage"), 1)

    def test_growth_plan_analytics_workflow_auto_approves(self):
        decision = self.service.request_execution(
            auth=self.ops,
            workflow_id="wf_brand_report",
            payload_summary="Generate weekly competitor report",
        )
        self.assertEqual(decision.status, "approved")

    def test_starter_plan_analytics_workflow_is_blocked(self):
        decision = self.service.request_execution(
            auth=self.agency,
            workflow_id="wf_market_watch",
            payload_summary="Generate market watch report for starter tenant",
        )
        self.assertEqual(decision.status, "denied")

    def test_non_admin_cannot_access_other_tenant_workflow(self):
        with self.assertRaises(PermissionError):
            self.service.request_execution(
                auth=self.agency,
                workflow_id="wf_brand_report",
                payload_summary="Sneaky cross-tenant access",
            )

    def test_owner_can_approve_pending_request(self):
        pending = self.service.request_execution(
            auth=self.agency,
            workflow_id="wf_proposal_send",
            payload_summary="Send revised proposal to ACME",
        )
        approval_id = self.service.list_pending_approvals(self.agency)[0].id
        decision = self.service.decide_approval(self.agency, approval_id, True)
        self.assertEqual(pending.status, "pending_approval")
        self.assertEqual(decision.status, "approved")
        self.assertEqual(self.service.current_usage("wf_proposal_send"), 1)


if __name__ == "__main__":
    unittest.main()
