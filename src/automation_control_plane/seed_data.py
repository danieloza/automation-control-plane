from __future__ import annotations

from automation_control_plane.models import Organization, User, Workflow


SEED_ORGANIZATIONS = [
    Organization(id="org_agency_alpha", name="Agency Alpha", plan="starter"),
    Organization(id="org_ops_hub", name="Ops Hub", plan="growth"),
]

SEED_WORKFLOWS = [
    Workflow(
        id="wf_lead_triage",
        organization_id="org_agency_alpha",
        name="Lead Triage Agent",
        category="lead_ops",
        approval_required=False,
        monthly_limit=150,
    ),
    Workflow(
        id="wf_proposal_send",
        organization_id="org_agency_alpha",
        name="Proposal Sender",
        category="client_comms",
        approval_required=True,
        monthly_limit=40,
    ),
    Workflow(
        id="wf_market_watch",
        organization_id="org_agency_alpha",
        name="Market Watch Report",
        category="analytics",
        approval_required=False,
        monthly_limit=25,
    ),
    Workflow(
        id="wf_brand_report",
        organization_id="org_ops_hub",
        name="Brand Insight Report",
        category="analytics",
        approval_required=False,
        monthly_limit=120,
    ),
]

SEED_USERS = [
    User(
        id="usr_platform_admin",
        name="Platform Admin",
        organization_id=None,
        role="platform_admin",
        api_key="acp-admin-demo",
    ),
    User(
        id="usr_agency_owner",
        name="Agency Owner",
        organization_id="org_agency_alpha",
        role="owner",
        api_key="acp-agency-demo",
    ),
    User(
        id="usr_ops_operator",
        name="Ops Operator",
        organization_id="org_ops_hub",
        role="operator",
        api_key="acp-ops-demo",
    ),
]
