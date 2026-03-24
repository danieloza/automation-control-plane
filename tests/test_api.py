import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from automation_control_plane.main import create_app
from automation_control_plane.repository import SQLiteRepository


def build_client() -> TestClient:
    temp_dir = Path(tempfile.mkdtemp())
    repo = SQLiteRepository(temp_dir / "control_plane_test.db")
    return TestClient(create_app(repo))


def test_health_reports_seeded_counts():
    client = build_client()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "service": "automation-control-plane",
        "organizations": 2,
        "workflows": 4,
        "execution_logs": 0,
        "pending_approvals": 0,
    }


def test_me_requires_api_key():
    client = build_client()

    response = client.get("/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing X-API-Key header."


def test_workflow_execution_and_approval_flow():
    client = build_client()

    execute_response = client.post(
        "/workflows/wf_proposal_send/execute",
        headers={"X-API-Key": "acp-agency-demo"},
        json={"payload_summary": "Send proposal to ACME after legal review"},
    )
    assert execute_response.status_code == 200
    assert execute_response.json()["status"] == "pending_approval"

    approvals_response = client.get(
        "/approvals",
        headers={"X-API-Key": "acp-agency-demo"},
    )
    assert approvals_response.status_code == 200
    approval_id = approvals_response.json()[0]["id"]

    decision_response = client.post(
        f"/approvals/{approval_id}/decision",
        headers={"X-API-Key": "acp-agency-demo"},
        json={"reviewer_id": "usr_agency_owner", "approve": True},
    )
    assert decision_response.status_code == 200
    assert decision_response.json()["status"] == "approved"


def test_cross_tenant_workflow_is_forbidden():
    client = build_client()

    response = client.post(
        "/workflows/wf_brand_report/execute",
        headers={"X-API-Key": "acp-agency-demo"},
        json={"payload_summary": "Attempt cross-tenant execution"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Workflow is outside your tenant scope."
